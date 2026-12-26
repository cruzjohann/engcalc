"""Checks the calculation of the leaking valve demo (../model.js) against formulas, the transfer matrix method,
a second program and the figures printed in the paper. Run: python3 check_model.py"""
import cmath, csv, json, math, os, subprocess, sys
import numpy as np
import independent_solver as second

HERE = os.path.dirname(os.path.abspath(__file__))
G, NU, L, D, A_, H0, ROUGH = 9.80665, 1.0e-6, 1600.0, 0.3, 1200.0, 50.0, 5e-5
AREA = math.pi * D * D / 4
Z = A_ / (G * AREA)
failed = []


def check(name, ok, info=''):
    print(('PASS  ' if ok else 'FAIL  ') + name + ('   ' + info if info else ''))
    if not ok:
        failed.append(name)


def model(runs):
    r = subprocess.run(['node', os.path.join(HERE, 'run_model.js')], input=json.dumps(runs), capture_output=True, text=True, cwd=HERE)
    if r.returncode:
        sys.exit(r.stderr)
    return json.loads(r.stdout)


def one(T, fix=None, all=False, kick=.06, **p):
    """one run; it starts from a disturbance of 6%, as on the page"""
    return dict(p=dict(p, kick=kick), T=T, fix=fix, all=all)


def small(m, q, friction=True):
    """run of a very small swing: short enough to stay below 0.1% of static"""
    g = abs(growth_formula(m, q))
    return one(min(260, max(60, math.log(100) / max(g, 1e-9))), gap=m, leak=q, friction=friction, kick=1e-5)


def slope(m, q0, qb=0.0):
    """slope of the outflow at static pressure, m3/s per m"""
    return q0 / H0 * (0.5 - m / (1 - m)) + qb / (2 * H0)


def growth_formula(m, q0, qb=0.0):
    x = slope(m, q0, qb) * Z
    return A_ / (2 * L) * math.log((1 - x) / (1 + x))


def growth_matrix(m, q0, loss=False):
    """Growth rate and frequency from the transfer matrix of the pipe with friction and the valve term S: u11 - S u21 = 0.
    loss=True takes the pressure at the valve a little below static, by the friction loss of the steady leak."""
    s_ = slope(m, q0)
    if loss:
        hc, k_ = H0 / m, q0 / ((H0 / m - H0) * math.sqrt(H0))
        h = H0
        for _ in range(40):
            q0 = k_ * (hc - h) * math.sqrt(h)
            h = H0 - float(second.friction_factor(np.array([q0 / AREA * D / NU]), ROUGH / D)[0]) * L / D * (q0 / AREA) ** 2 / (2 * G)
        s_ = k_ * ((hc - h) / (2 * math.sqrt(h)) - math.sqrt(h))
    v = q0 / AREA
    re = v * D / NU
    b = re ** math.log10(15.29 / re ** 0.0567) / 12.86
    k = 4 * NU / D ** 2
    f = lambda u: float(second.friction_factor(np.array([u * D / NU]), ROUGH / D)[0]) * u * abs(u) / (2 * D)
    r = (f(v * 1.001) - f(v * 0.999)) / (0.002 * v)

    def u(s):
        c = cmath.sqrt(1 + r / s + 2 * cmath.sqrt(k / (s + b * k)))
        g, zc = s * L / A_ * c, Z * c
        return cmath.cosh(g) + s_ * zc * cmath.sinh(g)
    s = complex(0.01, math.pi * A_ / (2 * L))
    for _ in range(60):
        d = 1e-6
        ds = u(s) * 2 * d / (u(s + d) - u(s - d))
        s -= ds
        if abs(ds) < 1e-13:
            break
    return s.real, s.imag / (2 * math.pi)


def measured_growth(r, period, first=3):
    """growth rate from the highest pressure in each cycle of a small swing"""
    h = (np.array(r['H']) - r['rest']) / H0
    n = int(len(h) * r['dt'] / period - .6)
    t, y = [], []
    for c in range(first, n):
        i = np.arange(int(round((c - .5) * period / r['dt'])), int(round((c + .5) * period / r['dt'])))
        i = i[i < len(h) - 1]
        j = i[np.argmax(h[i])]
        a, b, c_ = h[j - 1], h[j], h[j + 1]                     # top of a parabola through three points
        k = a - 2 * b + c_
        t.append((j + (0.5 * (a - c_) / k if k else 0)) * r['dt'])
        y.append(math.log(b - (a - c_) ** 2 / (8 * k) if k else b))
    return float(np.polyfit(t, y, 1)[0])


def swing(r, t0, t1):
    h = np.array(r['H'])[int(t0 / r['dt']):int(t1 / r['dt'])] / H0
    return (h.max() - h.min()) / 2


print('== 1. No disturbance')
r = model([one(600, gap=.40, leak=.006, kick=0)])[0]
check('The line stays at static pressure for 10 min', np.ptp(r['H']) < 1e-6, 'largest change %.1e m' % np.ptp(r['H']))

