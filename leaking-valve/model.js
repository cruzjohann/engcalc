/* Leaking valve on one uniform pipe: method of characteristics.  Johann Cruz.
   Tank (constant head) - pipe - closed valve whose seal leaks to atmosphere.
   The leak runs through a gap that the line pressure closes:  Q = K (Hc - H) sqrt(H).
   Wall friction: steady part (Darcy, from the flow at each instant) plus unsteady part (Vardy and Brown 2003).
   Optional at the valve: a bypass to atmosphere, or an accumulator with a throttle. */
(function (root) {
  'use strict';
  const g = 9.80665, rho = 999, nu = 1.0e-6, Hatm = 101325 / (rho * g);
  const PIPE = { L: 1600, D: 0.3, a: 1200, H0: 50, rough: 0.00005 };
  // Unsteady wall friction, Vardy and Brown (2003), smooth pipe, turbulent flow:
  //   W(tau) = exp(-B tau) / (2 sqrt(pi tau)),  tau = 4 nu t / D^2,  B = Re^k / 12.86,  k = log10(15.29 / Re^0.0567)
  const A0 = 1 / (2 * Math.sqrt(Math.PI));
  const decayB = Re => Math.pow(Re, Math.log10(15.29 / Math.pow(Re, 0.0567))) / 12.86;
  // 1/sqrt(tau) as a sum of exponentials (non-negative coordinate descent on the relative error)
  function fitWeights(dT) {
    const n = 18, e = [], rows = [], t0 = dT / 60, t1 = 0.05, e0 = 6;
    for (let i = 0; i < n; i++) e.push(e0 * Math.pow(80 / dT / e0, i / (n - 1)));
    for (let k = 0; k < 300; k++) { const t = t0 * Math.pow(t1 / t0, k / 299), w = A0 / Math.sqrt(t); rows.push(e.map(x => Math.exp(-x * t) / w)); }
    const c = new Array(n).fill(1), r = rows.map(a => 1 - a.reduce((s, v, j) => s + v * c[j], 0)), nn = e.map((_, j) => rows.reduce((s, a) => s + a[j] * a[j], 0));
    for (let it = 0; it < 4000; it++) for (let j = 0; j < n; j++) {
      let d = 0; for (let k = 0; k < rows.length; k++) d += rows[k][j] * r[k];
      const cj = Math.max(0, c[j] + d / nn[j]), dc = cj - c[j]; if (dc) { c[j] = cj; for (let k = 0; k < rows.length; k++) r[k] -= rows[k][j] * dc; }
    }
    return { e, c, worst: Math.max(...r.map(Math.abs)) };
  }
  // Darcy friction factor: laminar below Re 2,300, Haaland above 4,000, straight line between
  function darcy(Re, rel) {
    const lam = x => 64 / x, tur = x => Math.pow(-1.8 * Math.log10(Math.pow(rel / 3.7, 1.11) + 6.9 / x), -2);
    if (Re < 2300) return lam(Math.max(Re, 1e-9)); if (Re > 4000) return tur(Re);
    const u = (Re - 2300) / 1700; return lam(2300) * (1 - u) + tur(4000) * u;
  }
  const cache = {};
  class Line {
    constructor(p) {
      Object.assign(this, PIPE, p && p.pipe);
      this.N = (p && p.N) || 20;
      this.A = Math.PI * this.D * this.D / 4; this.Z = this.a / (g * this.A);
      this.dx = this.L / this.N; this.dt = this.dx / this.a; this.T4 = 4 * this.L / this.a;
      this.set(Object.assign({ gap: 0.4, leak: 0.008, friction: true, bypass: 0, accV: 0, accR: 0 }, p));
      this.k2 = 16 * nu / (g * this.D * this.D * this.A) * this.dx; this.k3 = this.dx / (2 * g * this.D * this.A * this.A); this.toRe = this.D / (this.A * nu);
      this.friction0();
      this.reset(p && p.kick != null ? p.kick : 0.02);
    }
    friction0() {                                                     // weights for the Reynolds number of the leak at static pressure
      const dT = 4 * nu * this.dt / (this.D * this.D), key = dT.toPrecision(8), f = cache[key] || (cache[key] = fitWeights(dT)); this.fit = f;
      this.Re0 = Math.max(2300, this.leak * this.toRe); this.B = decayB(this.Re0);
      this.E = f.e.map(x => Math.exp(-(x + this.B) * dT)); this.W = f.c.map((c, j) => c * (1 - this.E[j]) / ((f.e[j] + this.B) * dT));
    }
    loss(q) { const v = Math.abs(q); return v < 1e-12 ? 0 : darcy(v * this.toRe, this.rough / this.D) * q * v * this.k3; }   // steady head loss of one reach, m
    set(p) {
      ['gap', 'leak', 'friction', 'bypass', 'accV', 'accR'].forEach(k => { if (p[k] !== undefined) this[k] = p[k]; });
      this.Hc = this.H0 / this.gap; this.K = this.leak / ((this.Hc - this.H0) * Math.sqrt(this.H0));
      this.accC = this.accV * (this.H0 + Hatm);                       // isothermal gas: V (H + Hatm) = const
      if (this.accV > 0 && !(this.V > 0)) { this.V = this.accC / ((this.H ? this.H[this.N] : this.H0) + Hatm); this.qa = 0; }
      if (!(this.accV > 0)) { this.V = 0; this.qa = 0; }
    }
    leakFlow(H) { return this.K * Math.max(this.Hc - H, 0) * Math.sqrt(Math.max(H, 0)); }
    bypassFlow(H) { return this.bypass * Math.sqrt(Math.max(H, 0) / this.H0); }
    outflow(H) { return this.leakFlow(H) + this.bypassFlow(H); }
    gapOpen(H) { return Math.min(1, Math.max(0, 1 - H / this.Hc)); }   // share of the free gap still open
    reset(kick) {
      const n = this.N + 1, loss = q => this.friction ? this.loss(q) : 0; let q = this.outflow(this.H0);
      for (let i = 0; i < 40; i++) q = this.outflow(this.H0 - this.N * loss(q));       // steady flow with its small friction loss
      this.H = new Float64Array(n); this.Q = new Float64Array(n).fill(q); this.H2 = new Float64Array(n); this.Q2 = new Float64Array(n);
      for (let i = 0; i < n; i++) this.H[i] = this.H0 * (1 + kick * Math.sin(Math.PI / 2 * i / this.N)) - i * loss(q);
      this.y = this.E.map(() => new Float64Array(n)); this.Jn = new Float64Array(n); this.Jo = null; this.t = 0;
      if (this.accV > 0) { this.V = this.accC / (this.H0 + Hatm); this.qa = 0; }
    }
    accFlow(H) {                                                      // flow into the vessel for a valve head H
      const f = q => { const V = Math.max(1e-6, this.V - this.dt / 2 * (this.qa + q)); return this.accC / V - Hatm + this.accR * q - H; };
      let lo = -3, hi = 3; for (let i = 0; i < 44; i++) { const m = (lo + hi) / 2; if (f(m) > 0) hi = m; else lo = m; } return (lo + hi) / 2;
    }
    step() {
      const { N, H, Q, Z, H2, Q2, y } = this, J = this.friction ? i => { let s = 0; for (let j = 0; j < y.length; j++) s += y[j][i]; return this.loss(Q[i]) + this.k2 * s; } : () => 0;
      const js = new Float64Array(N + 1), jo = this.Jo;
      for (let i = 0; i <= N; i++) { const j = J(i); js[i] = jo ? 1.5 * j - 0.5 * jo[i] : j; this.Jn[i] = j; }   // friction at mid step
      if (jo) { this.Jo = this.Jn; this.Jn = jo; } else { this.Jo = this.Jn; this.Jn = new Float64Array(N + 1); }
      for (let i = 1; i < N; i++) { const cp = H[i - 1] + Z * Q[i - 1] - js[i - 1], cm = H[i + 1] - Z * Q[i + 1] + js[i + 1]; H2[i] = (cp + cm) / 2; Q2[i] = (cp - cm) / (2 * Z); }
      H2[0] = this.H0; Q2[0] = (this.H0 - (H[1] - Z * Q[1] + js[1])) / Z;
      const cp = H[N - 1] + Z * Q[N - 1] - js[N - 1]; let lo = -10 * this.H0, hi = 20 * this.H0;
      for (let i = 0; i < 52; i++) { const m = (lo + hi) / 2, q = this.outflow(m) + (this.accV > 0 ? this.accFlow(m) : 0); if (m + Z * q > cp) hi = m; else lo = m; }
      H2[N] = (lo + hi) / 2; Q2[N] = (cp - H2[N]) / Z;
      if (this.accV > 0) { const q = this.accFlow(H2[N]); this.V -= this.dt / 2 * (this.qa + q); this.qa = q; }
      if (this.friction) for (let j = 0; j < y.length; j++) { const yj = y[j], E = this.E[j], W = this.W[j]; for (let i = 0; i <= N; i++) yj[i] = E * yj[i] + W * (Q2[i] - Q[i]); }
      this.H2 = H; this.Q2 = Q; this.H = H2; this.Q = Q2; this.t += this.dt;
    }
    // where the swing stops without friction: two heads, equally far above and below static, with the same outflow
    limit() {
      if (this.accV > 0) return null;
      const f = x => this.outflow(this.H0 * (1 + x)) - this.outflow(this.H0 * (1 - x));
      if (f(0.004) >= 0) return 0;
      let a = 0.004; for (let x = 0.01; x <= 1.0001; x += 0.005) { if (f(Math.min(x, 1)) >= 0) { let lo = a, hi = Math.min(x, 1); for (let i = 0; i < 50; i++) { const m = (lo + hi) / 2; if (f(m) < 0) lo = m; else hi = m; } return (lo + hi) / 2; } a = x; }
      return 1;
    }
    // growth rate (1/s) and frequency (Hz) of the lowest natural frequency, for the slope S of the outflow curve and a steady flow q.
    // Transfer matrix of the pipe with wall friction, closed by the valve: u11 - S u21 = 0, solved by repeated substitution.  [re, im]
    mode(S, q) {
      const mul = (x, y) => [x[0] * y[0] - x[1] * y[1], x[0] * y[1] + x[1] * y[0]], inv = x => { const d = x[0] * x[0] + x[1] * x[1]; return [x[0] / d, -x[1] / d]; };
      const root = x => { const m = Math.sqrt(Math.hypot(x[0], x[1])), t = Math.atan2(x[1], x[0]) / 2; return [m * Math.cos(t), m * Math.sin(t)]; };
      const K = 4 * nu / (this.D * this.D), Bk = decayB(Math.max(2300, q * this.toRe)) * K, c = this.a / (2 * this.L), V = q / this.A, d = 1e-3 * V;
      const F = v => darcy(v * this.D / nu, this.rough / this.D) * v * v / (2 * this.D), R = (F(V + d) - F(V - d)) / (2 * d);   // steady part
      let s = [0, Math.PI * c];
      for (let i = 0; i < 60; i++) {
        const u = inv(s), w = root(inv([s[0] + Bk, s[1]])), k = 2 * Math.sqrt(K), r = this.friction ? root([1 + R * u[0] + k * w[0], R * u[1] + k * w[1]]) : [1, 0];
        const x = [S * this.Z * r[0], S * this.Z * r[1]], y = mul([1 - x[0], -x[1]], inv([1 + x[0], x[1]])), l = mul([Math.log(Math.hypot(y[0], y[1])), Math.PI + Math.atan2(y[1], y[0])], inv(r));
        s = [l[0] * c, l[1] * c];
      }
      return { growth: s[0], f: s[1] / (2 * Math.PI) };
    }
    slopeAtStatic() { const d = 1e-3 * this.H0; return (this.outflow(this.H0 + d) - this.outflow(this.H0 - d)) / (2 * d); }
  }
  const api = { Line, PIPE, g, rho, nu, Hatm, darcy, decayB };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.LeakingValve = api;
})(typeof window !== 'undefined' ? window : globalThis);
