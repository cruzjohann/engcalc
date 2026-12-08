"""
Chaudhry, Applied Hydraulic Transients, 3rd ed., Chapter 12: leak and partial blockage
detection by the frequency response, replicated with the transfer matrix method.

System (Section 12-3): single frictionless pipe from a constant-head reservoir to an
oscillating valve. L = 1600 m, D = 0.3 m, a = 1200 m/s, H0 = 50 m, Q0 = 0.1 m3/s, k = 0.1.
Point matrices: blockage Eq. 12-3, leak Eq. 12-8. Valve: Eqs. 8-133 to 8-135.
Head fluctuation plotted as |h|/H0 (no-fault peak = 2k = 0.2, as in Figs. 12-2 to 12-8).
PPFR: |h|/H0 at the odd harmonics (wr = 1, 3, 5, ...), joined.
TPFR: |h|/H0 at the even harmonics (wr = 2, 4, 6, ...), joined.
Johann Cruz
"""

import numpy as np

g = 9.80665
L, D, a, H0, Q0, k, tau0 = 1600.0, 0.3, 1200.0, 50.0, 0.1, 0.1, 1.0
A = np.pi * D ** 2 / 4
ZC = a / (g * A)                      # characteristic impedance
WTH = 2 * np.pi * a / (4 * L)         # theoretical frequency, wr = w / wth
V0 = Q0 / A


def field(x, w):
    b = w * x / a
    return np.array([[np.cos(b), -1j * np.sin(b) / ZC], [-1j * ZC * np.sin(b), np.cos(b)]])


def P_block(dH0):                    # Eq. 12-3
    return np.array([[1, 0], [-2 * dH0 / Q0, 1]], dtype=complex)


def P_leak(QL):                      # Eq. 12-8, HL = H0 (no friction)
    return np.array([[1, -QL / (2 * H0)], [0, 1]], dtype=complex)


def hv(wr, fault=None):
    """|h|/H0 at the valve. fault = ('B', x, dH0) or ('L', x, QL)."""
    w = wr * WTH
    if fault is None:
        U = field(L, w)
    else:
        kind, x, val = fault
        P = P_block(val) if kind == 'B' else P_leak(val)
        U = field(L - x, w) @ P @ field(x, w)
    q1 = -(2 * H0 * k / tau0) / (U[1, 0] - 2 * H0 / Q0 * U[0, 0])     # Eq. 8-133
    return abs(U[1, 0] * q1) / H0                                        # Eq. 8-135


def pfr(wr, fault=None):
    return np.array([hv(w, fault) for w in np.atleast_1d(wr)])


def ppfr(fault=None, wmax=100):
    wr = np.arange(1, wmax + 1, 2.0)
    return wr, pfr(wr, fault)


def tpfr(fault=None, wmax=100):
    wr = np.arange(2, wmax + 1, 2.0)
    return wr, pfr(wr, fault)


def leak_flow(DL_over_D, Cd=0.6):    # Eq. 12-7
    return Cd * np.pi * (DL_over_D * D) ** 2 / 4 * np.sqrt(2 * g * H0)


def count_humps(y, tol=1e-6):
    """Number of local maxima in a sequence, plateaus counted once."""
    d = np.sign(np.round(np.diff(y), 9))
    d = d[d != 0]
    return int(np.sum((d[:-1] > 0) & (d[1:] < 0)))


def first_extremum(y):
    d = np.sign(np.round(np.diff(y), 9)); d = d[d != 0]
    i = np.where(np.diff(d) != 0)[0]
    return ('P' if d[0] > 0 else 'T') if len(i) else None


def blockage_position(y, wmax=100):
    """Eqs. 12-5 and 12-6 from the PPFR."""
    N = count_humps(y)
    first = first_extremum(y)
    xb = 2 * N / wmax
    return (xb if first == 'P' else 1 - xb), N, first


def leak_position(y_even):
    """Eq. 12-9 from the TPFR: period of its pattern by spectral analysis."""
    y = y_even - y_even.mean()
    n = len(y)
    nfft = 1 << 16
    spec = np.abs(np.fft.rfft(y * np.hanning(n), nfft))
    freq = np.fft.rfftfreq(nfft, d=2.0)          # cycles per unit wr (samples 2 apart)
    i = np.argmax(spec[1:]) + 1
    dw = 1 / freq[i]                              # apparent period in wr
    # the even-harmonic samples alias the true period 2L/(L-XL); both readings
    return dw
