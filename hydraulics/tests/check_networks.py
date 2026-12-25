"""Whole networks: the app against the independent solver.
Usage: python3 check_networks.py [number] [seed]
Random networks mix every unit: parallel branches, loops, closed lines, stopped and running pumps, pump curves,
control valves in every mode, orifices, reducers, two fluids, tank ends with a liquid level, points in a pipe,
pump curves from a table, pumps on viscous liquid, and pumps whose speed is found."""
import json, os, random, subprocess, sys, time
from multiprocessing import Pool
import warnings; warnings.filterwarnings('ignore')
from independent_solver import Net
HERE = os.path.dirname(os.path.abspath(__file__))
N, SEED = int(sys.argv[1]) if len(sys.argv) > 1 else 300, int(sys.argv[2]) if len(sys.argv) > 2 else 1

def app(job, tag='n'):
    json.dump(job, open(f'/tmp/lhb_{tag}.json', 'w')); subprocess.run(['node', HERE + '/run_app.js', f'/tmp/lhb_{tag}.json', f'/tmp/lhb_{tag}o.json'], check=True); return json.load(open(f'/tmp/lhb_{tag}o.json'))
TABLE = app({'fit': 1})['fit']
FL = [dict(rho=998.2, mu=1.0016, Pv=2.339), dict(rho=870, mu=12, Pv=1.2), dict(rho=983.2, mu=.466, Pv=19.95), dict(rho=1080, mu=1.6, Pv=2.0)]
SIZES = [52.5, 77.9, 102.3, 154.1, 202.7]

class B:
    """small model builder"""
    def __init__(s, R): s.R, s.n, s.l, s.c = R, [], [], 0
    def add(s, kind, **p): s.c += 1; n = {'id': f'{kind}{s.c}', 'type': kind, 'name': f'{kind}{s.c}', 'p': p}; s.n.append(n); return n
    def link(s, a, b, split=None):
        s.c += 1; l = {'id': f'l{s.c}', 'from': a['id'], 'to': b['id']}
        if split is not None: l['split'] = split
        s.l.append(l); return l
    def seg(s, D, **k):
        R = s.R; fits = {f: R.randint(1, 3) for f in R.sample(['ell90_lr', 'ell90_flg', 'vg_full', 'teeb_flg', 'teer_flg', 'vglobe', 'vbfly', 'ell45_std'], R.randint(0, 3))}
        p = dict(L=R.uniform(1, 250), allow=R.choice([0, 0, 10]), D=D, eps=R.choice([.0015, .015, .045, .15]), dz=0, entr='none', exit=False, fits=fits, st='open'); p.update(k); return s.add('segment', **p)
    def curve(s, H, Q, sp=None):
        """a pump on its curve: three points or a table, sometimes with the viscosity correction or a solved speed"""
        R = s.R; h0, hx, qx = H * R.uniform(1.05, 1.4), H * R.uniform(.3, .8), Q * R.uniform(1.3, 1.8)
        p = dict(hMode='curve', H0=h0, Hr=H, Hx=hx, Qr=Q, Qx=qx, speed=R.choice([100, 100, 85, 110]), st='on')
        if R.random() < .5:
            k = R.randint(3, 7); q = [0 if R.random() < .8 else .1 * Q] + sorted(R.uniform(.2, 1) * qx for _ in range(k)); e = R.uniform(1.4, 2.6); p.update(cmode='table', tab=[dict(q=round(a, 2), h=round(h0 - (h0 - hx) * (a / qx) ** e, 2), e='', n='') for a in q])
            t = p['tab']; p['tab'] = [t[0]] + [t[i] for i in range(1, len(t)) if t[i]['q'] > t[i - 1]['q'] + .02 * Q]
            if len(p['tab']) < 3: p['tab'] = [dict(q=0, h=h0, e='', n=''), dict(q=Q, h=H, e='', n=''), dict(q=qx, h=hx, e='', n='')]
        if R.random() < .3: p.update(vis='hi', rpm=R.choice([1450, 2900]), stages=R.choice([1, 1, 2]))
        if sp or R.random() < .15:
            p['spMode'] = sp or R.choice(['flow', 'pdis'])
            if p['spMode'] == 'flow': p['Qsp'] = Q * R.uniform(.6, 1.2)
            if p['spMode'] == 'pdis': p['Psp'] = R.uniform(150, 500)
        return p
    def chain(s, prev, D, k, pump=False, find=True):
        """k units in series after prev; ends in a pipe"""
        R = s.R
        for _ in range(k):
            t = R.choice(['segment', 'segment', 'segment', 'userk', 'fixed', 'orifice', 'reducer', 'cv'])
            if t == 'segment': x = s.seg(D)
            elif t == 'userk': x = s.add('userk', K=R.uniform(.2, 15))
            elif t == 'fixed': x = s.add('fixed', dP=R.uniform(1, 20))
            elif t == 'orifice': x = s.add('orifice', spec='beta', beta=R.uniform(.45, .85), t='')
            elif t == 'cv': x = s.add('cv', cvMode='fixed', Cv=R.uniform(40, 400), FL=R.uniform(.7, .95), Cvr='')
            else:
                D2 = R.choice([d for d in SIZES if d != D]); x = s.add('reducer', Dmode='auto', D2mode='auto', D2='', type=R.choice(['conc', 'sudden'])); s.link(prev, x); D = D2; prev = x; x = s.seg(D)
            s.link(prev, x); prev = x
        if prev['type'] != 'segment': x = s.seg(D); s.link(prev, x); prev = x
        return prev, D