print('\n== 2. Growth rate of a small swing without friction, against the formula')
S = [(m, q) for m in (.25, .30, .34, .36, .40, .45) for q in (.003, .006, .009)]
d = [measured_growth(r, 16 / 3) * 1e3 - growth_formula(m, q) * 1e3 for (m, q), r in zip(S, model([small(m, q, False) for m, q in S]))]
check('18 combinations of gap and leak', max(map(abs, d)) < .02, 'largest difference %.4f per 1,000 s' % max(map(abs, d)))
r = model([small(.32, .006, False), small(.35, .006, False)])
g = [measured_growth(x, 16 / 3) for x in r]
check('One-third rule: dies out at 32%, grows at 35%', g[0] < 0 < g[1], '%.1f and %.1f per 1,000 s' % (g[0] * 1e3, g[1] * 1e3))

print('\n== 3. Growth rate with friction, against the transfer matrix method')
S = [(.36, .009), (.38, .006), (.40, .004), (.40, .006), (.40, .009), (.45, .006)]
M = [growth_matrix(m, q) for m, q in S]
E = [growth_matrix(m, q, loss=True) for m, q in S]
R = model([small(m, q) for m, q in S])
for (m, q), (gm, fm), r in zip(S, E, R):
    gt = measured_growth(r, 1 / fm)
    check('%.0f%% closed, %.0f L/s' % (m * 100, q * 1e3), abs(gt - gm) < 2.5e-4, 'matrix %.2f, time calculation %.2f per 1,000 s' % (gm * 1e3, gt * 1e3))
print('INFO  These matrix results include the small friction loss of the steady leak. The paper leaves it out: %s.' % ', '.join('%.1f' % (g * 1e3) for g, _ in M))
check('Example line: 18.0 per 1,000 s and 0.187 Hz, as in the paper', round(M[3][0] * 1e3, 1) == 18.0 and round(M[3][1], 3) == .187)
T4 = {.34: (-5.4, -5.5, -5.6, -5.7, -5.6), .36: (-4.2, -3.1, -.7, 1.7, 5.5), .38: (-2.9, -.5, 4.5, 9.6, 17.3), .40: (-1.5, 2.3, 10.1, 18.0, 29.9),
      .45: (2.4, 10.2, 25.9, 41.7, 65.6), .50: (7.2, 19.7, 44.9, 70.4, 109.0)}                                          # Table 4 of the paper
S = [(m, q * 1e-3, g) for m in T4 for q, g in zip((1, 2, 4, 6, 9), T4[m])]
P = [r['mode'] for r in model([one(1, gap=m, leak=q) for m, q, _ in S])]
d = [abs(p['growth'] - growth_matrix(m, q)[0]) for (m, q, _), p in zip(S, P)]
check('Growth rate shown on the page, 30 settings, against the matrix solved here', max(d) < 1e-7, 'largest difference %.0e per 1,000 s' % (max(d) * 1e3))
check('Growth rate shown on the page, against Table 4 of the paper', all(abs(p['growth'] * 1e3 - g) < .0501 for (_, _, g), p in zip(S, P)), 'all 30 values agree to the printed digit')

print('\n== 4. Final pressure')
S = [.36, .40, .45]
R = model([one(1500, gap=m, leak=.006, friction=False) for m in S])
for m, r in zip(S, R):
    b = 1 / m - 1
    f = 1 + math.sqrt(b * (2 - b))
    h = max(r['H'][-int(60 / r['dt']):]) / H0
    check('No friction, %.0f%% closed' % (m * 100), abs(h - f) < 1.5e-3 and abs(1 + r['limit'] - f) < 1e-6, 'formula %.3f, time calculation %.3f' % (f, h))
R = model([one(900, gap=.40, leak=.006, N=n) for n in (20, 40, 80)])
h = [max(r['H']) / H0 for r in R]
check('Example line with friction: 1.77 x static, 8.7 bar', all(round(x, 2) == 1.77 for x in h) and round(h[0] * H0 * 999 * G / 1e5, 1) == 8.7, 'with 20, 40 and 80 steps along the pipe: ' + ', '.join('%.4f' % x for x in h))
t15 = next(i for i, x in enumerate(R[0]['H']) if x >= 1.5 * H0) * R[0]['dt']
check('Example line reaches 1.5 x static after 2.1 min', round(t15 / 60, 1) == 2.1, '%.0f s' % t15)

print('\n== 5. Second program, written separately')
for name, m, q, fr in (('Example line', .40, .006, True), ('Near Bersimis', .36, .009, True), ('Example line, no friction', .40, .006, False)):
    r = model([one(540, gap=m, leak=q, friction=fr)])[0]
    dt, h = second.run(m, q, 540, friction=fr)
    H = np.array(r['H'])
    n = min(len(H), len(h))
    top = max(H[:n]) / H0, max(h[:n]) / H0
    check('%s: highest pressure in 9 min' % name, abs(top[0] - top[1]) < .011, 'demo %.4f, second program %.4f x static' % top)
    e = np.array([swing(r, t, t + 16) - (np.ptp(h[int(t / dt):int((t + 16) / dt)]) / 2 / H0) for t in range(0, 520, 20)])
    check('%s: size of the swing during the run' % name, abs(e).max() < .013, 'largest difference %.2f%% of static' % (abs(e).max() * 100))
