"""Second calculation of the leaking valve line, written separately in Python.

Method of characteristics for one pipe between a tank and a leaking valve. It shares no code with the demo and
treats friction in another way:
  - unsteady friction (Vardy and Brown 2003) by the full sum over the history of the flow, with the weights
    integrated exactly over each step. The demo uses a sum of exponentials.
  - friction over a step is the average of its start and end, found by repeated correction. The demo extrapolates.
  - the pressure at the valve comes from a Newton solution for the square root of the head. The demo halves an interval.
"""
import math
import numpy as np

G, NU = 9.80665, 1.0e-6


def friction_factor(re, rel):
    """Darcy friction factor: 64/Re below 2,300, Haaland above 4,000, a straight line between."""
    re = np.maximum(re, 1e-9)
    haaland = lambda x: (-1.8 * np.log10((rel / 3.7) ** 1.11 + 6.9 / x)) ** -2
    u = np.clip((re - 2300) / 1700, 0, 1)
    between = 64 / 2300 * (1 - u) + haaland(4000.0) * u
    return np.where(re < 2300, 64 / re, np.where(re > 4000, haaland(np.maximum(re, 4000)), between))


def run(gap, leak, T, friction=True, kick=0.06, bypass=0.0, t_open=0.0, ramp=10.0,
        L=1600.0, D=0.3, a=1200.0, H0=50.0, rough=5e-5, N=20):
    """Pressure head at the valve at every step. gap: closed share at static pressure. leak, bypass: m3/s at static pressure."""
    A = math.pi * D * D / 4
    Z = a / (G * A)
    dx = L / N
    dt = dx / a
    steps = int(round(T / dt))
    Hc = H0 / gap
    K = leak / ((Hc - H0) * math.sqrt(H0))
    Kb = bypass / math.sqrt(H0)

    # mean weight of the unsteady friction over each step of the history
    re0 = max(2300.0, leak / A * D / NU)
    B = re0 ** math.log10(15.29 / re0 ** 0.0567) / 12.86
    tau = 4 * NU / D ** 2 * dt * np.arange(steps + 2)
    e = np.array([math.erf(math.sqrt(B * x)) for x in tau])
    W = np.diff(e) / (2 * math.sqrt(B) * tau[1])
    cu = 16 * NU / (G * D * D * A) * dx
    cs = dx / (2 * G * D * A * A)
    steady = lambda q: friction_factor(np.abs(q) * D / (A * NU), rough / D) * q * np.abs(q) * cs if friction else 0 * q

    def at_valve(cp, x, kb):
        """x = sqrt(H) from H + Z * outflow(H) = cp"""
        for _ in range(60):
            open_ = x * x < Hc
            f = x * x + Z * (K * (Hc - x * x) * x * open_ + kb * x) - cp
            d = 2 * x + Z * (K * (Hc - 3 * x * x) * open_ + kb)
            step = f / d
            x = max(x - step, 1e-9)
            if abs(step) < 1e-13 * (1 + x):
                break
        return x

    # steady flow with its small friction loss, plus a quarter wave
    q = leak
    for _ in range(60):
        h = H0 - N * float(steady(np.array([q]))[0])
        q = K * (Hc - h) * math.sqrt(h)
    i = np.arange(N + 1)
    Q = np.full(N + 1, q)
    H = H0 * (1 + kick * np.sin(np.pi / 2 * i / N)) - i * float(steady(np.array([q]))[0])

    dQ = np.zeros((steps + 1, N + 1))                      # change of flow in each step, latest first when read backwards
    J = steady(Q)
    x = math.sqrt(H[N])
    out = np.zeros(steps + 1)
    out[0] = H[N]
    for n in range(steps):
        known = cu * (W[1:n + 1] @ dQ[n:0:-1]) if friction and n else np.zeros(N + 1)
        kb = Kb * min(1.0, max(0.0, (n * dt - t_open) / ramp)) if bypass else 0.0
        Jn = J.copy()
        for _ in range(4 if friction else 1):
            cp = H[:-1] + Z * Q[:-1] - (J[:-1] + Jn[1:]) / 2          # arrives at nodes 1..N
            cm = H[1:] - Z * Q[1:] + (J[1:] + Jn[:-1]) / 2            # arrives at nodes 0..N-1
            Hn, Qn = np.empty(N + 1), np.empty(N + 1)
            Hn[1:-1] = (cp[:-1] + cm[1:]) / 2
            Qn[1:-1] = (cp[:-1] - cm[1:]) / (2 * Z)
            Hn[0] = H0
            Qn[0] = (H0 - cm[0]) / Z
            x = at_valve(cp[-1], x, kb)
            Hn[N] = x * x
            Qn[N] = (cp[-1] - Hn[N]) / Z
            if friction:
                Jn = steady(Qn) + known + cu * W[0] * (Qn - Q)
        dQ[n + 1] = Qn - Q
        H, Q, J = Hn, Qn, Jn
        out[n + 1] = H[N]
    return dt, out
