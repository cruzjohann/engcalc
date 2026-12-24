"""Formulas one by one: the app against the fluids and CoolProp libraries."""
import json, math, random, subprocess, sys, os
import fluids
from fluids.fittings import contraction_conical, diffuser_conical
from fluids.control_valve import size_control_valve_l, FF_critical_pressure_ratio_l
from CoolProp.CoolProp import PropsSI
HERE = os.path.dirname(os.path.abspath(__file__)); random.seed(4); bad = 0

def app(job):
    json.dump(job, open('/tmp/lhb_job.json', 'w')); subprocess.run(['node', HERE + '/run_app.js', '/tmp/lhb_job.json', '/tmp/lhb_out.json'], check=True); return json.load(open('/tmp/lhb_out.json'))
def report(name, pairs, tol):
    global bad
    w = max(abs(a - b) / max(1e-12, abs(b)) for a, b in pairs); ok = w <= tol; bad += not ok
    print(f"{'PASS' if ok else 'FAIL'}  {name}: {len(pairs)} points, largest difference {w:.1e}")

# friction
pts = [(10 ** random.uniform(3.33, 8), 10 ** random.uniform(-6, -1.4)) for _ in range(300)]
r = app({'call': [{'f': 'friction', 'a': p} for p in pts]})['call']; report('Colebrook-White friction factor, Re 2140 to 1e8', [(a, fluids.friction.Colebrook(*p)) for a, p in zip(r, pts)], 1e-10)
r = app({'call': [{'f': 'friction', 'a': [x, 1e-3]} for x in (10, 500, 1800)]})['call']; report('Laminar friction factor 64/Re', list(zip(r, (6.4, .128, 64 / 1800))), 1e-14)
# fittings
FIT = app({'fit': 1})['fit']; pub = {(v[0], v[1]) for v in fluids.fittings.Hooper.values()}; miss = [k for k, v in FIT.items() if (v['k1'], v['ki']) not in pub]
print(f"INFO  {len(FIT) - len(miss)} of {len(FIT)} fitting coefficient pairs also appear in the table in fluids; the others: {[(k, FIT[k]['k1'], FIT[k]['ki']) for k in miss]}")
pts = [(k, 10 ** random.uniform(1, 7), random.uniform(15, 900)) for k in FIT for _ in range(5)]
r = app({'call': [{'f': 'fitK', 'a': [FIT[k]['k1'], FIT[k]['ki'], Re, D]} for k, Re, D in pts]})['call']; report('Hooper 2K fitting loss', [(a, fluids.fittings.Hooper2K(D / 25.4, Re, K1=FIT[k]['k1'], Kinfty=FIT[k]['ki'])) for a, (k, Re, D) in zip(r, pts)], 1e-12)
# reducers and expanders
calls, ref = [], []
for _ in range(400):
    D1, D2 = random.uniform(30, 500), random.uniform(30, 500); Re = 10 ** random.uniform(2, 7)
    if abs(D1 - D2) < 1 or 2400 < Re < 2600 or 3900 < Re < 4100: continue
    ang = random.choice([30, 180, 60, 20]); rho, mu = 998.2, 1.002; v = Re * mu / 1000 / rho / (D1 / 1000); q = v * math.pi / 4 * (D1 / 1000) ** 2 * 3600
    calls.append({'f': 'elemDetail', 'a': [{'n': {'type': 'reducer', 'p': {'type': 'custom', 'angle': ang}}, 'rho': rho, 'mu': mu, 'Din': D1, 'Dout': D2, 'eps': .045}, q, 0]})
    f = 64 / Re if Re <= 1800 else fluids.friction.Colebrook(Re, .045 / D1) if Re >= 2100 else 64 / 1800 + (fluids.friction.Colebrook(2100, .045 / D1) - 64 / 1800) * (Re - 1800) / 300
    ref.append(contraction_conical(Di1=D1, Di2=D2, fd=f, angle=ang, Re=Re, method='Hooper') * (D1 / D2) ** 4 if D2 < D1 else diffuser_conical(Di1=D1, Di2=D2, fd=f, angle=ang, Re=Re, method='Hooper'))
