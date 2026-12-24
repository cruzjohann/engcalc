"""Checks of single features against hand calculations written out here (no app code used for the expected values)."""
import json, math, os, subprocess, sys
import fluids
from fluids.control_valve import FF_critical_pressure_ratio_l
HERE = os.path.dirname(os.path.abspath(__file__)); bad = []; G = 9.81; PA = 101.325
def app(job): json.dump(job, open('/tmp/lhb_f.json', 'w')); subprocess.run(['node', HERE + '/run_app.js', '/tmp/lhb_f.json', '/tmp/lhb_fo.json'], check=True); return json.load(open('/tmp/lhb_fo.json'))
def ok(name, cond, info=''): print(('PASS  ' if cond else 'FAIL  ') + name + (f'   {info}' if info != '' else '')); bad.append(name) if not cond else None
def near(name, a, b, tol=1e-6): ok(name, a is not None and abs(a - b) <= tol * max(1, abs(b)), f'app {a:.6g}, hand {b:.6g}' if a is not None else 'no value')
W = dict(rho=998.2, mu=1.002, Pv=2.339)
def src(**k): return ('source', dict(dict(bt='tank', qMode='fixed', Q=30, pMode='fixed', P=0, z=0, fluid='w20', T=20, **W), **k))
def snk(**k): return ('sink', dict(dict(bt='tank', qMode='solved', Q='', pMode='solved', P='', Pmin=''), **k))
def seg(**k): return ('segment', dict(dict(L=100, allow=0, D=100, eps=.045, dz=0, entr='none', exit=False, fits={}, st='open', Pr='', hp='', hpx=''), **k))
def pump(**k): return ('pump', dict(dict(st='on', hMode='fixed', H=30, H0='', Qr='', Hr='', Qx='', Hx='', speed=100, eff='', effx='', NPSHr='', NPSHrx='', Hso=''), **k))
def cv(**k): return ('cv', dict(dict(cvMode='fixed', Cv=50, Qset='', Pset='', Cvr='', FL=.9), **k))
def orf(**k): return ('orifice', dict(dict(spec='beta', beta=.5, d='', t=''), **k))
def line(*u): return {'nodes': [{'id': f'u{i}', 'type': t, 'name': f'{t} {i}', 'p': p} for i, (t, p) in enumerate(u)], 'links': [{'id': f'l{i}', 'from': f'u{i}', 'to': f'u{i+1}'} for i in range(len(u) - 1)]}
def run(m): return app({'models': [m]})['results'][0]
def msgs(r, sev=None): return ' | '.join(c['msg'] for c in r['checks'] if sev in (None, c['sev']))
v = lambda q, D: q / 3600 / (math.pi / 4 * (D / 1000) ** 2)
def fr(q, D, L, eps, rho=998.2, mu=1.002): V = v(q, D); return fluids.friction.Colebrook(rho * V * D / mu, eps / D) * L / (D / 1000) * rho * V * V / 2000

