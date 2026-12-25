"""A second network solver, written separately from the app.

It shares no code with the app. Friction, Hooper 2K, reducers and valve choking come from the open-source
`fluids` library; the equations are solved with SciPy. A closed line or a stopped pump is not removed
(as the app does); it is kept as a line with an extremely high resistance, so the app's handling of closed
lines is checked by a different route.
"""
import math
import numpy as np
from scipy.optimize import root
from scipy.interpolate import PchipInterpolator
import fluids
from fluids.fittings import contraction_conical, diffuser_conical
from fluids.control_valve import FF_critical_pressure_ratio_l

G = 9.81
R_CLOSED = 1e10      # kPa per m3/h through a closed line
KV_K = 1 / 1.1560992283536566


def darcy(Re, eD):
    fc = lambda r: fluids.friction.Colebrook(r, eD)
    if Re <= 1800: return 64 / Re
    if Re >= 2100: return fc(Re)
    return 64 / 1800 + (fc(2100) - 64 / 1800) * (Re - 1800) / 300


def vel(q, D): return abs(q) / 3600 / (math.pi / 4 * (D / 1000) ** 2)


def seg_loss(p, q, rho, mu, table):
    D = p['D']; v = vel(q, D)
    if v == 0: return 0.0
    Re = rho * v * D / 1000 / (mu / 1000)
    K = darcy(Re, p['eps'] / D) * p['L'] * (1 + p.get('allow', 0) / 100) / (D / 1000)
    for k, c in p.get('fits', {}).items():
        K += c * fluids.fittings.Hooper2K(D / 25.4, Re, K1=table[k]['k1'], Kinfty=table[k]['ki'])
    if p.get('entr', 'none') != 'none': K += 160 / Re + (1.0 if p['entr'] == 'projecting' else 0.5)
    if p.get('exit'): K += 2 if Re <= 1800 else 1 if Re >= 2100 else 2 - (Re - 1800) / 300
    if q < 0 and any(k.startswith('chk') and c > 0 for k, c in p.get('fits', {}).items()): K += 1e12
    return math.copysign(K * rho * v * v / 2000, q)


def reducer_loss(D1, D2, eps, ang, q, rho, mu):
    v = vel(q, D1)
    if v == 0 or D1 == D2: return 0.0
    Re = rho * v * D1 / 1000 / (mu / 1000); f = darcy(Re, eps / D1)
    if D2 < D1: K = contraction_conical(Di1=D1 / 1000, Di2=D2 / 1000, fd=f, angle=ang, Re=Re, method='Hooper') * (D1 / D2) ** 4
    else: K = diffuser_conical(Di1=D1 / 1000, Di2=D2 / 1000, fd=f, angle=ang, Re=Re, method='Hooper')
    return math.copysign(K * rho * v * v / 2000, q)


def orifice_loss(D, b, q, rho, mu):
    v = vel(q, D)
    if v == 0: return 0.0
    Re = rho * v * D / 1000 / (mu / 1000); g = (1 - b ** 2) * (b ** -4 - 1)
    K = (2.72 + b * b * (120 / Re - 1)) * g if Re <= 2500 else (2.72 - b * b * 4000 / Re) * g
    return math.copysign(K * rho * v * v / 2000, q)


def water_curve(p):
    """head against flow at rated speed, and the best efficiency flow"""
    if p.get('cmode') != 'table':
        n = math.log((p['H0'] - p['Hx']) / (p['H0'] - p['Hr'])) / math.log(p['Qx'] / p['Qr'])
        return lambda q: p['H0'] - math.copysign((p['H0'] - p['Hr']) * (abs(q) / p['Qr']) ** n, q), p['Qr']
    t = p['tab']; Q, H = np.array([r['q'] for r in t], float), np.array([r['h'] for r in t], float); f = PchipInterpolator(Q, H); d = f.derivative()
    top = H[0] - min(0, float(d(Q[0]))) * Q[0]; end = float(d(Q[-1])); end = end if end < 0 else min(-1e-6, (H[-1] - H[0]) / (Q[-1] - Q[0]))
    def head(q):
        if q < 0: return top + max(1e-6, (top - H[-1]) / Q[-1] ** 2) * q * q
        if q < Q[0]: return top + min(0, float(d(Q[0]))) * q
        return H[-1] + end * (q - Q[-1]) if q > Q[-1] else float(f(q))
    return head, p['Qr']