report('Hooper reducers and expanders', [(a['K'], b) for a, b in zip(app({'call': calls})['call'], ref)], 1e-10)
# valve coefficient below and above the choked limit
models, ref = [], []
for i in range(200):
    P1, P2, q, FL = random.uniform(200, 3000), 0, random.uniform(5, 80), random.uniform(.6, .95); P2 = random.uniform(5, P1 - 5); rho, pv = random.uniform(850, 999), random.uniform(.5, 40); D = 5000.0
    mk = lambda t, i, p: {'id': i, 'type': t, 'name': i, 'p': p}
    models.append({'nodes': [mk('source', 's', dict(qMode='fixed', Q=q, pMode='fixed', P=P1, rho=rho, mu=1, Pv=pv, z=0, bt='pipe')), mk('cv', 'v', dict(cvMode='find', FL=FL)), mk('sink', 'k', dict(qMode='solved', pMode='fixed', P=P2, bt='pipe'))],
                   'links': [{'id': 'a', 'from': 's', 'to': 'v'}, {'id': 'b', 'from': 'v', 'to': 'k'}]})
    kv = size_control_valve_l(rho=rho, Psat=pv * 1e3, Pc=22064e3, mu=1e-3, P1=(P1 + 101.325) * 1e3, P2=(P2 + 101.325) * 1e3, Q=q / 3600, FL=FL, allow_laminar=False); ref.append(kv * 1.1560992283536566)
rr = app({'models': models})['results']; report('Control valve coefficient, choked and not (IEC 60534)', [(a['res']['v']['Cv'], b) for a, b in zip(rr, ref)], 2e-4)
print(f"INFO  {sum(bool(a['res']['v'].get('choked')) for a in rr)} of {len(rr)} of those valves were choked. fluids uses rounded constants, which explains the 0.01% differences.")
# water by temperature
T = list(range(1, 100, 5)); w = app({'call': [{'f': 'waterProps', 'a': [t]} for t in T]})['call']
report('Water density against CoolProp, 1 to 96 C', [(a['rho'], PropsSI('D', 'T', t + 273.15, 'P', 101325, 'Water')) for a, t in zip(w, T)], 5e-5)
report('Water viscosity against CoolProp', [(a['mu'], PropsSI('V', 'T', t + 273.15, 'P', 101325, 'Water') * 1e3) for a, t in zip(w, T)], 1e-3)
report('Water vapour pressure against CoolProp', [(a['Pv'], PropsSI('P', 'T', t + 273.15, 'Q', 0, 'Water') / 1e3) for a, t in zip(w, T)], 1e-3)
# pump curve: passes through the three points, never above shutoff
calls, ref, top = [], [], []
for _ in range(200):
    H0 = random.uniform(10, 200); Hr = H0 * random.uniform(.5, .99); Hx = Hr * random.uniform(.1, .95); Qr = random.uniform(5, 300); Qx = Qr * random.uniform(1.1, 2); p = dict(hMode='curve', H0=H0, Hr=Hr, Hx=Hx, Qr=Qr, Qx=Qx, speed=100)
    for q, h in ((0, H0), (Qr, Hr), (Qx, Hx)): calls.append({'f': 'pumpH', 'a': [p, q]}); ref.append(h)
    for k in range(1, 40): top.append((p, Qx * k / 40, H0))
report('Pump curve through its three points', list(zip(app({'call': calls})['call'], ref)), 1e-10)
h = app({'call': [{'f': 'pumpH', 'a': [p, q]} for p, q, _ in top]})['call']; over = sum(a > t[2] + 1e-9 for a, t in zip(h, top)); bad += over > 0; print(f"{'PASS' if not over else 'FAIL'}  Pump curve never above shutoff head: {len(top)} points, {over} above")
print('\nALL PASS' if not bad else f'\n{bad} FAILED'); sys.exit(bool(bad))
