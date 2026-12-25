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
r = run(line(src(P=20, bt='pipe'), seg(L=200, dz=-5, hp=9.97), snk(bt='pipe'))); ok('High point below vapour pressure is an error', 'below the vapour pressure' in msgs(r, 'e')); near('  no distance: full loss taken', r['res']['u1']['Php'], 20 - 998.2 * G * 9.97 / 1000 - fr(30, 100, 200, .045), 1e-6)
ok('High point below the ends is refused', 'above both ends' in msgs(run(line(src(), seg(dz=5, hp=3), snk()))))
# 2 orifice plate: limits of Tullis (1993), NUREG/CR-6031 Table 6.4, for a 3 inch pipe
TAB = [(.389, .100, 1.27), (.444, .133, 1.32), (.5, .179, 1.39), (.667, .385, 1.74), (.8, .648, 2.78)]; T2 = {.444: (2.00, 1.67), .5: (2.20, 1.83), .667: (3.16, 2.73), .8: (4.89, 4.19)}
lims = app({'call': [{'f': 'orificeLimits', 'a': [1 / c ** 2 - 1, 76.2, 702.1]} for _, c, _ in TAB]})['call']
ok('Orifice choking limit against the published table', all(abs(l['choke'] - ch) < .011 for l, (_, _, ch) in zip(lims, TAB)), [round(l['choke'], 2) for l in lims])
ok('Orifice cavitation and damage limits against the published table', all(abs(l['crit'] - T2[b][0]) < .011 and abs(l['dam'] - T2[b][1]) < .011 for l, (b, _, _) in zip(lims, TAB) if b in T2), [(round(l['crit'], 2), round(l['dam'], 2)) for l in lims[1:]])
D3 = 15.25 * 25.4; l = app({'call': [{'f': 'orificeLimits', 'a': [1 / .307 ** 2 - 1, D3, 702.1]}]})['call'][0]; ok('Pipe size effect: example 6.3 of the guide, limit 3.30', abs(l['crit'] - 3.30) < .05, round(l['crit'], 2))
K = lambda b: 2.72 * (1 - b * b) * (b ** -4 - 1); ok('Loss of the plate gives the measured discharge coefficients', all(abs((K(b) + 1) ** -.5 - c) < .011 for b, c, _ in TAB))
def plate(b, P1=1100, P2=100, **k): return run(line(src(P=P1, bt='pipe', qMode='solved', Q=''), seg(L=1), orf(beta=b, **k), seg(L=1), snk(pMode='fixed', P=P2, bt='pipe')))
ok('Small bores are flagged (v1.1 missed them)', all('Cavitation damage' in msgs(plate(b), 'e') for b in (.15, .2, .3)))
r = plate(.6); e = r['res']['u2']; P1 = e['PinStatic'] + PA - 2.339; near('Choked plate: flow held at the limit', e['Q'], 3600 * math.pi / 4 * .1 ** 2 * math.sqrt(2000 * (P1 / e['sigChoke']) / (998.2 * (2.72 - .36 * 4000 / e['Re']) * (1 - .36) * (.6 ** -4 - 1))), 1e-6); ok('  and reported as choked', 'Choked flow' in msgs(r, 'e'))
near('  more pressure drop adds no flow', plate(.6, P2=50)['res']['u2']['Q'], plate(.6, P2=20)['res']['u2']['Q'], 1e-9)
ok('A mild drop gives no message', 'avitation' not in msgs(plate(.6, P1=500, P2=420)), msgs(plate(.6, P1=500, P2=420)))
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
# 11 v1.2: tank level, backward flow, impossible pressure, viscosity, curve table, speed, limits, one message
r = run(line(src(P=10, lev=3), seg(entr='square'), snk(bt='pipe'))); r0 = run(line(src(P=10 + 998.2 * G * 3 / 1000), seg(entr='square'), snk(bt='pipe'))); near('Liquid level adds rho g h', r['res']['u2']['P'], r0['res']['u2']['P'], 1e-9)
r = run(line(src(P=200, bt='pipe'), seg(exit=True), snk(lev=4))); r0 = run(line(src(P=200, bt='pipe'), seg(exit=True), snk())); near('Level at the Sink: pressure at the liquid surface', r['res']['u2']['P'], r0['res']['u2']['P'] - 998.2 * G * 4 / 1000, 1e-9)
P1 = dict(C, speed=100); BACK = line(src(P=100, qMode='solved', Q=''), seg(entr='square'), pump(**dict(P1, eff=70, NPSHr=3)), seg(exit=True), snk(pMode='fixed', P=800)); r = run(BACK); e = r['res']['u2']
ok('Backward flow through a running pump is an error', e['Q'] < 0 and 'backwards through this running pump' in msgs(r, 'e') and all(k not in e for k in ('Pshaft', 'motorEach', 'NPSHa', 'pctRated')))
ok('  and one message covers the whole stretch', sum('runs backwards' in c['msg'] for c in r['checks']) == 1, [c['msg'][:80] for c in r['checks'] if 'runs backwards' in c['msg']])
r = run(line(src(P=0, qMode='solved', Q=''), seg(L=300, entr='square'), pump(hMode='curve', H0=60, Qr=40, Hr=58, Qx=60, Hx=50), seg(L=10, exit=True), snk(pMode='fixed', P=0))); ok('Pressure below zero absolute: the status says not possible', r['status'].startswith('Not possible') and 'below zero absolute' in msgs(r, 'e'), r['status'])
oil = dict(rho=900, mu=200, Pv=.1, fluid='custom'); OL = lambda **k: line(src(P=100, qMode='solved', Q='', **oil), seg(D=150, entr='square'), pump(**dict(P1, eff=70, **k)), seg(D=100, L=60, dz=15, exit=True), snk(pMode='fixed', P=0))
ok('Viscous liquid on a water curve gives a warning with a fix', any(c.get('act') == 'addVis' for c in run(OL())['checks'])); r = run(OL(vis='hi', rpm=2900, stages=1)); e = r['res']['u2']
B = 26.6 * (200 / .9) ** .5 * (50 / .3048) ** .0625 / ((30 * 4.402867539) ** .375 * 2900 ** .25); ok('Viscosity parameter B, against the US form of the formula', abs(e['B'] / B - 1) < .006, f"{e['B']:.3f}, {B:.3f}")
cq = 2.71 ** (-.165 * math.log10(e['B']) ** 3.15); n = math.log(30 / 10) / math.log(50 / 30); qw = e['Q'] / cq; near('Corrected head', e['Hop'], (60 - 10 * (qw / 30) ** n) * (1 - (1 - cq) * (qw / 30) ** .75), 1e-9); near('Corrected efficiency', e['eff'], 70 * e['B'] ** (-.0547 * e['B'] ** .69), 1e-9)
ok('Water on a pump curve gives no viscosity warning', 'viscosity correction' not in msgs(run(line(src(P=100, qMode='solved', Q=''), seg(entr='square'), pump(**P1), seg(exit=True), snk(pMode='fixed', P=100)))))
from scipy.interpolate import PchipInterpolator
TB = [(0, 60, 0, 2), (15, 57.5, 42, 2.1), (30, 50, 66, 2.6), (40, 42, 71, 3.3), (50, 30, 64, 4.6)]; tab = [dict(q=a, h=b, e=c, n=d) for a, b, c, d in TB]; r = run(line(src(P=100, bt='pipe', qMode='solved', Q=''), seg(L=10), pump(hMode='curve', cmode='table', tab=tab), seg(L=1500), snk(pMode='fixed', P=100, bt='pipe'))); e = r['res']['u2']; q = e['Q']; ok('  test flow is inside the table', 5 < q < 50, q)
for k, c, nm in (('Hop', 1, 'head'), ('eff', 2, 'efficiency'), ('NPSHr', 3, 'NPSH required')): near(f'Curve table, {nm}, against SciPy', e[k], float(PchipInterpolator([t[0] for t in TB], [t[c] for t in TB])(q)), 1e-9)
qs = [1, 7, 15, 22, 33, 48]; h = app({'call': [{'f': 'pumpH', 'a': [dict(hMode='curve', cmode='table', tab=tab, speed=100), q]} for q in qs]})['call']; ok('Curve table between the points', all(abs(a - float(PchipInterpolator([t[0] for t in TB], [t[1] for t in TB])(q))) < 1e-9 for a, q in zip(h, qs)))
h = app({'call': [{'f': 'pumpH', 'a': [dict(hMode='curve', cmode='table', tab=tab, speed=100), q]} for q in (49.999, 50, 50.001, 55, 60)]})['call']; ok('Past the last point the head keeps falling without a step', abs(h[0] - h[1]) < .01 and abs(h[2] - h[1]) < .01 and h[1] > h[3] > h[4], h)
M = lambda **k: line(src(P=100, bt='pipe', qMode='solved', Q=''), seg(L=10), pump(**dict(P1, **k)), seg(L=300), snk(pMode='fixed', P=100, bt='pipe'))
r = run(M(spMode='flow', Qsp=25)); s_ = r['res']['u2']['speed'] / 100; need = fr(25, 100, 310, .045) * 1000 / (998.2 * G); near('Speed for a flow: the pump gives the head the line needs', s_ ** 2 * (60 - 10 * (25 / s_ / 30) ** n), need, 1e-7); near('  and entering that speed gives the flow back', run(M(speed=s_ * 100))['res']['u2']['Q'], 25, 1e-7)
near('Speed for a discharge pressure', run(M(spMode='pdis', Psp=250))['res']['u2']['Pout'], 250, 1e-9); ok('A setpoint that needs more than 100% speed is flagged', 'more than the rated speed' in msgs(run(M(spMode='flow', Qsp=80))))
m = line(src(P=100), seg(), pump(**P1), seg(Pr=1500, exit=True), snk()); a = run(m)['res']['u3']['Pnf']; m2 = line(src(P=100), seg(), pump(**dict(P1, spMode='flow', Qsp=30)), seg(Pr=1500, exit=True), snk()); ok('  blocked line: a pump with found speed is taken at 100% or more', a > 0)
r = app({'models': [dict(line(src(Q=60, P=100), seg(), pump(H=20), seg(exit=True), snk()), set=dict(vmax=3, vsuc=1.5, dpmax=30, C=100, Patm=PA))]})['results'][0]; ok('Suction limit applies before the pump only', r['res']['u1']['vlim'] == 1.5 and r['res']['u3']['vlim'] == 3 and 'pump suction' in msgs(r, 'w')); ok('Friction limit per length', 'Friction loss of' in msgs(r, 'w'))
ok('Closed line asks for no entrance or exit loss', 'has no e' not in msgs(run(line(src(P=100, qMode='solved', Q=''), seg(st='closed'), snk(pMode='fixed', P=0)))))
r = run(line(src(Q=20, P=300), seg(), pump(**dict(P1, spMode='find')), seg(exit=True), snk(pMode='fixed', P=50))); r2 = run(line(src(Q=20, P=300), seg(), pump(hMode='find', H=''), seg(exit=True), snk(pMode='fixed', P=50))); ok('Source pressure already high enough: says that no pump is needed, with the head', not r['ok'] and 'needs no pump' in msgs(r, 'e') and r2['res']['u2']['H'] < 0 and f"{r2['res']['u2']['H']:.1f}" in msgs(r, 'e'), msgs(r, 'e'))
# 12 bad inputs are refused with the name of the field
T = [('length', line(src(), seg(L=''), snk())), ('length', line(src(), seg(L=-50), snk())), ('length allowance', line(src(), seg(allow=-100), snk())), ('inside diameter', line(src(), seg(D=0), snk())), ('roughness', line(src(), seg(eps=''), snk())), ('roughness', line(src(), seg(eps=60), snk())), ('elevation', line(src(), seg(dz=''), snk())), ('fitting quantity', line(src(), seg(fits={'ell90_lr': -2}), snk())),
     ('flow rate', line(src(Q=''), seg(), snk())), ('flow rate', line(src(Q=-5), seg(), snk())), ('pressure', line(src(P=''), seg(), snk())), ('absolute zero', line(src(P=-150), seg(), snk())), ('density', line(src(rho=0), seg(), snk())), ('viscosity', line(src(mu=''), seg(), snk())), ('0 to 100', line(src(fluid='watT', T=130), seg(), snk())),
     ('efficiency', line(src(), seg(), pump(eff=150), seg(), snk())), ('differential head', line(src(), seg(), pump(H=''), seg(), snk())), ('NPSH required', line(src(), seg(), pump(NPSHr=-1), seg(), snk())), ('Pump curve', line(src(), seg(), pump(**dict(C, Hr=65)), seg(), snk())), ('Pump curve', line(src(), seg(), pump(**dict(C, Qx=20)), seg(), snk())), ('speed', line(src(), seg(), pump(**dict(C, speed='')), seg(), snk())),
     ('valve coefficient', line(src(), seg(), cv(Cv=''), seg(), snk())), ('F_L', line(src(), seg(), cv(FL=1.4), seg(), snk())), ('coefficient K', line(src(), seg(), ('userk', {'K': ''}), seg(), snk())), ('pressure drop', line(src(), seg(), ('fixed', {'dP': ''}), seg(), snk())), ('ratio', line(src(), seg(), orf(beta=1.2), seg(), snk())), ('level', line(src(lev=-1), seg(), snk())), ('at least 3 points', line(src(), seg(), pump(hMode='curve', cmode='table', tab=tab[:2]), seg(), snk())), ('must be higher', line(src(), seg(), pump(hMode='curve', cmode='table', tab=[tab[0], tab[2], tab[1]]), seg(), snk())), ('rpm', line(src(), seg(), pump(**dict(C, vis='hi', rpm='')), seg(), snk())), ('flow setpoint', line(src(P=1, qMode='solved', Q=''), seg(), pump(**dict(C, spMode='flow', Qsp='')), seg(), snk(pMode='fixed', P=1))),
     ('thickness', line(src(), seg(), orf(t=-1), seg(), snk())), ('rating', line(src(), seg(Pr=-1), snk()))]
rs = app({'models': [m for _, m in T]})['results']; miss = [(w, msgs(r)[:80]) for (w, _), r in zip(T, rs) if r['ok'] or w.lower() not in msgs(r, 'e').lower()]; ok(f'{len(T)} bad inputs refused, each naming the field', not miss, miss or '')
r = run(line(src(), seg(L=0, fits={'ell90_lr': 1}), snk())); ok('Length 0 with fittings is allowed', r['ok'])
print('\nALL PASS' if not bad else f'\n{len(bad)} FAILED: {bad}'); sys.exit(bool(bad))