# 1 high point
r = run(line(src(P=20, bt='pipe'), seg(L=200, dz=-5, hp=6, hpx=80), snk(bt='pipe'))); V = v(30, 100); near('High point pressure', r['res']['u1']['Php'], 20 - 998.2 * G * 6 / 1000 - fr(30, 100, 80, .045), 1e-6); ok('  and vacuum warning', 'under vacuum' in msgs(r, 'w'))
r = run(line(src(P=20, bt='pipe'), seg(L=200, dz=-5, hp=12.5), snk(bt='pipe'))); ok('High point below vapour pressure is an error', 'below the vapour pressure' in msgs(r, 'e')); near('  no distance: full loss taken', r['res']['u1']['Php'], 20 - 998.2 * G * 12.5 / 1000 - fr(30, 100, 200, .045), 1e-6)
ok('High point below the ends is refused', 'above both ends' in msgs(run(line(src(), seg(dz=5, hp=3), snk()))))
# 2 orifice jet
r = run(line(src(P=600, bt='pipe'), seg(L=5), orf(beta=.4), seg(L=5), snk(bt='pipe'))); e = r['res']['u2']; ar = .4 ** 2; Cc = .63 + .37 * ar ** 3; Pi = e['Pin'] - 998.2 * V * V / 2000; near('Orifice jet pressure (Bernoulli)', e['Pjet'], Pi + 998.2 / 2000 * V * V * (1 - 1 / (Cc * ar) ** 2), 1e-9)
r = run(line(src(P=73, bt='pipe'), seg(L=5), orf(beta=.3), seg(L=5), snk(bt='pipe'))); ok('Orifice cavitation is reported', 'Cavitation' in msgs(r, 'e'), msgs(r, 'e')[:70])
# 3 choked valve: flow held at the limit
m = line(src(qMode='solved', Q='', P=500, bt='pipe', Pv=19.95, rho=983.2, mu=.466), cv(Cv=20, FL=.85), seg(L=1, D=300), snk(pMode='fixed', P=-60, bt='pipe')); r = run(m); q = r['res']['u1']['Q']; Vv = v(q, 300)
lim = .85 ** 2 * (500 + PA - FF_critical_pressure_ratio_l(19.95, 22064.) * 19.95); near('Choked valve flow, fixed coefficient', q, 20 / 1.1560992283536566 * math.sqrt(lim / 100 / (983.2 / 999)), 1e-6); ok('  and it is reported as choked', 'Choked' in msgs(r, 'e') and r['res']['u1']['choked'])
m['nodes'][3]['p']['P'] = -70; near('  lower outlet pressure adds no flow', run(m)['res']['u1']['Q'], q, 1e-9)
# 4 blocked line, pipe rating
C = dict(hMode='curve', H0=60, Qr=30, Hr=50, Qx=50, Hx=30, speed=90)
r = run(line(src(P=100, z=2, qMode='solved', Q=''), seg(L=10, dz=-1), pump(**C), seg(dz=4, Pr=600), snk(pMode='fixed', P=50))); near('Highest pressure with the line blocked', r['res']['u3']['Pnf'], 100 + 998.2 * G / 1000 * (1 + .9 ** 2 * 60), 1e-9); ok('  rating 600 kPa: warning only', 'above the pipe rating' not in msgs(r, 'e') and '600' not in msgs(r, 'e'))
r = run(line(src(P=100, z=2, qMode='solved', Q=''), seg(L=10, dz=-1), pump(**C), seg(dz=4, Pr=550), snk(pMode='fixed', P=50))); ok('  rating 550 kPa: blocked-line warning', 'If the line is blocked' in msgs(r, 'w'))
r = run(line(src(P=100, qMode='solved', Q=''), seg(L=10), pump(**C), seg(Pr=60), snk(pMode='fixed', P=50))); ok('  rating 60 kPa: operating-pressure error', 'above the pipe rating' in msgs(r, 'e'))
r = run(line(src(P=100), seg(L=10), pump(H=20), seg(Pr=900), snk())); ok('  fixed-head pump: asks for the shutoff head', 'Enter the shutoff head' in msgs(r, 'w'))
# 5 pump efficiency and NPSH required along the curve
r = run(line(src(P=100, bt='pipe', Q=''), seg(L=10), pump(**dict(C, speed=100), eff=75, effx=60, NPSHr=2, NPSHrx=4), seg(L=300), snk(pMode='fixed', P=100, bt='pipe')) if False else line(src(P=100, bt='pipe', qMode='solved', Q=''), seg(L=10), pump(**dict(C, speed=100), eff=75, effx=60, NPSHr=2, NPSHrx=4), seg(L=300), snk(pMode='fixed', P=100, bt='pipe'))); p = r['res']['u2']; x = p['Q']
near('Efficiency at the operating flow', p['eff'], 75 * x * (50 - x) / (30 * 20) + 60 * x * (x - 30) / (50 * 20), 1e-9); near('NPSH required at the operating flow', p['NPSHr'], 2 + (x * x - 900) / (2500 - 900) * 2 if x > 30 else 2, 1e-9)
n = math.log(30 / 10) / math.log(50 / 30); near('Operating head on H = H0 - A*Q^n', p['Hop'], 60 - 10 * (x / 30) ** n, 1e-9); near('Shaft power', p['Pshaft'], 998.2 * G * p['Hop'] * x / 3600 / 1000 / (p['eff'] / 100), 1e-9)
# 6 system curve against a hand calculation
m = line(src(P=10, bt='pipe', qMode='solved', Q=''), seg(L=10), pump(**C), seg(L=300, dz=8), snk(pMode='fixed', P=60, bt='pipe')); s = app({'system': [{'model': m, 'id': 'u2', 'q': [5, 20, 35, 50]}]})['system'][0]
for pt in s: near(f"System curve at {pt['q']} m3/h", pt['H'], 8 + (60 - 10 + fr(pt['q'], 100, 310, .045)) * 1000 / (998.2 * G), 1e-7)
# 7 a pressure at a point in a pipe is static
r = run(line(src(P=200, bt='pipe'), seg(), snk(bt='pipe'))); near('Point in a pipe: arrival pressure (static to static)', r['res']['u2']['P'], 200 - fr(30, 100, 100, .045), 1e-9)
r = run(line(src(P=200, bt='tank'), seg(entr='square'), snk(bt='pipe'))); Re = 998.2 * V * 100 / 1.002; near('Tank to a point in a pipe: velocity head and entrance loss', r['res']['u2']['P'], 200 - fr(30, 100, 100, .045) - (1 + .5 + 160 / Re) * 998.2 * V * V / 2000, 1e-9)
# 8 erosional velocity
r = run(line(src(Q=250, P=900), seg(L=10, entr='square'), snk(bt='pipe'))); ve = 100 / math.sqrt(998.2 * .0624279606) * .3048; near('Erosional velocity share', r['res']['u1']['vePct'], v(250, 100) / ve * 100, 1e-9); ok('  and the warning', 'erosional' in msgs(r, 'w'))
# 9 two different fluids, free flows (v1.0 stopped early here)
N = lambda i, u: {'id': i, 'type': u[0], 'name': i, 'p': u[1]}
m = {'nodes': [N('a', src(qMode='solved', Q='', P=80)), N('b', src(qMode='solved', Q='', P=60, rho=870, mu=30, Pv=1)), N('sa', seg(L=50, entr='square')), N('sb', seg(L=50, entr='square')), N('c', ('combiner', {})), N('o', seg(L=200, exit=True)), N('k', snk(pMode='fixed', P=0))], 'links': [{'id': str(i), 'from': x, 'to': y} for i, (x, y) in enumerate([('a', 'sa'), ('b', 'sb'), ('sa', 'c'), ('sb', 'c'), ('c', 'o'), ('o', 'k')])]}
r = run(m); R = r['res']; ok('  one Source takes backflow: only the other fluid goes on', R['sb']['Q'] < 0 and abs(R['o']['rho'] - 998.2) < 1e-9 and abs(R['sb']['rho'] - 998.2) < 1e-9); m['nodes'][0]['p']['P'] = 62
r = run(m); R = r['res']; ok('Two Sources with different fluids converge', r['ok'], r['status']); near('  mixed density', R['o']['rho'], (R['sa']['Q'] * 998.2 + R['sb']['Q'] * 870) / (R['sa']['Q'] + R['sb']['Q']), 1e-8)
# 10 on and off
P2 = dict(C, speed=100)
def station(s1, s2): return {'nodes': [N('a', src(qMode='solved', Q='', P=50)), N('i', seg(L=5, entr='square')), N('sp', ('splitter', {'bal': 'balanced'})), N('i1', seg(L=2)), N('p1', pump(**dict(P2, st=s1))), N('o1', seg(L=2, fits={'chk_swing': 1})), N('i2', seg(L=2)), N('p2', pump(**dict(P2, st=s2))), N('o2', seg(L=2, fits={'chk_swing': 1})), N('c', ('combiner', {})), N('o', seg(L=200, exit=True)), N('k', snk(pMode='fixed', P=0))],
    'links': [{'id': str(i), 'from': x, 'to': y} for i, (x, y) in enumerate([('a', 'i'), ('i', 'sp'), ('sp', 'i1'), ('i1', 'p1'), ('p1', 'o1'), ('sp', 'i2'), ('i2', 'p2'), ('p2', 'o2'), ('o1', 'c'), ('o2', 'c'), ('c', 'o'), ('o', 'k')])]}