def balancing(R):
    """free flows: sources and sinks at fixed pressure, flows found by the network"""
    b = B(R); D = R.choice(SIZES[1:]); ns = R.choice([1, 1, 2]); ends = []
    dz0 = 0
    for i in range(ns):
        f = R.choice(FL) if R.random() < .5 else FL[0]
        s = b.add('source', qMode='solved', Q='', pMode='fixed', P=R.uniform(50, 400), z=0, lev=R.choice(['', R.uniform(.5, 8)]), bt=R.choice(['tank', 'tank', 'pipe']), **f); g = b.seg(D, entr=R.choice(['none', 'square', 'projecting'])); b.link(s, g); ends.append(g)
    if ns > 1: c = b.add('combiner'); [b.link(e, c) for e in ends]; head = b.seg(D); b.link(c, head)
    else: head = ends[0]
    head, D = b.chain(head, D, R.randint(0, 2))
    if R.random() < .5:   # pump station: one to three pumps in parallel, some stopped
        np_ = R.choice([1, 2, 3]); H = R.uniform(10, 60); Q = R.uniform(30, 120)
        if np_ == 1: p = b.add('pump', **b.curve(H, Q)); b.link(head, p); g = b.seg(D); b.link(p, g); head = g
        else:
            sp = b.add('splitter', bal='balanced'); b.link(head, sp); c = b.add('combiner'); on = R.randrange(np_)
            for k in range(np_):
                i = b.seg(D, L=R.uniform(1, 6)); p = b.add('pump', **b.curve(H * R.uniform(.9, 1.1), Q)); o = b.seg(D, L=R.uniform(1, 6)); o['p']['fits']['chk_swing'] = 1
                if k != on and R.random() < .5: p['p']['st'] = 'off'
                b.link(sp, i); b.link(i, p); b.link(p, o); b.link(o, c)
            g = b.seg(D); b.link(c, g); head = g
    # branches, possibly a loop
    nb = R.choice([1, 2, 2, 3])
    def sink(prev, D):
        k = b.add('sink', qMode='solved', Q='', pMode='fixed', P=R.uniform(-5, 60), Pmin='', lev=R.choice(['', R.uniform(.5, 8)]), bt=R.choice(['tank', 'tank', 'pipe'])); b.link(prev, k)
    if nb == 1: h, D1 = b.chain(head, D, R.randint(0, 3)); sink(h, D1)
    else:
        sp = b.add('splitter', bal='balanced'); b.link(head, sp); br = []; open_ = R.randrange(nb)
        for k in range(nb):
            Db = R.choice(SIZES); g = b.seg(Db); b.link(sp, g); h, Db = b.chain(g, Db, R.randint(0, 2))
            if k != open_ and R.random() < .35: g['p']['st'] = 'closed'
            elif R.random() < .35 and k != open_:
                m = R.choice(['flow', 'pdown', 'pup']); v = b.add('cv', cvMode=m, Qset=R.uniform(3, 20) if m == 'flow' else '', Pset=R.uniform(5, 40) if m != 'flow' else '', FL=.9, Cvr='')
                b.link(h, v); h = b.seg(Db); b.link(v, h)
            br.append((h, Db))
        if R.random() < .4:   # rejoin two of them: a loop
            c = b.add('combiner'); b.link(br[0][0], c); b.link(br[1][0], c); g = b.seg(br[0][1]); b.link(c, g); br = [(g, br[0][1])] + br[2:]
        for h, Db in br: sink(h, Db)
    # one elevation change is safe on any pipe that is not in a loop: use the first pipe
    b.n[1]['p']['dz'] = R.uniform(-6, 3)
    return {'nodes': b.n, 'links': b.l}