r = model([one(540, gap=.40, leak=.006, fix=dict(kind='bypass', t=300, flow=.003))])[0]
dt, h = second.run(.40, .006, 540, bypass=.003, t_open=300)
e = [swing(r, t, t + 16) - np.ptp(h[int(t / dt):int((t + 16) / dt)]) / 2 / H0 for t in range(280, 520, 10)]
check('Bypass of 3 L/s opened after 5 min: size of the swing', max(map(abs, e)) < 6e-3, 'largest difference %.2f%% of static' % (max(map(abs, e)) * 100))

print('\n== 6. Bypass')
R = model([one(2400, gap=.40, leak=.006, friction=False, fix=dict(kind='bypass', t=400, flow=f)) for f in (.001, .0015, .0019, .0021)])
for f, r in zip((1.0, 1.5), R):
    m = 1 / (1 / .40 + f / 6 * (1 / .40 - 1))
    b = 1 / m - 1
    x = math.sqrt(b * (2 - b))
    s = swing(r, 2300, 2390)
    check('%.1f L/s, too small, no friction: swing that is left' % f, abs(s - x) < 3e-3, 'formula %.1f%%, time calculation %.1f%% of static' % (x * 100, s * 100))
a = [swing(r, 2300, 2390) for r in R[2:]]
check('Limit of 2.0 L/s without friction: a swing is left at 1.9 L/s and less at 2.1 L/s', a[0] > .15 and a[1] < .5 * a[0] and growth_formula(.40, .006, .0021) < 0 < growth_formula(.40, .006, .0019), '%.1f%% and %.1f%% of static' % (a[0] * 100, a[1] * 100))
r = model([one(920, gap=.40, leak=.006, fix=dict(kind='bypass', t=600, flow=.003))])[0]
s = [swing(r, 600 + 60 * k, 612 + 60 * k) * 100 for k in (2, 5)]
check('Example line, 3 L/s: 4.8% left after 2 min and 0.1% after 5 min, as in the paper', round(s[0], 1) == 4.8 and round(s[1], 1) == .1, '%.1f%% and %.1f%%' % tuple(s))

print('\n== 7. Water balance and gas law')
r = model([one(300, gap=.40, leak=.006, friction=False, all=True)])[0]
q = (np.array(r['in']) - np.array(r['out']))
stored = np.cumsum((q[1:] + q[:-1]) / 2) * r['dt']
head = (np.array(r['mean'])[1:] - r['mean'][0]) * G * AREA * L / A_ ** 2
check('Inflow minus leak equals the water stored in the pipe', abs(stored - head).max() < 2e-3 * abs(head).max(), 'largest difference %.2f%% of the largest volume stored' % (abs(stored - head).max() / abs(head).max() * 100))
r = model([one(500, gap=.40, leak=.006, all=True, fix=dict(kind='acc', t=200, gas=.1, throttle=100))])[0]
i = int(201 / r['dt'])
V, qa, H = np.array(r['V'])[i:], np.array(r['acc'])[i:], np.array(r['H'])[i:]
p = np.array(r['gas'])[i:] / V - 101325 / (999 * G)
check('Accumulator: valve pressure = gas pressure (constant temperature) + throttle loss', abs(p + 100 * qa - H).max() < 1e-6, 'largest difference %.1e m' % abs(p + 100 * qa - H).max())
dv = V[0] - V[1:]
w = np.cumsum((qa[1:] + qa[:-1]) / 2) * r['dt']
check('Accumulator: gas volume follows the flow into the vessel', abs(dv - w).max() < 1e-9, 'largest difference %.1e m3' % abs(dv - w).max())
check('Accumulator of 0.1 m3 with throttle: the swing dies out', swing(r, 480, 499) < .02 * swing(r, 180, 199), '%.1f%% before, %.2f%% of static 5 min later' % (swing(r, 180, 199) * 100, swing(r, 480, 499) * 100))

print('\n== 8. Bersimis No. 2 recording')
P = [(float(a), float(b)) for a, b in list(csv.reader(l for l in open(os.path.join(HERE, 'bersimis.csv')) if l[:1].isdigit()))]
r = model([one(560, gap=.36, leak=.009)])[0]
e = np.array([swing(r, max(0, c - .5) * r['T4'], (max(c, .5) + .5) * r['T4'] + r['dt']) * 100 - a for c, a in P])
check('Near Bersimis, 36%% closed, 9 L/s: %d readings' % len(P), math.sqrt((e ** 2).mean()) < 4 and abs(e).max() < 7, 'rms difference %.1f%%, largest %.1f%% of static. The gap and leak were chosen to follow the readings' % (math.sqrt((e ** 2).mean()), abs(e).max()))

print('\n' + ('ALL PASS' if not failed else '%d FAILED: %s' % (len(failed), '; '.join(failed))))
sys.exit(bool(failed))