r1, r2 = run(station('on', 'off')), run(station('on', 'on')); ok('Standby pump stopped: all flow through the other', r1['ok'] and r1['res']['p2']['Q'] == 0 and abs(r1['res']['p1']['Q'] - r1['res']['o']['Q']) < 1e-9); ok('Both running: equal flows, more in total', abs(r2['res']['p1']['Q'] - r2['res']['p2']['Q']) < 1e-6 and r2['res']['o']['Q'] > r1['res']['o']['Q'], f"{r1['res']['o']['Q']:.1f} then {r2['res']['o']['Q']:.1f} m3/h")
r = run(station('off', 'off')); ok('Both stopped: no flow, solved without an error', r['ok'] and abs(r['res']['o']['Q']) < 1e-9 and not msgs(r, 'e'), msgs(r, 'e')); r = run(line(src(), seg(), seg(st='closed'), snk())); ok('Fixed flow into a closed line is refused', not r['ok'] and 'fixed flow' in msgs(r, 'e'))
r = run(line(src(P=100, qMode='solved', Q=''), seg(), pump(**C), seg(st='closed'), snk(pMode='fixed', P=0))); ok('Pump against a closed line is reported', r['ok'] and 'closed line' in msgs(r, 'e')); near('  with its shutoff pressure', r['res']['u2']['Pout'], 100 + 998.2 * G * .81 * 60 / 1000, 1e-9)
# 11 bad inputs are refused with the name of the field
T = [('length', line(src(), seg(L=''), snk())), ('length', line(src(), seg(L=-50), snk())), ('length allowance', line(src(), seg(allow=-100), snk())), ('inside diameter', line(src(), seg(D=0), snk())), ('roughness', line(src(), seg(eps=''), snk())), ('roughness', line(src(), seg(eps=60), snk())), ('elevation', line(src(), seg(dz=''), snk())), ('fitting quantity', line(src(), seg(fits={'ell90_lr': -2}), snk())),
     ('flow rate', line(src(Q=''), seg(), snk())), ('flow rate', line(src(Q=-5), seg(), snk())), ('pressure', line(src(P=''), seg(), snk())), ('absolute zero', line(src(P=-150), seg(), snk())), ('density', line(src(rho=0), seg(), snk())), ('viscosity', line(src(mu=''), seg(), snk())), ('0 to 100', line(src(fluid='watT', T=130), seg(), snk())),
     ('efficiency', line(src(), seg(), pump(eff=150), seg(), snk())), ('differential head', line(src(), seg(), pump(H=''), seg(), snk())), ('NPSH required', line(src(), seg(), pump(NPSHr=-1), seg(), snk())), ('Pump curve', line(src(), seg(), pump(**dict(C, Hr=65)), seg(), snk())), ('Pump curve', line(src(), seg(), pump(**dict(C, Qx=20)), seg(), snk())), ('speed', line(src(), seg(), pump(**dict(C, speed='')), seg(), snk())),
     ('valve coefficient', line(src(), seg(), cv(Cv=''), seg(), snk())), ('F_L', line(src(), seg(), cv(FL=1.4), seg(), snk())), ('coefficient K', line(src(), seg(), ('userk', {'K': ''}), seg(), snk())), ('pressure drop', line(src(), seg(), ('fixed', {'dP': ''}), seg(), snk())), ('ratio', line(src(), seg(), orf(beta=1.2), seg(), snk())), ('thickness', line(src(), seg(), orf(t=-1), seg(), snk())), ('rating', line(src(), seg(Pr=-1), snk()))]
rs = app({'models': [m for _, m in T]})['results']; miss = [(w, msgs(r)[:80]) for (w, _), r in zip(T, rs) if r['ok'] or w.lower() not in msgs(r, 'e').lower()]; ok(f'{len(T)} bad inputs refused, each naming the field', not miss, miss or '')
r = run(line(src(), seg(L=0, fits={'ell90_lr': 1}), snk())); ok('Length 0 with fittings is allowed', r['ok'])
print('\nALL PASS' if not bad else f'\n{len(bad)} FAILED: {bad}'); sys.exit(bool(bad))