def pump_head(p, q, s, nu):
    """head at flow q, speed fraction s and kinematic viscosity nu [cSt]"""
    if p['hMode'] == 'fixed': return p['H']
    curve, bep = water_curve(p); cq = 1.0
    if p.get('vis') == 'hi':                                  # ANSI/HI 9.6.7: flow in m3/h, head per stage in m, viscosity in cSt
        B = 16.5 * nu ** .5 * (curve(bep) * s * s / p.get('stages', 1)) ** .0625 / ((bep * s) ** .375 * (p['rpm'] * s) ** .25)
        if B > 1: cq = 2.71 ** (-.165 * math.log10(B) ** 3.15)
    qw = q / cq / s
    ch = max(.05, 1 - (1 - cq) * (max(0, qw) / bep) ** .75)
    return ch * s * s * curve(qw)


def choke_index(K):
    """Tullis: index (P1 - Pv)/dP at which a thin orifice plate chokes"""
    c = (K + 1) ** -.5
    return np.polyval([7.57, -4.38, 2.28, 1.08], c)


class Net:
    def __init__(self, model, table, patm=101.325):
        self.m, self.table, self.patm = model, table, patm
        self.N = {n['id']: n for n in model['nodes']}
        self.inn = {i: [] for i in self.N}; self.out = {i: [] for i in self.N}
        for l in model['links']: self.out[l['from']].append(l); self.inn[l['to']].append(l)
        # pressure points
        grp = {l['id']: l['id'] for l in model['links']}
        def f(a):
            while grp[a] != a: a = grp[a]
            return a
        for n in model['nodes']:
            if n['type'] in ('splitter', 'combiner'):
                ls = [l['id'] for l in self.inn[n['id']] + self.out[n['id']]]
                for b in ls[1:]: grp[f(b)] = f(ls[0])
        roots = sorted({f(a) for a in grp}); self.pt = {a: roots.index(f(a)) for a in grp}; self.np = len(roots)
        self.el = [n for n in model['nodes'] if n['type'] not in ('source', 'sink', 'splitter', 'combiner')]
        self.bd = [n for n in model['nodes'] if n['type'] in ('source', 'sink')]
        self.ei = {n['id']: k for k, n in enumerate(self.el)}; self.bi = {n['id']: k for k, n in enumerate(self.bd)}
        # values to find; a stopped pump holds no setpoint
        self.fi = [n for n in self.el if (n['type'] == 'pump' and n['p'].get('st') != 'off' and (n['p']['hMode'] == 'find' or self.vsd(n['p']))) or (n['type'] == 'cv' and n['p'].get('cvMode', 'fixed') != 'fixed')]
        self.fk = {n['id']: k for k, n in enumerate(self.fi)}

    @staticmethod
    def vsd(p): return p['hMode'] == 'curve' and p.get('spMode', 'fixed') != 'fixed'     # speed is an unknown

    def upD(self, i):       # pipe ID seen by a unit: nearest pipe upstream, else downstream
        seen = set()
        def up(j):
            if j in seen or not self.inn[j]: return None
            seen.add(j); u = self.N[self.inn[j][0]['from']]
            if u['type'] == 'segment': return u['p']['D']
            if u['type'] == 'reducer': return self.redD(u)[1]
            return None if u['type'] == 'source' else up(u['id'])
        def dn(j, s):
            for l in self.out[j]:
                t = self.N[l['to']]
                if t['id'] in s: continue
                s.add(t['id'])
                if t['type'] == 'segment': return t['p']['D']
                if t['type'] == 'reducer': continue
                d = dn(t['id'], s)
                if d: return d
        n = self.N[i]
        if n['type'] == 'segment': return n['p']['D']
        return up(i) or dn(i, {i})

    def redD(self, n):
        t = self.N[self.out[n['id']][0]['to']]
        while t['type'] != 'segment': t = self.N[self.out[t['id']][0]['to']]
        return self.upD(n['id']), t['p']['D']

    def eps_up(self, i):
        while True:
            n = self.N[i]
            if n['type'] == 'segment': return n['p']['eps']
            if not self.inn[i] or n['type'] == 'source': return 0.045
            i = self.inn[i][0]['from']

    def fluid(self, q, qb):
        """Fluid in every unit: a linear balance of each property over the pressure points, along the actual flow."""
        src = [n for n in self.bd if n['type'] == 'source']; own = lambda n: np.array([n['p']['rho'], n['p']['mu'], n['p']['Pv']], float)
        fl = {i: own(src[0]) for i in self.N}
        for _ in self.N:                                   # legs without flow: the fluid along the drawn direction
            for i in self.N:
                if self.N[i]['type'] == 'source': fl[i] = own(self.N[i])
                else: f = [fl[l['from']] for l in self.inn[i]]; fl[i] = np.array([np.mean([a[0] for a in f]), np.mean([a[1] for a in f]), max(a[2] for a in f)])
        if len(src) < 2 or q is None: return fl
        n = self.np; A = np.zeros((n, n)); B = np.zeros((n, 3)); into = [[] for _ in range(n)]
        for k, e in enumerate(self.el):
            a, b = self.pt[self.inn[e['id']][0]['id']], self.pt[self.out[e['id']][0]['id']]
            if abs(q[k]) > 1e-7: a, b = (a, b) if q[k] > 0 else (b, a); A[b, b] += abs(q[k]); A[b, a] -= abs(q[k]); into[b].append(a)
        pv = np.zeros(n)
        for k, e in enumerate(self.bd):
            if e['type'] == 'source' and qb[k] > 1e-7: j = self.pt[self.out[e['id']][0]['id']]; A[j, j] += qb[k]; B[j] += qb[k] * own(e); pv[j] = max(pv[j], e['p']['Pv'])
            if e['type'] == 'sink' and qb[k] < -1e-7: j = self.pt[self.inn[e['id']][0]['id']]; A[j, j] -= qb[k]; B[j] -= qb[k] * fl[e['id']]; pv[j] = max(pv[j], fl[e['id']][2])
        c = np.linalg.lstsq(A, B, rcond=None)[0]
        for _ in range(n + 1):
            for j in range(n): pv[j] = max([pv[j]] + [pv[a] for a in into[j]])
        live = [A[j, j] > 0 and c[j, 0] > 1 for j in range(n)]; at = lambda j: np.array([c[j, 0], c[j, 1], pv[j]])
        for k, e in enumerate(self.el):
            a, b = self.pt[self.inn[e['id']][0]['id']], self.pt[self.out[e['id']][0]['id']]; j = a if q[k] >= 0 else b
            if abs(q[k]) > 1e-7 and live[j]: fl[e['id']] = at(j)
        for k, e in enumerate(self.bd):
            j = self.pt[(self.out if e['type'] == 'source' else self.inn)[e['id']][0]['id']]
            if live[j] and (e['type'] == 'sink' or qb[k] < -1e-7): fl[e['id']] = at(j)
        return fl

    def dp(self, n, q, pa, f, fl):
        rho, mu, pv = fl[n['id']]; p = n['p']; t = n['type']
        if p.get('st') in ('closed', 'off'): return R_CLOSED * q
        if t == 'segment': return seg_loss(p, q, rho, mu, self.table) + rho * G * p.get('dz', 0) / 1000
        if t == 'pump': return -rho * G * (f if p['hMode'] == 'find' else pump_head(p, q, max(.02, f) if self.vsd(p) else p.get('speed', 100) / 100, mu / rho * 1000)) / 1000
        if t == 'userk': v = vel(q, self.upD(n['id'])); return math.copysign(p['K'] * rho * v * v / 2000, q)
        if t == 'fixed': return p['dP'] * q / math.sqrt(q * q + 1e-4)
        if t == 'reducer': D1, D2 = self.redD(n); return reducer_loss(D1, D2, self.eps_up(n['id']), 30 if p.get('type') == 'conc' else 180, q, rho, mu)
        if t == 'orifice': return orifice_loss(self.upD(n['id']), p['beta'], q, rho, mu)
        if t == 'cv': return f
        raise ValueError(t)

    def cv_residual(self, n, q, pa, pb, fl):
        rho, mu, pv = fl[n['id']]; p = n['p']; v = vel(q, self.upD(n['id']))
        dp = pa - pb
        if dp > 0:
            lim = p.get('FL', 0.9) ** 2 * (pa - rho * v * v / 2000 + self.patm - FF_critical_pressure_ratio_l(pv, 22064.0) * pv)
            dp = min(dp, max(lim, 1e-9))
        kv = p['Cv'] * KV_K          # Q[m3/h] = Kv·sqrt(dP[bar]/SG)
        return dp - math.copysign(100 * rho / 999.0 * (q / kv) ** 2, q)

    def orifice_residual(self, n, q, pa, pb, fl):
        rho, mu, pv = fl[n['id']]; b, D = n['p']['beta'], self.upD(n['id']); v = vel(q, D); dp = pa - pb
        if dp > 0:
            Re = max(1e4, rho * v * D / mu); K = (2.72 - b * b * 4000 / Re) * (1 - b ** 2) * (b ** -4 - 1)
            dp = min(dp, max(1e-9, (pa - rho * v * v / 2000 + self.patm - pv) / choke_index(K)))
        return dp - orifice_loss(D, b, q, rho, mu)

    def solve(self, seed=0, at=None):
        """at: results of the page. Then nothing is solved: the equations below are only evaluated at that answer."""
        nE, nB, nF, nP = len(self.el), len(self.bd), len(self.fi), self.np
        ends = [(self.pt[self.inn[n['id']][0]['id']], self.pt[self.out[n['id']][0]['id']]) for n in self.el]
        bp = [self.pt[(self.out if n['type'] == 'source' else self.inn)[n['id']][0]['id']] for n in self.bd]
        fixP = [n['p']['P'] for n in self.bd if n['p']['pMode'] == 'fixed']; fixQ = [n['p']['Q'] for n in self.bd if n['p']['qMode'] == 'fixed']
        rng = np.random.default_rng(seed); p0 = np.mean(fixP); q0 = max(fixQ) if fixQ and max(fixQ) > 0 else 15.0
        fl = self.fluid(None, None)

        scale = np.array([1.25 if n['type'] == 'pump' and self.vsd(n['p']) else 50.0 for n in self.fi])

        def flowvar(l):
            for i in (l['from'], l['to']):
                if i in self.ei: return nP + self.ei[i]
                if i in self.bi: return nP + nE + self.bi[i]

        def residual(x):
            P, q, qb, f = x[:nP] * 100, x[nP:nP + nE] * 10, x[nP + nE:nP + nE + nB] * 10, x[nP + nE + nB:] * scale
            r = []
            for k, n in enumerate(self.el):
                a, b = ends[k]
                if n['p'].get('st') in ('closed', 'off'): r.append(q[k] - (P[a] - P[b]) / R_CLOSED); continue
                if n['type'] == 'cv' and n['p'].get('cvMode', 'fixed') == 'fixed': r.append(self.cv_residual(n, q[k], P[a], P[b], fl)); continue
                if n['type'] == 'orifice': r.append(self.orifice_residual(n, q[k], P[a], P[b], fl)); continue
                r.append(P[a] - P[b] - self.dp(n, q[k], P[a], f[self.fk[n['id']]] if n['id'] in self.fk else 0, fl))
            bal = np.zeros(nP)
            for k in range(nE): bal[ends[k][0]] -= q[k]; bal[ends[k][1]] += q[k]
            for k, n in enumerate(self.bd): bal[bp[k]] += qb[k] if n['type'] == 'source' else -qb[k]
            r += list(bal)
            for k, n in enumerate(self.bd):
                p = n['p']
                if p['qMode'] == 'fixed': r.append(qb[k] - p['Q'])
                if p['pMode'] == 'fixed':
                    dyn = 0
                    if p.get('bt') == 'pipe': dyn = fl[n['id']][0] * vel(qb[k], self.upD(n['id'])) ** 2 / 2000
                    elif p.get('lev'): dyn = (p['rho'] if n['type'] == 'source' else fl[n['id']][0]) * G * p['lev'] / 1000
                    r.append(P[bp[k]] - dyn - p['P'])
            for n in self.fi:
                p = n['p']; k = self.ei[n['id']]
                if n['type'] == 'pump' and p.get('spMode') == 'flow' and self.vsd(p): r.append(q[k] - p['Qsp'])
                if n['type'] == 'pump' and p.get('spMode') == 'pdis' and self.vsd(p): r.append(P[ends[k][1]] - p['Psp'])
                if n['type'] == 'cv' and p['cvMode'] == 'flow': r.append(q[k] - p['Qset'])
                if n['type'] == 'cv' and p['cvMode'] == 'pdown': r.append(P[ends[k][1]] - p['Pset'])
                if n['type'] == 'cv' and p['cvMode'] == 'pup': r.append(P[ends[k][0]] - p['Pset'])
            for n in self.m['nodes']:
                if n['type'] == 'splitter' and n['p'].get('bal') != 'balanced':
                    qi = x[flowvar(self.inn[n['id']][0])] * 10
                    for l in self.out[n['id']]:
                        if l.get('split') is not None: r.append(x[flowvar(l)] * 10 - (l['split'] / 100 * qi if n['p'].get('mode') != 'flow' else l['split']))
            return np.array(r)

        if at is not None:
            P = np.full(nP, np.nan); num = lambda v: np.nan if v is None else v
            for k, n in enumerate(self.el):
                u = at[n['id']]
                for i, v in ((ends[k][0], u.get('Pin')), (ends[k][1], u.get('Pout'))):
                    if v is not None: P[i] = v
            q = np.array([num(at[n['id']].get('Q')) for n in self.el], float); qb = np.array([num(at[n['id']].get('Q')) for n in self.bd], float)
            def find(u, n):
                if n['type'] == 'pump': return num(u.get('speed')) / 100 if self.vsd(n['p']) else num(u.get('H'))
                return num(u.get('Pin')) - num(u.get('Pout'))
            f = np.array([find(at[n['id']], n) for n in self.fi], float)
            fl = self.fluid(q, qb); e = np.abs(residual(np.concatenate([P / 100, q / 10, qb / 10, f / scale]))); return float(np.nanmax(e)), int(np.isfinite(e).sum()), int(np.isnan(e).sum())

        best = None
        for trial in range(25):
            s = 1.0 if trial == 0 else rng.uniform(0.05, 3)
            x = np.concatenate([np.full(nP, p0 / 100) + (rng.normal(0, .5, nP) if trial else 0), np.full(nE + nB, q0 * s / 10) * (rng.uniform(.3, 1.5, nE + nB) if trial else 1), np.full(nF, 0.8)])
            for _ in range(8):
                sol = root(residual, x, method='hybr' if trial % 3 else 'lm', options={'xtol': 1e-13} if trial % 3 else {'xtol': 1e-13, 'ftol': 1e-15, 'maxiter': 20000})
                x = sol.x; old = fl; fl = self.fluid(x[nP:nP + nE] * 10, x[nP + nE:nP + nE + nB] * 10)
                if all(abs(fl[i][0] - old[i][0]) < 1e-9 and abs(fl[i][1] - old[i][1]) < 1e-11 for i in fl): break
            e = np.max(np.abs(residual(x)))
            if best is None or e < best[0]: best = (e, x.copy(), dict(fl))
            if best[0] < 1e-6: break
        e, x, fl = best
        P, q, qb, f = x[:nP] * 100, x[nP:nP + nE] * 10, x[nP + nE:nP + nE + nB] * 10, x[nP + nE + nB:] * scale
        return dict(err=e, flow={n['id']: q[k] for n, k in ((n, self.ei[n['id']]) for n in self.el)}, bflow={n['id']: qb[k] for k, n in enumerate(self.bd)},
                    pin={n['id']: P[ends[k][0]] for k, n in enumerate(self.el)}, pout={n['id']: P[ends[k][1]] for k, n in enumerate(self.el)}, find={n['id']: f[k] for k, n in enumerate(self.fi)}, fluid=fl)
