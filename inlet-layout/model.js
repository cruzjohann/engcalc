/* Relief valve on an inlet line with changes of bore and one closed side leg.
   Valve: 2J3 geometry (seat 40.7 mm, Cd 0.93, full lift 11.9 mm). Liquid, no friction, no disc damping.
   Works in SI units. Pressures are gauge. */
(function (root) {
  const SEAT = 0.0407, CD = 0.93, XMAX = 0.0119, REST = 0.8, RHO = 1000;
  const AS = Math.PI * SEAT * SEAT / 4;
  const BORE = { 2: 52.5, 3: 77.9, 4: 102.3, 6: 154.1, 8: 202.7, 10: 254.5 }; // mm, Schedule 40
  const area = s => Math.PI * (BORE[s] / 1000) ** 2 / 4;

  /* c = {k N/m, m kg, pset Pa, lift m, a m/s, sections:[{size,len}], leg:null|{size,len,pos 0..1}} */
  function valve(c) {
    const fv = Math.sqrt(c.k / c.m) / (2 * Math.PI), xp = c.pset * AS / c.k, S = xp / c.lift;
    const pbar = c.k * (c.lift + xp) / AS, flim = fv * Math.sqrt(3 + 2 * S);
    return { fv, xp, S, pbar, flim, Lcrit: c.a / (4 * flim), Q: CD * Math.PI * SEAT * c.lift * Math.sqrt(2 * pbar / RHO) };
  }
  /* Sections with the side leg placed: splits the section it falls in. joint = index of the section it follows. */
  function layout(c) {
    const s = c.sections.map(q => ({ len: q.len, size: q.size, A: area(q.size) }));
    if (!c.leg) return { s, leg: null };
    const tot = s.reduce((t, q) => t + q.len, 0); let x = Math.min(0.98, Math.max(0.02, c.leg.pos)) * tot, i = 0;
    while (i < s.length - 1 && x > s[i].len + 1e-9) { x -= s[i].len; i++; }
    if (x > s[i].len - 0.02 && i < s.length - 1) return { s, leg: { joint: i, len: c.leg.len, A: area(c.leg.size), size: c.leg.size } };
    x = Math.min(s[i].len - 0.01, Math.max(0.01, x));
    s.splice(i, 1, { ...s[i], len: x }, { ...s[i], len: s[i].len - x });
    return { s, leg: { joint: i, len: c.leg.len, A: area(c.leg.size), size: c.leg.size } };
  }
  /* Flow at the closed valve end for unit flow swing at the vessel. Zero at a natural frequency.
     Multiplied by cos(kl) of the leg, so it has no poles. */
  function endFlow(lay, a, f) {
    const w = 2 * Math.PI * f; let P = 0, R = 1;
    lay.s.forEach((q, j) => {
      const t = w * q.len / a, C = Math.cos(t), N = Math.sin(t), Z = 1 / q.A;
      [P, R] = [P * C + Z * R * N, R * C - P / Z * N];
      if (lay.leg && lay.leg.joint === j) {
        const d = w * lay.leg.len / a, cd = Math.cos(d); [P, R] = [P * cd, R * cd - P * lay.leg.A * Math.sin(d)];
      }
    });
    return R;
  }
  function pipeModes(lay, a, fmax) {
    const longest = lay.s.reduce((t, q) => t + q.len, 0) + (lay.leg ? lay.leg.len : 0), df = a / longest / 400, out = [];
    let f0 = df / 10, y0 = endFlow(lay, a, f0);
    for (let f = f0 + df; f < fmax || !out.length; f += df) {
      const y = endFlow(lay, a, f);
      if (y0 * y < 0) { let lo = f - df, hi = f; for (let i = 0; i < 50; i++) { const m = (lo + hi) / 2; (endFlow(lay, a, m) * y0 > 0) ? lo = m : hi = m; } out.push((lo + hi) / 2); }
      y0 = y; if (f > 1e6) break;
    }
    return out;
  }
  function check(c) {
    const v = valve(c), lay = layout(c), modes = pipeModes(lay, c.a, 1.8 * v.flim), f1 = modes[0];
    return { ...v, lay, modes, f1, Leq: c.a / (4 * f1), ratio: v.flim / f1, total: c.sections.reduce((t, q) => t + q.len, 0) };
  }
  /* Method of characteristics with the square-root valve law, seat and lift stop.
     kick = disc movement at the start, fraction of full lift. Returns lift and saved pressure profiles. */
  function simulate(c, kick, T, reaches, frames) {
    const v = valve(c), lay = layout(c), tot = lay.s.reduce((t, q) => t + q.len, 0) + (lay.leg ? lay.leg.len : 0);
    const dt = tot / c.a / reaches, nt = Math.round(T / dt), M = lay.s.length;
    const n = lay.s.map(q => Math.max(1, Math.round(q.len / c.a / dt))), Z = lay.s.map(q => RHO * c.a / q.A), off = [0];
    n.forEach((q, j) => off.push(off[j] + q + 1));
    const nn = off[M], nd = lay.leg ? Math.max(1, Math.round(lay.leg.len / c.a / dt)) : 0, Zd = lay.leg ? RHO * c.a / lay.leg.A : 1, J = lay.leg ? lay.leg.joint : -1;
    const Qbar = v.Q, pb = v.pbar, cq = CD * Math.PI * SEAT * Math.sqrt(2 / RHO);
    let P = new Float64Array(nn).fill(pb), Q = new Float64Array(nn).fill(Qbar), P2 = new Float64Array(nn), Q2 = new Float64Array(nn);
    let p = new Float64Array(nd + 1).fill(pb), q = new Float64Array(nd + 1), p2 = new Float64Array(nd + 1), q2 = new Float64Array(nd + 1);
    let x = Math.min(XMAX, c.lift + kick * XMAX), u = 0, hits = 0, firstHit = -1;
    const every = Math.max(1, Math.floor(nt / frames)), F = Math.floor(nt / every), lift = new Float32Array(F), prof = new Float32Array(F * nn), legp = new Float32Array(F * (nd + 1)), hitAt = [];
    let fr = 0;
    for (let i = 0; i < nt; i++) {
      if (i % every === 0 && fr < F) { lift[fr] = x; prof.set(P, fr * nn); if (nd) legp.set(p, fr * (nd + 1)); fr++; }
      for (let j = 0; j < M; j++) {
        const z = Z[j], h = 0.5 * z, y = 0.5 / z;
        for (let e = off[j] + 1, b = off[j + 1] - 1; e < b; e++) {
          P2[e] = 0.5 * (P[e - 1] + P[e + 1]) + h * (Q[e - 1] - Q[e + 1]); Q2[e] = 0.5 * (Q[e - 1] + Q[e + 1]) + y * (P[e - 1] - P[e + 1]);
        }
      }
      for (let e = 1; e < nd; e++) { p2[e] = 0.5 * (p[e - 1] + p[e + 1]) + 0.5 * Zd * (q[e - 1] - q[e + 1]); q2[e] = 0.5 * (q[e - 1] + q[e + 1]) + (p[e - 1] - p[e + 1]) / (2 * Zd); }
      P2[0] = pb; Q2[0] = (pb - P[1]) / Z[0] + Q[1];
      for (let j = 0; j < M - 1; j++) {
        const b = off[j + 1] - 1, d = b + 1, Cp = P[b - 1] + Z[j] * Q[b - 1], Cm = P[d + 1] - Z[j + 1] * Q[d + 1];
        let nu = Cp / Z[j] + Cm / Z[j + 1], de = 1 / Z[j] + 1 / Z[j + 1], Cd = 0;
        if (J === j) { Cd = p[1] - Zd * q[1]; nu += Cd / Zd; de += 1 / Zd; }
        const pj = nu / de; P2[b] = P2[d] = pj; Q2[b] = (Cp - pj) / Z[j]; Q2[d] = (pj - Cm) / Z[j + 1];
        if (J === j) { p2[0] = pj; q2[0] = (pj - Cd) / Zd; }
      }
      if (nd) { p2[nd] = p[nd - 1] + Zd * q[nd - 1]; q2[nd] = 0; }
      const e = nn - 1, z = Z[M - 1], Cp = P[e - 1] + z * Q[e - 1], A = z * cq * x;
      if (Cp <= 0) { P2[e] = Cp; Q2[e] = 0; } else { const s = (-A + Math.sqrt(A * A + 4 * Cp)) / 2; P2[e] = s * s; Q2[e] = cq * x * s; }
      let t = P; P = P2; P2 = t; t = Q; Q = Q2; Q2 = t; t = p; p = p2; p2 = t; t = q; q = q2; q2 = t;
      const acc = (AS * P[e] - c.k * (x + v.xp)) / c.m;
      if (x <= 0 && acc <= 0 && u <= 0) { x = 0; u = 0; }
      else { u += dt * acc; x += dt * u; if (x < 0) { x = 0; u = -REST * u; hits++; hitAt.push(i * dt); } if (x > XMAX) { x = XMAX; u = -REST * u; } }
    }
    let lo = 1, hi = 0; for (let i = Math.floor(0.9 * F); i < F; i++) { lo = Math.min(lo, lift[i]); hi = Math.max(hi, lift[i]); }
    return { lift, prof, legp, frames: F, dt: every * dt, nn, nd, off, n, pbar: pb, endAmp: (hi - lo) / 2 / XMAX, hits, hitAt };
  }
  const api = { SEAT, CD, XMAX, AS, BORE, area, valve, layout, pipeModes, check, simulate };
  if (typeof module !== 'undefined') module.exports = api; else root.Inlet = api;
})(this);
