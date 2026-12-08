"""
Time-domain check of chaudhry_ch12.py by the method of characteristics (no shared code).
Single frictionless pipe, reservoir to oscillating valve (Chaudhry Ch. 12 system), with a
leak (orifice to atmosphere, Q_L = C_L sqrt(H)) or a partial blockage (dH = K Q|Q|) at one
node. Valve: Q = Cv tau sqrt(H), tau = 1 + k sin(w t).
Returns |h|/H0 at the valve: the Fourier component at the forcing frequency, and half the
trough-to-peak swing.
Johann Cruz
"""

import numpy as np

g = 9.80665
L, D, a, H0, Q0, tau0 = 1600.0, 0.3, 1200.0, 50.0, 0.1, 1.0
A = np.pi * D ** 2 / 4
B = a / (g * A)
NR = 256                           # reaches
DT = L / NR / a
WTH = 2 * np.pi * a / (4 * L)


def run(wr, k=0.1, kind=None, xfrac=None, val=0.0, T=80.0, Tavg=20.0):
    w = wr * WTH
    m = None if kind is None else int(round(xfrac * NR))
    QL0 = val if kind == 'L' else 0.0
    dH0 = val if kind == 'B' else 0.0
    CL = QL0 / np.sqrt(H0)
    K = dH0 / Q0 ** 2
    Hres = H0 + dH0
    Cv = Q0 / (tau0 * np.sqrt(H0))
    Hl = np.full(NR + 1, H0); Hr = Hl.copy()
    Ql = np.full(NR + 1, Q0); Qr = Ql.copy()
    if kind == 'L':
        Ql[:m + 1] = Q0 + QL0; Qr[:m] = Q0 + QL0
    if kind == 'B':
        Hl[:m + 1] = Hres; Hr[:m] = Hres
    rec, ts = [], []
    j = np.arange(1, NR)
    if m is not None:
        j = j[j != m]
    for it in range(1, int(T / DT) + 1):
        t = it * DT
        tau = tau0 + k * np.sin(w * t)
        Cp = Hr[:-1] + B * Qr[:-1]
        Cm = Hl[1:] - B * Ql[1:]
        nHl = Hl.copy(); nHr = Hr.copy(); nQl = Ql.copy(); nQr = Qr.copy()
        Hj = 0.5 * (Cp[j - 1] + Cm[j]); Qj = (Cp[j - 1] - Cm[j]) / (2 * B)
        nHl[j] = nHr[j] = Hj; nQl[j] = nQr[j] = Qj
        nHl[0] = nHr[0] = Hres; nQl[0] = nQr[0] = (Hres - Cm[0]) / B
        cpv = Cp[-1]; c = Cv * tau * B
        s = (-c + np.sqrt(c * c + 4 * cpv)) / 2
        nHl[NR] = nHr[NR] = s * s; nQl[NR] = nQr[NR] = (cpv - s * s) / B
        if m is not None:
            cp, cm = Cp[m - 1], Cm[m]
            if kind == 'L':
                a_ = 2 / B
                y = (-CL + np.sqrt(CL * CL + 4 * a_ * (cp + cm) / B)) / (2 * a_)
                Hp = y * y
                nHl[m] = nHr[m] = Hp; nQl[m] = (cp - Hp) / B; nQr[m] = (Hp - cm) / B
            else:
                r, bb = cp - cm, 2 * B
                Qp = (-bb + np.sqrt(bb * bb + 4 * K * r)) / (2 * K) if r >= 0 else (bb - np.sqrt(bb * bb - 4 * K * r)) / (2 * K)
                nHl[m] = cp - B * Qp; nHr[m] = cm + B * Qp; nQl[m] = nQr[m] = Qp
        Hl, Hr, Ql, Qr = nHl, nHr, nQl, nQr
        if t > T - Tavg:
            rec.append(Hl[NR]); ts.append(t)
    ts = np.array(ts); h = np.array(rec) - H0
    f = w / (2 * np.pi)
    nper = int(Tavg * f); sel = ts >= ts[-1] - nper / f + 1e-9
    Acomp = 2 * np.mean(h[sel] * np.exp(-1j * w * ts[sel]))
    return abs(Acomp) / H0, 0.5 * (h[sel].max() - h[sel].min()) / H0