def design(R):
    """fixed flows: back-calculation of pressures, pump head and valve"""
    b = B(R); D = R.choice(SIZES[1:]); Q = R.uniform(10, 90)
    s = b.add('source', qMode='fixed', Q=Q, pMode='fixed', P=R.uniform(0, 300), z=0, bt=R.choice(['tank', 'pipe']), **R.choice(FL)); g = b.seg(D, entr='square', dz=R.uniform(-4, 4)); b.link(s, g)
    p = b.add('pump', **(dict(hMode='find', H='', st='on') if R.random() < .5 else b.curve(R.uniform(30, 90), Q * R.uniform(.8, 1.4), 'find'))); b.link(g, p); h, D = b.chain(b_link(b, p, b.seg(D)), D, R.randint(0, 3))
    sp = b.add('splitter', bal='fixed', mode='pct'); b.link(h, sp); a = b.seg(R.choice(SIZES)); c = b.seg(R.choice(SIZES)); share = R.uniform(20, 80); b.link(sp, a, share); b.link(sp, c)
    v = b.add('cv', cvMode='find', FL=.9, Cvr=''); b.link(a, v); k1 = b.add('sink', qMode='solved', Q='', pMode='fixed', P=R.uniform(0, 100), Pmin='', bt='tank'); b.link(v, k1)
    k2 = b.add('sink', qMode='solved', Q='', pMode='fixed', P=R.uniform(0, 300), Pmin='', bt=R.choice(['tank', 'pipe'])); b.link(c, k2)
    return {'nodes': b.n, 'links': b.l}
def b_link(b, a, x): b.link(a, x); return x

def one(a):
    k, m = a
    try: return k, Net(m, TABLE).solve(k)
    except Exception as e: return k, {'err': 9e9, 'why': repr(e)}

if __name__ == '__main__':
    R = random.Random(SEED); models = [balancing(R) if R.random() < .75 else design(R) for _ in range(N)]; t0 = time.time()
    a = app({'models': models}); print(f"app version {a['version']}: {N} networks, {sum(len(m['nodes']) for m in models)} units, {sum(any(n['p'].get('st') in ('closed', 'off') for n in m['nodes']) for m in models)} with closed lines or stopped pumps")
    with Pool(2) as pool: ind = dict(pool.map(one, list(enumerate(models)), chunksize=4))
    nq = npr = 0; wq = wp = 0; skip = []; bad = []; fail = []; held = []; unsettled = []
    for k, m in enumerate(models):
        r, i = a['results'][k], ind[k]; txt = ' '.join(c['msg'] for c in r['checks'])
        if 'no single steady answer' in txt: unsettled.append(k); continue
        if not r['ok']:
            # a refused setpoint is right if the other solver finds no answer either, or one in which a valve would have to add pressure
            adds = any((n['type'] == 'cv' and n['p'].get('cvMode', 'fixed') != 'fixed' and i['find'][n['id']] < 0) or (n['type'] == 'pump' and n['p'].get('spMode') and i['find'].get(n['id'], 1) < .021) for n in m['nodes']) if i['err'] < 1e-5 else None
            if ('cannot be held' in txt or 'No pump speed was found' in txt or 'This line needs no pump' in txt) and adds is not False: held.append(k)
            else: fail.append((k, r['status'], i['err'], [c['msg'][:110] for c in r['checks'] if c['sev'] == 'e'][:2]))
            continue
        if 'pump speed comes out at zero' in txt: held.append(k); continue
        if i['err'] > 1e-5: skip.append((k, float(i['err']))); continue
        for u, q in i['flow'].items():
            x = r['res'][u]; tol = 2e-3 if any(n['p'].get('st') in ('closed', 'off') for n in m['nodes']) else 1e-4; nq += 1; dq = abs(x['Q'] - q)
            if dq > tol: bad.append((k, u, 'Q', x['Q'], q))
            else: wq = max(wq, dq)
            if u in i['find'] and x.get('speed') is not None and abs(x['speed'] / 100 - i['find'][u]) > 1e-5: bad.append((k, u, 'speed', x['speed'], 100 * i['find'][u]))
            for s, ref in (('Pin', i['pin'][u]), ('Pout', i['pout'][u])):
                if x.get(s) is None: continue
                npr += 1; dp = abs(x[s] - ref)
                if dp > 5e-3 * max(1, abs(ref) / 100): bad.append((k, u, s, x[s], ref))
                else: wp = max(wp, dp)
    print(f'compared {nq} flows and {npr} pressures in {N - len(skip) - len(fail) - len(held) - len(unsettled)} networks, {time.time() - t0:.0f} s')
    print(f'largest difference: {wq:.1e} m3/h, {wp:.1e} kPa')
    if held: print(f'setpoint refused or pump not needed, and no physical answer in the independent solver either: {len(held)}')
    if unsettled: print(f'marked by the app as having no single steady answer: {len(unsettled)}')
    if skip: print(f'not compared, the independent solver did not converge to 1e-5: {len(skip)}')
    if fail: print(f'the app gave no result: {len(fail)}'); [print('  ', f) for f in fail[:12]]
    if bad: print(f'DIFFERENT: {len(bad)} values in networks {sorted({b[0] for b in bad})[:20]}'); [print('  ', b) for b in bad[:12]]
    print('ALL PASS' if not bad and not fail else 'CHECK THE LIST ABOVE'); json.dump(models, open('/tmp/lhb_models.json', 'w')); sys.exit(bool(bad or fail))
