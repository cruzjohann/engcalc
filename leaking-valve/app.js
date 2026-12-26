/* Leaking valve demo: draws the run computed in model.js.  Johann Cruz. */
(function () {
  'use strict';
  const M = window.LeakingValve, $ = id => document.getElementById(id), NS = 'http://www.w3.org/2000/svg';
  const H0 = M.PIPE.H0, BAR = M.rho * M.g / 1e5, TEND = 540, KICK = 0.06, TOP = 2.5, RAMP = 10;
  const C = { ink: '#1b3149', text: '#2f445a', mute: '#54687c', line: '#bccbd8', gas: '#3b6ea5', water: '#8fb4d8', seal: '#d8a63c', alarm: '#b83427', steel: '#8b9aa8', field: '#f6f9fc' };
  // Bersimis No. 2, valve body pressure: [cycle, swing as +/- % of static], read from the recording by Abbott et al. (1963)
  // printed in Chaudhry, Applied Hydraulic Transients, 3rd ed., p. 249. Reading error about 1.5% of static.
  const REC = [[0,6.0],[5,7.5],[10,10.6],[15,11.3],[20,12.9],[25,16.0],[30,17.5],[35,19.8],[40,21.3],[45,22.9],[50,24.4],[55,26.0],[60,27.5],[65,27.5],[70,29.0],[75,30.6],[80,30.6],[85,30.6],[90,32.1],[95,32.1]];
  const CASES = { example: { gap: 0.40, leak: 0.006, rec: false }, bersimis: { gap: 0.36, leak: 0.009, rec: true } };   // example: the line of the paper and the video
  const S = { gap: 0.40, leak: 0.006, rec: false, friction: true, fix: 'none', byp: 0.003, vol: 0.1, thr: 100, tFix: 0, speed: 4, t: 90, playing: true };

  // ---------- helpers ----------
  function el(p, tag, a, txt) { const e = document.createElementNS(NS, tag); set(e, a); if (txt != null) e.textContent = txt; if (p) p.appendChild(e); return e; }
  function set(e, a) { for (const k in a) e.setAttribute(k, a[k]); return e; }
  function txt(p, x, y, s, a) { return el(p, 'text', Object.assign({ x, y, 'font-size': 13.5, fill: C.text }, a), s); }
  const clamp = (x, a, b) => Math.max(a, Math.min(b, x)), mmss = t => Math.floor(t / 60) + ':' + String(Math.floor(t % 60)).padStart(2, '0');
  const mix = (a, b, u) => 'rgb(' + a.map((x, i) => Math.round(x + (b[i] - x) * u)).join(',') + ')';
  // colour of the water: blue below static pressure, pale at static, red above
  function pc(r) { const lo = [46, 107, 176], mid = [205, 221, 234], hi = [190, 58, 44]; return r < 1 ? mix(lo, mid, clamp(r, 0, 1)) : mix(mid, hi, clamp(r - 1, 0, 1)); }
  const smooth = pts => pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join('');

  // ---------- run ----------
  let R = null;
  function compute() {
    const l = new M.Line({ gap: S.gap, leak: S.leak, friction: S.friction, kick: KICK }), nx = l.N + 1, n = Math.round(TEND / l.dt) + 1;
    const r = { dt: l.dt, nx, n, H: new Float32Array(n * nx), Q: new Float32Array(n * nx), mx: new Float32Array(n * nx), mn: new Float32Array(n * nx),
      ql: new Float32Array(n), qb: new Float32Array(n), vl: new Float32Array(n), vb: new Float32Array(n), Vg: new Float32Array(n), stop: null, t15: null, line: l };
    const kFix = S.fix === 'none' ? Infinity : Math.round(S.tFix / l.dt);
    let k = 0;
    for (; k < n; k++) {
      if (k) {
        if (k > kFix) { if (S.fix === 'bypass') l.set({ bypass: S.byp * Math.min(1, (l.t - S.tFix) / RAMP) }); else if (!(l.accV > 0)) l.set({ accV: S.vol, accR: S.thr }); }
        l.step();
      }
      const o = k * nx, hv = l.H[nx - 1];
      for (let i = 0; i < nx; i++) { const h = l.H[i]; r.H[o + i] = h; r.Q[o + i] = l.Q[i]; r.mx[o + i] = k ? Math.max(r.mx[o - nx + i], h) : h; r.mn[o + i] = k ? Math.min(r.mn[o - nx + i], h) : h; }
      r.ql[k] = l.leakFlow(hv); r.qb[k] = l.bypassFlow(hv); r.Vg[k] = l.V;
      r.vl[k] = k ? r.vl[k - 1] + r.ql[k] * l.dt : 0; r.vb[k] = k ? r.vb[k - 1] + r.qb[k] * l.dt : 0;
      if (r.t15 == null && hv >= 1.5 * H0) r.t15 = k * l.dt;
      if (hv > TOP * H0) { r.stop = 'high'; break; } if (hv < -M.Hatm) { r.stop = 'low'; break; }
    }
    r.last = Math.min(k, n - 1); r.end = r.last * l.dt; R = r;
    S.t = Math.min(S.t, r.end);
  }
  const at = (a, f) => { const i = Math.min(Math.floor(f), R.last), j = Math.min(i + 1, R.last), u = f - i; return a[i] + (a[j] - a[i]) * u; };
  const node = (a, f, i) => { const k = Math.min(Math.floor(f), R.last), j = Math.min(k + 1, R.last), u = f - k; return a[k * R.nx + i] + (a[j * R.nx + i] - a[k * R.nx + i]) * u; };
  function range(t0, t1) { const v = R.nx - 1; let a = -1e9, b = 1e9; for (let k = Math.max(0, Math.round(t0 / R.dt)); k <= Math.min(R.last, Math.round(t1 / R.dt)); k++) { const h = R.H[k * R.nx + v]; if (h > a) a = h; if (h < b) b = h; } return { hi: a, lo: b, amp: (a - b) / 2 / H0 }; }
  // numbers for the equation cards
  function theory() {
    const l = R.line, m = S.gap, Q0 = S.leak, ab = S.fix === 'bypass' ? S.byp : 0, s = Q0 / H0 * (0.5 - m / (1 - m)) + ab / (2 * H0), x = -s * l.Z;
    const lead = l.a / (2 * l.L) * Math.log((1 + x) / (1 - x)), wall = S.friction ? lead - l.mode(s, Q0 + ab).growth : 0, b = 1 / m - 1;
    return { m, Hc: l.Hc, s, lead, wall, grow: lead - wall, peak: m <= 1 / 3 ? 1 : 1 + Math.sqrt(Math.max(0, b * (2 - b))), need: Q0 * (3 * m - 1) / (1 - m) };
  }
  window.__lv = { S, REC, get R() { return R; }, theory, range, set: (p) => { Object.assign(S, p); rebuild(); }, draw: () => frame() };

  // ---------- scene: tank, pipe, valve ----------
  const G = {};
  function buildScene() {
    const svg = $('scene'), W = svg.clientWidth, Ht = svg.clientHeight; svg.textContent = ''; set(svg, { viewBox: `0 0 ${W} ${Ht}` });
    const small = W < 620, y0 = small ? 224 : 226, sc = small ? 1.36 : 1.52, th = 36, xt = small ? 14 : 26, tw = small ? 58 : 96, xa = xt + tw, xv = W - (small ? 74 : 122), xe = xv + (small ? 46 : 76), yc = y0 + th / 2, xb = xv - 40;
    Object.assign(G, { W, Ht, y0, sc, th, xa, xb, xv, xe, yc, small, Y: h => y0 - h * sc });
    const d = el(svg, 'defs'); const lg = el(d, 'linearGradient', { id: 'gp', x1: 0, x2: 1, y1: 0, y2: 0 }); G.stops = []; for (let i = 0; i <= 20; i++) G.stops.push(el(lg, 'stop', { offset: i / 20 }));
    const sh = el(d, 'linearGradient', { id: 'gs', x1: 0, x2: 0, y1: 0, y2: 1 }); [[0, '#fff', .05], [.22, '#fff', .55], [.5, '#fff', 0], [1, '#0d2136', .32]].forEach(s => el(sh, 'stop', { offset: s[0], 'stop-color': s[1], 'stop-opacity': s[2] }));
    const st = el(d, 'linearGradient', { id: 'gm', x1: 0, x2: 0, y1: 0, y2: 1 }); [[0, '#6f8091'], [.28, '#b9c5cf'], [1, '#4d5f70']].forEach(s => el(st, 'stop', { offset: s[0], 'stop-color': s[1] }));
    // grid of pressure levels
    const gr = el(svg, 'g'); [1, 2].forEach(k => el(gr, 'line', { x1: xa, x2: xb, y1: G.Y(H0 * k), y2: G.Y(H0 * k), stroke: C.line, 'stroke-width': 1 }));
    txt(gr, xa + 10, G.Y(H0 * 2) - 6, '2 × static', { fill: C.mute });
    // tank
    const ys = G.Y(H0), tk = el(svg, 'g');
    el(tk, 'rect', { x: xt, y: ys - 30, width: tw, height: y0 + th + 8 - ys + 30, fill: '#e3ebf2' });
    el(tk, 'rect', { x: xt, y: ys, width: tw, height: y0 + th + 8 - ys, fill: C.water }); el(tk, 'rect', { x: xt, y: ys, width: tw, height: y0 + th + 8 - ys, fill: 'url(#gs)', opacity: .35 });
    el(tk, 'path', { d: `M${xt} ${ys - 34}V${y0 + th + 8}H${xa}M${xa} ${ys - 34}V${y0}`, fill: 'none', stroke: C.ink, 'stroke-width': 4, 'stroke-linejoin': 'round' });
    el(tk, 'line', { x1: xt + 2, x2: xa - 2, y1: ys, y2: ys, stroke: C.gas, 'stroke-width': 2.5 });
    el(tk, 'path', { d: `M${xt + tw / 2 - 7} ${ys - 12}h14l-7 10z`, fill: C.gas });
    txt(tk, xt + tw / 2, ys + 26, 'Tank', { 'text-anchor': 'middle', 'font-weight': 600, fill: C.ink }); if (!small) txt(tk, xt + tw / 2, ys + 44, 'level constant', { 'text-anchor': 'middle', 'font-size': 12.5, fill: C.ink });
    // envelope, static line and pressure line
    G.env = el(svg, 'path', { fill: C.gas, opacity: .13 }); G.up = el(svg, 'path', { fill: C.alarm, opacity: .3 }); G.dn = el(svg, 'path', { fill: C.gas, opacity: .34 });
    el(svg, 'line', { x1: xa, x2: xb + 8, y1: ys, y2: ys, stroke: C.ink, 'stroke-width': 1.5, 'stroke-dasharray': '6 5' });
    txt(svg, xa + 10, ys + 17, 'static pressure', { fill: C.ink, class: 'halo' });
    // colour key
    { const kx = small ? 14 : 26, ky = 18; txt(svg, kx, ky + 5, 'Pressure:  low'); const x = kx + 98; const kg = el(d, 'linearGradient', { id: 'gk' }); for (let i = 0; i <= 8; i++) el(kg, 'stop', { offset: i / 8, 'stop-color': pc(i / 4) }); el(svg, 'rect', { x, y: ky - 7, width: 108, height: 14, rx: 3, fill: 'url(#gk)', stroke: C.ink, 'stroke-width': 1 }); txt(svg, x + 54, ky + 23, 'static', { 'text-anchor': 'middle', 'font-size': 12.5 }); el(svg, 'line', { x1: x + 54, x2: x + 54, y1: ky + 7, y2: ky + 12, stroke: C.ink }); txt(svg, x + 116, ky + 5, 'high'); }
    G.hl = el(svg, 'path', { fill: 'none', stroke: C.ink, 'stroke-width': 3, 'stroke-linejoin': 'round' });
    // accumulator and bypass (drawn behind the pipe)
    G.acc = el(svg, 'g'); G.byp = el(svg, 'g'); const pipeLine = (g, p, w) => { el(g, 'path', { d: p, fill: 'none', stroke: C.ink, 'stroke-width': w + 5, 'stroke-linejoin': 'round' }); return el(g, 'path', { d: p, fill: 'none', stroke: C.water, 'stroke-width': w, 'stroke-linejoin': 'round' }); };
    { const xT = xv - (small ? 118 : 166), xs = xT - (small ? 62 : 84), yb = Ht - 24, vt = y0 + th + 22, vb = yb - 22; Object.assign(G, { xs, vt, vb });
      pipeLine(G.acc, `M${xT} ${y0 + th - 4}V${yb}H${xs}V${vb - 4}`, 7);
      el(G.acc, 'rect', { x: xs - 27, y: vt, width: 54, height: vb - vt, rx: 24, fill: '#fff' }); const cp = el(d, 'clipPath', { id: 'cv' }); el(cp, 'rect', { x: xs - 27, y: vt, width: 54, height: vb - vt, rx: 24 });
      el(G.acc, 'rect', { x: xs - 27, y: vt, width: 54, height: vb - vt, fill: '#f1dfb3', 'clip-path': 'url(#cv)' }); G.aw = el(G.acc, 'rect', { x: xs - 27, width: 54, fill: C.water, 'clip-path': 'url(#cv)' });
      el(G.acc, 'rect', { x: xs - 27, y: vt, width: 54, height: vb - vt, rx: 24, fill: 'none', stroke: C.ink, 'stroke-width': 3 });
      txt(G.acc, xs, vt + 24, 'gas', { 'text-anchor': 'middle', fill: C.ink }); G.thr = el(G.acc, 'g'); const xm = (xT + xs) / 2 + 2; el(G.thr, 'path', { d: `M${xm} ${yb - 12}v8M${xm} ${yb + 4}v8`, stroke: C.alarm, 'stroke-width': 4 }); txt(G.thr, xm, yb - 17, 'throttle', { 'text-anchor': 'middle', 'font-size': 12.5 }); }
    { const xl = xv - 37, xr = xv + 37, yb = Ht - 52; G.bw = pipeLine(G.byp, `M${xl} ${y0 + th - 4}V${yb}H${xr}V${y0 + th - 4}`, 8);
      el(G.byp, 'path', { d: `M${xv - 15} ${yb - 10}L${xv + 15} ${yb + 10}V${yb - 10}L${xv - 15} ${yb + 10}Z`, fill: C.field, stroke: C.ink, 'stroke-width': 2.5, 'stroke-linejoin': 'round' }); el(G.byp, 'path', { d: `M${xv} ${yb}V${yb - 17}M${xv - 9} ${yb - 17}h18`, stroke: C.ink, 'stroke-width': 2.5 });
      txt(G.byp, xv, yb + 28, 'bypass open', { 'text-anchor': 'middle' }); }
    // water leaving the pipe end, then the pipe itself
    G.jet = el(svg, 'path', { fill: 'none', stroke: C.water, 'stroke-linecap': 'round' }); G.drops = []; for (let i = 0; i < 16; i++) G.drops.push(el(svg, 'circle', { fill: C.gas }));
    el(svg, 'path', { d: `M${xe - 4} ${Ht - 14}H${W}`, stroke: C.ink, 'stroke-width': 3 }); G.pud = el(svg, 'ellipse', { cx: (xe + W) / 2 + 8, cy: Ht - 17, ry: 4, fill: C.water });
    const p = el(svg, 'g'); el(p, 'rect', { x: xa - 3, y: y0, width: xb - xa + 8, height: th, fill: 'url(#gp)' }); el(p, 'rect', { x: xa - 3, y: y0, width: xb - xa + 8, height: th, fill: 'url(#gs)' });
    [y0, y0 + th].forEach(y => el(p, 'line', { x1: xa - 2, x2: xb + 6, y1: y, y2: y, stroke: C.ink, 'stroke-width': 4 }));
    G.arr = []; const na = Math.max(4, Math.floor((xb - xa) / 74)); for (let i = 0; i < na; i++) G.arr.push({ f: (i + .5) / na, e: el(p, 'path', { fill: 'none', stroke: C.ink, 'stroke-width': 2.4, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }) });
    // outlet stub
    el(p, 'rect', { x: xv + 34, y: y0, width: xe - xv - 34, height: th, fill: '#e3ebf2' }); G.film = el(p, 'rect', { x: xv + 28, width: xe - xv - 28, fill: C.water }); [y0, y0 + th].forEach(y => el(p, 'line', { x1: xv + 34, x2: xe, y1: y, y2: y, stroke: C.ink, 'stroke-width': 4 }));
    // ball valve, closed, cut open
    const v = el(svg, 'g'); el(v, 'path', { d: `M${xv - 6} ${y0 - 14}v-30h12v30z`, fill: 'url(#gm)', stroke: C.ink, 'stroke-width': 2 }); el(v, 'rect', { x: xv - 8, y: y0 - 52, width: 16, height: 9, rx: 2, fill: C.ink }); el(v, 'circle', { cx: xv, cy: y0 - 47.5, r: 11, fill: C.ink }); txt(v, xv, y0 - 66, 'closed', { 'text-anchor': 'middle', 'font-weight': 600, fill: C.ink });
    [-1, 1].forEach(s => { el(v, 'rect', { x: xv + s * 40 - 5, y: y0 - 13, width: 10, height: th + 26, rx: 2, fill: 'url(#gm)', stroke: C.ink, 'stroke-width': 2 }); });
    el(v, 'path', { d: `M${xv - 35} ${y0 - 6}Q${xv - 28} ${y0 - 16} ${xv - 16} ${y0 - 16}H${xv + 16}Q${xv + 28} ${y0 - 16} ${xv + 35} ${y0 - 6}V${y0 + th + 6}Q${xv + 28} ${y0 + th + 16} ${xv + 16} ${y0 + th + 16}H${xv - 16}Q${xv - 28} ${y0 + th + 16} ${xv - 35} ${y0 + th + 6}Z`, fill: 'url(#gm)', stroke: C.ink, 'stroke-width': 2.5 });
    G.vw = el(v, 'rect', { x: xv - 35, y: y0 + 1, width: 16, height: th - 2 }); el(v, 'rect', { x: xv + 19, y: y0 + 1, width: 16, height: th - 2, fill: '#e3ebf2' });
    el(v, 'circle', { cx: xv, cy: yc, r: 27, fill: '#2b4560', stroke: C.ink, 'stroke-width': 2.5 }); el(v, 'rect', { x: xv - 10, y: yc - 24.5, width: 20, height: 49, rx: 3, fill: '#5f7890' }); el(v, 'path', { d: `M${xv - 21} ${yc - 11}A24 24 0 0 1 ${xv - 11} ${yc - 21}`, fill: 'none', stroke: '#fff', 'stroke-opacity': .5, 'stroke-width': 3, 'stroke-linecap': 'round' });
    [[-1, 1], [-1, -1], [1, 1], [1, -1]].forEach(s => el(v, 'rect', { x: xv + s[0] * 25 - 4, y: yc + s[1] * 18 - 4, width: 8, height: 8, rx: 1.5, fill: C.seal, stroke: C.ink, 'stroke-width': 1.3 }));
    // gauge
    const gx = xv - (small ? 68 : 92), gy = Ht - 62, gr2 = 40; Object.assign(G, { gx, gy, gr: gr2 }); const g = el(svg, 'g'); el(g, 'path', { d: `M${xv - 50} ${y0 + th + 2}v14H${gx}V${gy - gr2}`, fill: 'none', stroke: C.ink, 'stroke-width': 4, 'stroke-linejoin': 'round' });
    el(g, 'circle', { cx: gx, cy: gy, r: gr2 + 3, fill: C.ink }); el(g, 'circle', { cx: gx, cy: gy, r: gr2 - 1, fill: '#fff' });
    G.ang = b => (-225 + 270 * clamp(b, 0, 14) / 14) * Math.PI / 180; for (let b = 0; b <= 14; b++) { const a = G.ang(b), r1 = gr2 - 4, r2 = b % 2 ? gr2 - 8 : gr2 - 11; el(g, 'line', { x1: gx + r1 * Math.cos(a), y1: gy + r1 * Math.sin(a), x2: gx + r2 * Math.cos(a), y2: gy + r2 * Math.sin(a), stroke: C.ink, 'stroke-width': b % 2 ? 1 : 2 }); if (b % 4 === 0) txt(g, gx + (gr2 - 18) * Math.cos(a), gy + (gr2 - 18) * Math.sin(a) + 4, b, { 'text-anchor': 'middle', 'font-size': 11, fill: C.ink }); }
    txt(g, gx, gy + 27, 'bar', { 'text-anchor': 'middle', 'font-size': 11.5 }); G.tell = el(g, 'line', { stroke: C.alarm, 'stroke-width': 2, 'stroke-linecap': 'round' }); G.nd = el(g, 'line', { stroke: C.ink, 'stroke-width': 3, 'stroke-linecap': 'round' }); el(g, 'circle', { cx: gx, cy: gy, r: 4.5, fill: C.ink });
    // marker of the highest pressure so far
    G.hi = el(svg, 'g'); G.hil = el(G.hi, 'line', { x1: xb - (small ? 60 : 96), x2: xb + 4, stroke: C.alarm, 'stroke-width': 2 }); G.hit = txt(G.hi, xb - 2, 0, '', { 'text-anchor': 'end', fill: C.alarm, 'font-weight': 600, 'font-size': 14 });
  }
  function drawScene(f) {
    const { xa, xb, Y } = G, nx = R.nx, X = i => xa + (xb + 4 - xa) * i / (nx - 1), h = [], q = [];
    for (let i = 0; i < nx; i++) { h.push(node(R.H, f, i)); q.push(node(R.Q, f, i)); }
    G.stops.forEach((s, i) => s.setAttribute('stop-color', pc(h[i] / H0))); G.vw.setAttribute('fill', pc(h[nx - 1] / H0));
    const line = h.map((v, i) => [X(i), Y(v)]), ys = Y(H0), base = `L${X(nx - 1)} ${ys}L${X(0)} ${ys}Z`;
    G.hl.setAttribute('d', smooth(line)); G.up.setAttribute('d', smooth(h.map((v, i) => [X(i), Y(Math.max(v, H0))])) + base); G.dn.setAttribute('d', smooth(h.map((v, i) => [X(i), Y(Math.min(v, H0))])) + base);
    const mx = [], mn = []; for (let i = 0; i < nx; i++) { mx.push([X(i), Y(node(R.mx, f, i))]); mn.unshift([X(i), 0]); } for (let i = 0; i < nx; i++) mn[nx - 1 - i][1] = Math.min(G.y0, Y(node(R.mn, f, i))); G.env.setAttribute('d', smooth(mx) + smooth(mn).replace('M', 'L') + 'Z');
    G.arr.forEach(a => { const x = xa + (xb - xa) * a.f, i = a.f * (nx - 1), k = Math.floor(i), v = q[k] + (q[k + 1] - q[k]) * (i - k), L = clamp(v * 900, -27, 27), y = G.yc; if (Math.abs(L) < 1.5) return a.e.setAttribute('d', `M${x} ${y}h.1`); const s = Math.sign(L), t = Math.min(6, Math.abs(L) * .6); a.e.setAttribute('d', `M${(x - L / 2).toFixed(1)} ${y}h${L.toFixed(1)}m${(-s * t).toFixed(1)} ${-t.toFixed(1)}l${(s * t).toFixed(1)} ${t.toFixed(1)}l${(-s * t).toFixed(1)} ${t.toFixed(1)}`); });
    // water at the open end
    const qo = at(R.ql, f) + at(R.qb, f), vol = at(R.vl, f) + at(R.vb, f), yb = G.y0 + G.th, w = 2.2 * Math.sqrt(qo * 1000), fall = G.Ht - 18 - yb, dx = G.small ? 14 : 24;
    set(G.film, { y: yb - 2 - w, height: Math.max(0, w) }); set(G.jet, { d: `M${G.xe - 2} ${yb - 2 - w / 2}q${dx * .8} 2 ${dx} ${fall}`, 'stroke-width': w.toFixed(1) }); set(G.pud, { rx: 8 + 1.3 * w });
    G.drops.forEach((c, i) => { let p = (i / 16 + vol / 0.016) % 1; const e = p * p, sd = ((i * 37) % 11 - 5) / 5; set(c, { cx: (G.xe + dx * (1 - (1 - p) * (1 - p)) + sd * w * .5 * p).toFixed(1), cy: (yb - 2 - w / 2 + fall * e).toFixed(1), r: qo > 1e-5 ? (0.7 + w * .13).toFixed(1) : 0 }); });
    // fixes
    const t = f * R.dt, on = S.fix !== 'none' && t >= S.tFix; G.acc.style.opacity = S.fix === 'acc' ? (on ? 1 : .35) : 0; G.byp.style.opacity = S.fix === 'bypass' ? (on ? 1 : .35) : 0; G.thr.style.display = S.thr > 0 ? '' : 'none';
    if (S.fix === 'acc') { const V = on ? at(R.Vg, f) || S.vol : S.vol, H = G.vb - G.vt, share = clamp(.55 * V / S.vol, .06, .96); set(G.aw, { y: G.vt + H * share, height: H * (1 - share) }); }
    // gauge
    const b = h[nx - 1] * BAR, bm = node(R.mx, f, nx - 1) * BAR, A = G.ang(b), B = G.ang(bm); set(G.nd, { x1: G.gx - 9 * Math.cos(A), y1: G.gy - 9 * Math.sin(A), x2: G.gx + 27 * Math.cos(A), y2: G.gy + 27 * Math.sin(A) }); set(G.tell, { x1: G.gx, y1: G.gy, x2: G.gx + 30 * Math.cos(B), y2: G.gy + 30 * Math.sin(B) });
    const top = node(R.mx, f, nx - 1); G.hi.style.display = top > 1.06 * H0 ? '' : 'none'; set(G.hil, { y1: Y(top), y2: Y(top) }); G.hit.setAttribute('y', Y(top) - 7); G.hit.textContent = (G.small ? '' : 'highest ') + (top / H0).toFixed(2) + ' ×';
    return { h: h[nx - 1], top };
  }

  // ---------- close-up of the seal ----------
  const K = {};
  function buildSeal() {
    const svg = $('seal'), W = svg.clientWidth, Ht = svg.clientHeight; svg.textContent = ''; set(svg, { viewBox: `0 0 ${W} ${Ht}` });
    const cx = W / 2, yb = 292, gm = 58, rw = 92, rh = 74, yBody = yb - gm - 16, yTop = 62; Object.assign(K, { W, Ht, cx, yb, gm, rw, rh, yBody, yTop });
    const d = el(svg, 'defs'), p = el(d, 'pattern', { id: 'ht', width: 8, height: 8, patternUnits: 'userSpaceOnUse', patternTransform: 'rotate(45)' }); el(p, 'rect', { width: 8, height: 8, fill: '#b7c4cf' }); el(p, 'line', { x1: 0, x2: 0, y1: 0, y2: 8, stroke: '#93a4b3', 'stroke-width': 2 });
    const bg = el(d, 'radialGradient', { id: 'gb', cx: .5, cy: .1, r: .9 }); [[0, '#5d7a96'], [.35, '#34506c'], [1, '#1b3149']].forEach(s => el(bg, 'stop', { offset: s[0], 'stop-color': s[1] }));
    const cp = el(d, 'clipPath', { id: 'ch' }); el(cp, 'rect', { x: 0, y: 40, width: W, height: Ht - 40 });
    txt(svg, 16, 27, 'Inside the valve: the seal ring', { 'font-weight': 600, fill: C.ink, 'font-size': 15 });
    const g = el(svg, 'g', { 'clip-path': 'url(#ch)' }); K.r = 330; const yc = yb + K.r; K.ball = x => yc - Math.sqrt(K.r * K.r - (x - cx) * (x - cx));
    el(g, 'rect', { x: 0, y: yBody, width: W, height: Ht, fill: '#e3ebf2' }); K.left = el(g, 'rect', { x: 0, y: yBody, width: cx - rw / 2 + 2, height: 200 });
    K.jet = el(g, 'path', { fill: C.water }); K.st = []; for (let i = 0; i < 14; i++) K.st.push(el(g, 'path', { stroke: C.gas, 'stroke-width': 2, 'stroke-linecap': 'round', fill: 'none' }));
    el(g, 'circle', { cx, cy: yc, r: K.r, fill: 'url(#gb)', stroke: C.ink, 'stroke-width': 3 }); txt(g, cx, Ht - 36, 'ball, closed', { 'text-anchor': 'middle', fill: '#fff', 'font-weight': 600 }); txt(g, cx, Ht - 16, 'gap enlarged', { 'text-anchor': 'middle', fill: '#c9d6e2', 'font-size': 12.5 });
    // body with groove and pressure port
    const xl = cx - rw / 2, xr = cx + rw / 2; K.cav = el(g, 'rect', { x: xl, y: yTop, width: rw, height: yBody - yTop }); K.port = el(g, 'path', { d: `M20 ${yBody + 2}V${yTop + 13}H${xl + 2}`, fill: 'none', 'stroke-width': 13 });
    el(g, 'path', { d: `M0 40H${W}V${yBody}H${xr}V${yTop}H${xl}V${yTop + 5}H12V${yBody}H0Z`, fill: 'url(#ht)', stroke: C.ink, 'stroke-width': 2.5 }); el(g, 'path', { d: `M28 ${yBody}V${yTop + 21}H${xl}V${yBody}Z`, fill: 'url(#ht)', stroke: C.ink, 'stroke-width': 2.5 });
    txt(g, (xr + W) / 2, yTop + 50, 'valve', { 'text-anchor': 'middle', fill: C.ink }); txt(g, (xr + W) / 2, yTop + 67, 'body', { 'text-anchor': 'middle', fill: C.ink });
    el(g, 'rect', { x: xl + 3, y: yb - gm - rh, width: rw - 6, height: rh, fill: 'none', stroke: C.ink, 'stroke-width': 1.5, 'stroke-dasharray': '4 4', opacity: .65 });
    K.ring = el(g, 'g'); el(K.ring, 'path', { d: `M${xl + 3} ${-rh}h${rw - 6}v${rh - 12}l-10 12h${-(rw - 26)}l-10 -12z`, fill: C.seal, stroke: C.ink, 'stroke-width': 2.5, 'stroke-linejoin': 'round' }); el(K.ring, 'rect', { x: xl + 8, y: -rh + 5, width: 7, height: rh - 20, fill: '#fff', opacity: .4 }); txt(K.ring, cx, -rh / 2 + 5, 'seal ring', { 'text-anchor': 'middle', 'font-weight': 600, fill: C.ink });
    K.push = [-27, 0, 27].map(dx => ({ dx, e: el(g, 'path', { fill: 'none', stroke: C.ink, 'stroke-width': 3, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }) }));
    K.dim = el(g, 'path', { fill: 'none', stroke: C.alarm, 'stroke-width': 2 });
    K.gt = txt(svg, W - 12, yb - gm - 24 + 60, '', { 'text-anchor': 'end', 'font-weight': 600, fill: C.ink, 'font-size': 14 }); K.lt = txt(svg, W - 12, 0, '', { 'text-anchor': 'end', fill: C.ink, 'font-size': 14 }); K.pt = txt(svg, 36, 0, '', { fill: C.ink, 'font-weight': 600, 'font-size': 14 }); 
  }
  function drawSeal(f, h) {
    const { cx, yb, gm, rw, rh, yBody, yTop, W } = K, open = clamp(1 - h / R.line.Hc, 0, 1), gap = gm * open, col = pc(h / H0), yr = yb - gap, xl = cx - rw / 2, xr = cx + rw / 2;
    K.left.setAttribute('fill', col); K.cav.setAttribute('fill', col); K.port.setAttribute('stroke', col); K.ring.setAttribute('transform', `translate(0 ${yr.toFixed(1)})`);
    const len = clamp(7 + 13 * h / H0, 4, Math.max(4, yr - rh - yTop - 5)); K.push.forEach(a => a.e.setAttribute('d', `M${cx + a.dx} ${(yr - rh - 3 - len).toFixed(1)}v${len.toFixed(1)}m-5 -6l5 6l5 -6`));
    const q = at(R.ql, f) * 1000, w = gap, x1 = W + 6; const b = K.ball; // jet follows the ball
    K.jet.setAttribute('d', w > .3 ? `M${xl} ${b(xl)}V${yr}H${xr}Q${(xr + x1) / 2} ${(b((xr + x1) / 2) - w * .75).toFixed(1)} ${x1} ${(b(x1) - w * .5).toFixed(1)}V${b(x1) + 20}H${xl}Z` : '');
    const ph = at(R.vl, f) / 0.0045; K.st.forEach((s, i) => { const p = (i / 14 + ph) % 1, x = xl - 46 + p * (W - xl + 46), lane = ((i * 5) % 7 + 1) / 8, ht = x < xl ? 40 : w * (x > xr ? .72 : 1), y = b(x) - 3 - lane * Math.max(0, ht - 6); s.setAttribute('d', w > 5 || x < xl ? `M${x.toFixed(1)} ${y.toFixed(1)}l${(5 + q).toFixed(1)} ${((b(x + 5 + q) - b(x))).toFixed(1)}` : ''); s.style.opacity = q < .05 ? 0 : .8; });
    K.dim.setAttribute('d', gap > 7 ? `M${xr - 26} ${yr + 1}V${yb + 2}M${xr - 31} ${yr + 1}h10M${xr - 31} ${yb + 2}h10` : '');
    K.gt.textContent = Math.round(open * 100) + '% open'; set(K.gt, { y: yBody + 17 }); K.lt.textContent = 'leak ' + q.toFixed(1) + ' L/s'; set(K.lt, { y: yBody + 34 });
    K.pt.textContent = (h * BAR).toFixed(1) + ' bar'; set(K.pt, { x: 8, y: yBody + 17, fill: Math.abs(h / H0 - 1) > .62 ? '#fff' : C.ink });
  }

  // ---------- charts ----------
  const P = {}, L = {};
  const TOPY = 30, BOT = 26;
  function buildCharts() {
    const svg = $('trace'), W = svg.clientWidth, Ht = svg.clientHeight; svg.textContent = ''; set(svg, { viewBox: `0 0 ${W} ${Ht}` });
    const x0 = 44, x1 = W - 14, X = t => x0 + (x1 - x0) * t / TEND, Y = r => Ht - BOT - (Ht - BOT - TOPY) * r / TOP; Object.assign(P, { W, Ht, x0, x1, X, Y });
    txt(svg, 14, 19, 'Pressure at the valve, × static', { 'font-weight': 600, fill: C.ink, 'font-size': 14 });
    [0, .5, 1, 1.5, 2, 2.5].forEach(r => { el(svg, 'line', { x1: x0, x2: x1, y1: Y(r), y2: Y(r), stroke: r ? C.line : C.ink, 'stroke-width': 1, opacity: r === .5 || r === 1.5 ? .55 : 1 }); txt(svg, x0 - 8, Y(r) + 4.5, r.toFixed(1), { 'text-anchor': 'end', 'font-size': 12.5, fill: C.mute }); });
    for (let m = 0; m <= 9; m += W < 480 ? 3 : 1) txt(svg, X(m * 60), Ht - 8, m === 9 ? '9 min' : m, { 'text-anchor': m === 9 ? 'end' : 'middle', 'font-size': 12.5, fill: C.mute });
    const col = Math.max(1, Math.floor(R.n / ((x1 - x0) * 3))), v = R.nx - 1; let d = ''; for (let k = 0; k <= R.last; k += col) d += (k ? 'L' : 'M') + X(k * R.dt).toFixed(1) + ' ' + Y(R.H[k * R.nx + v] / H0).toFixed(1);
    el(svg, 'path', { d, fill: 'none', stroke: '#aebfcd', 'stroke-width': 1 });
    const df = el(svg, 'defs'), c = el(df, 'clipPath', { id: 'cp' }); P.clip = el(c, 'rect', { x: x0, y: 0, height: Ht, width: 0 }); el(svg, 'path', { d, fill: 'none', stroke: C.gas, 'stroke-width': 1.5, 'clip-path': 'url(#cp)' });
    const th = theory(), lim = limitLine(); if (lim) { const xe = S.fix === 'none' ? x1 : X(S.tFix); [1 + lim, 1 - lim].forEach(r => el(svg, 'line', { x1: x0, x2: xe, y1: Y(r), y2: Y(r), stroke: C.alarm, 'stroke-width': 1.5, 'stroke-dasharray': '6 5' })); txt(svg, x0 + 8, Y(1 + lim) + 17, (W < 480 ? 'limit ' : 'limit without friction, ') + (1 + lim).toFixed(2) + ' ×', { fill: C.alarm, 'font-size': 13, class: 'halo' }); }
    if (S.fix !== 'none') { const x = X(S.tFix); el(svg, 'line', { x1: x, x2: x, y1: TOPY - 4, y2: Ht - BOT, stroke: C.ink, 'stroke-width': 1.5, 'stroke-dasharray': '3 3' }); const r = x > W * .6; txt(svg, x + (r ? -6 : 6), TOPY + 14, S.fix === 'bypass' ? 'bypass opened' : 'accumulator connected', { 'text-anchor': r ? 'end' : 'start', 'font-size': 13, fill: C.ink, 'font-weight': 600, class: 'halo' }); }
    if (R.stop) { const x = X(R.end), left = x > W * .5; txt(svg, left ? x - 8 : x + 8, Y(2.5) + 34, R.stop === 'high' ? 'passed 2.5 ×, run stopped' : 'below vacuum, run stopped', { fill: C.alarm, 'font-weight': 600, 'font-size': 13, 'text-anchor': left ? 'end' : 'start', class: 'halo' }); }
    if (S.rec) { // measured points, placed by cycle number, until a fix acts
      REC.filter(p => p[0] * R.line.T4 <= (S.fix === 'none' ? TEND : S.tFix)).forEach(p => [1, -1].forEach(k => el(svg, 'circle', { cx: X(p[0] * R.line.T4), cy: Y(1 + k * p[1] / 100), r: 3.6, fill: '#fff', stroke: C.ink, 'stroke-width': 1.8 })));
      const lb = txt(svg, x1, 19, W < 480 ? 'Bersimis' : 'Bersimis No. 2, measured', { 'text-anchor': 'end', 'font-size': 13, fill: C.ink }); el(svg, 'circle', { cx: x1 - lb.getComputedTextLength() - 10, cy: 14.5, r: 3.6, fill: '#fff', stroke: C.ink, 'stroke-width': 1.8 });
    }
    P.cur = el(svg, 'line', { y1: TOPY - 4, y2: Ht - BOT, stroke: C.ink, 'stroke-width': 1.5 }); P.dot = el(svg, 'circle', { r: 5.5, fill: C.alarm, stroke: '#fff', 'stroke-width': 2 });
    buildCurve(Y, lim, th);
  }
  function limitLine() { if (S.fix === 'acc') return 0; const l = R.line, b = l.bypass; l.set({ bypass: 0 }); const a = l.limit(); l.set({ bypass: b }); return a > .02 ? a : 0; }
  function buildCurve(Y, lim) {
    const svg = $('curve'), W = svg.clientWidth, Ht = svg.clientHeight, l = R.line; svg.textContent = ''; set(svg, { viewBox: `0 0 ${W} ${Ht}` });
    const x0 = 16, x1 = W - 52, bp = S.fix === 'bypass' ? S.byp : 0, out = h => l.leakFlow(h) + bp * Math.sqrt(Math.max(h, 0) / H0); let qm = 0; for (let r = 0; r <= TOP; r += .02) qm = Math.max(qm, out(r * H0)); const X = q => x0 + (x1 - x0) * q / (qm * 1.08); Object.assign(L, { X, Y, out, bp });
    txt(svg, 14, 19, bp ? 'Leak + bypass against pressure' : 'Leak against pressure', { 'font-weight': 600, fill: C.ink, 'font-size': 14 });
    [0, 1, 2].forEach(r => { el(svg, 'line', { x1: x0, x2: x1, y1: Y(r), y2: Y(r), stroke: r ? C.line : C.ink }); }); [0, 4, 8, 12].forEach(b => txt(svg, x1 + 6, Y(b / BAR / H0) + 4.5, b === 12 ? '12 bar' : b, { 'font-size': 12.5, fill: C.mute }));
    const path = fn => { const p = []; for (let r = 0; r <= TOP + .001; r += .02) p.push([X(fn(r * H0)), Y(r)]); return smooth(p); };
    if (bp) el(svg, 'path', { d: path(h => l.leakFlow(h)), fill: 'none', stroke: C.steel, 'stroke-width': 1.5, 'stroke-dasharray': '4 4' });
    el(svg, 'path', { d: path(out), fill: 'none', stroke: C.gas, 'stroke-width': 3 });
    // part of the curve where more pressure gives less outflow
    let top = 0, best = 0; for (let r = 0; r <= TOP; r += .01) if (out(r * H0) > best) { best = out(r * H0); top = r; } const p = []; for (let r = top; r <= Math.min(TOP, l.Hc / H0); r += .02) { if (out((r + .02) * H0) > out(r * H0)) break; p.push([X(out(r * H0)), Y(r)]); } if (p.length > 2) el(svg, 'path', { d: smooth(p), fill: 'none', stroke: C.alarm, 'stroke-width': 3 });
    if (lim && !bp) { const a = 1 + lim, b = 1 - lim; el(svg, 'line', { x1: X(out(a * H0)), x2: X(out(b * H0)), y1: Y(a), y2: Y(b), stroke: C.alarm, 'stroke-dasharray': '6 5', 'stroke-width': 1.5 }); [a, b].forEach(r => el(svg, 'circle', { cx: X(out(r * H0)), cy: Y(r), r: 4, fill: C.field, stroke: C.alarm, 'stroke-width': 2 })); }
    txt(svg, x0, Ht - 8, `0 to ${(qm * 1000).toFixed(1)} L/s`, { 'font-size': 12.5, fill: C.mute }); ['Red: more', 'pressure,', 'less flow'].forEach((w, i) => txt(svg, x0, Y(1.52) + i * 16, w, { 'font-size': 13, fill: C.alarm, class: 'halo' }));
    el(svg, 'circle', { cx: X(out(H0)), cy: Y(1), r: 4, fill: C.ink }); L.dot = el(svg, 'circle', { r: 5.5, fill: C.alarm, stroke: '#fff', 'stroke-width': 2 });
  }

  // ---------- per frame ----------
  function verdict(t) {
    if (R.stop && t >= R.end - R.dt) return ['stop', R.stop === 'high' ? 'Pressure passed 2.5 × static' : 'Pressure fell below vacuum', R.stop === 'high' ? 'The run stops here. This setting makes the swing much larger.' : 'The run stops here. The water column would separate.'];
    const w = S.fix === 'acc' && t > S.tFix ? 42 : 3 * R.line.T4, a = range(t - w, t).amp, b = range(t - 2 * w, t - w).amp, on = S.fix !== 'none' && t >= S.tFix;
    if (t < 2 * w && !on) return S.gap <= 1 / 3 ? ['ok', 'A small disturbance reaches the valve', 'Watch the swing after each trip of the wave.'] : ['up', 'A small disturbance reaches the valve', 'Pressure up, gap smaller, less leak, pressure up again.'];
    if (on && t < S.tFix + 2 * w) return ['ok', S.fix === 'bypass' ? 'Bypass is opening' : 'Accumulator is connected', S.fix === 'bypass' ? 'More pressure now sends more water through the bypass.' : 'The vessel takes water when the pressure rises and returns it when it falls.'];
    const ratio = a / Math.max(b, 1e-9); if (a < .004) return ['ok', 'The line is steady', 'The leak continues at static pressure without a swing.'];
    if (ratio > 1.012) return ['up', 'The swing is growing', 'Higher pressure closes the gap, less water leaks out, and the returning wave is stronger.'];
    if (ratio < .985) return ['ok', 'The swing is dying out', on ? (S.fix === 'bypass' ? 'The bypass lets more water out when the pressure rises.' : 'The accumulator takes in water when the pressure rises.') : 'The leak adds less energy than the pipe wall removes.'];
    return ['up', 'Growth has stopped', 'High and low pressure now give nearly the same leak, so the wave gains no more energy.'];
  }
  let last = '';
  function frame() {
    const f = S.t / R.dt, o = drawScene(f); drawSeal(f, o.h); const v = verdict(S.t), sig = v.join('|');
    if (sig !== last) { last = sig; $('say').dataset.s = v[0]; $('sayB').textContent = v[1]; $('sayT').textContent = v[2]; }
    const x = P.X(S.t); P.clip.setAttribute('width', Math.max(0, x - P.x0)); set(P.cur, { x1: x, x2: x }); set(P.dot, { cx: x, cy: P.Y(o.h / H0) }); const on = S.fix === 'bypass' && S.t >= S.tFix, q = at(R.ql, f) + (on ? at(R.qb, f) : 0); set(L.dot, { cx: L.X(q), cy: L.Y(o.h / H0) });
    $('clock').textContent = mmss(S.t); $('scrub').value = S.t; $('scrub').style.setProperty('--p', S.t / TEND * 100 + '%'); $('scrub').setAttribute('aria-valuetext', mmss(S.t));
    const bar = h => (h * BAR).toFixed(1) + ' bar'; $('rS').textContent = bar(H0); $('rN').textContent = bar(o.h) + ', ' + (o.h / H0).toFixed(2) + ' ×'; $('rH').textContent = bar(o.top) + ', ' + (o.top / H0).toFixed(2) + ' ×';
    $('r15').textContent = R.t15 == null ? 'not in 9 min' : mmss(R.t15);
  }
  function tex(id, s) { if (window.katex) window.katex.render(s, $(id), { displayMode: false, throwOnError: false }); }
  function cards() {
    const t = theory(), n = (x, d) => x.toFixed(d);
    $('lv1').textContent = `Seal shuts fully at ${n(t.Hc * BAR, 1)} bar (${n(t.Hc / H0, 2)} × static).`;
    $('lv2').textContent = `${Math.round(t.m * 100)}% closed: ` + (t.m > 1 / 3 ? 'above one third, the swing can grow.' : 'below one third, the swing cannot grow.');
    $('lv3').textContent = `Now ${n(t.lead * 1000, 1)} − ${n(t.wall * 1000, 1)} = ${n(t.grow * 1000, 1)} per 1,000 s: ` + (S.fix === 'acc' ? 'before the accumulator.' : t.grow > 2e-5 ? `doubles in ${mmss(Math.LN2 / t.grow)}.` : 'it dies out.');
    $('lv4').textContent = t.m > 1 / 3 ? `Without friction ${n(t.peak, 2)} × static, ${n(t.peak * H0 * BAR, 1)} bar.` : 'No growth, so there is no final peak.';
    $('lv5').textContent = t.need > 0 ? `At least ${n(t.need * 1000, 1)} L/s for a leak of ${n(S.leak * 1000, 1)} L/s.` : 'No bypass needed.';
  }
  // ---------- controls ----------
  const ICON = { play: '<svg viewBox="0 0 24 24"><path d="M7 4.5v15l13-7.5z"/></svg>', pause: '<svg viewBox="0 0 24 24"><path d="M6 4.5h4.5v15H6zM13.5 4.5H18v15h-4.5z"/></svg>' };
  function seg(id, items, get, put) { const box = $(id); items.forEach(([v, label]) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = label; b.dataset.v = v; b.addEventListener('click', () => put(v)); box.appendChild(b); }); box.sync = () => box.querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', String(b.dataset.v === String(get())))); box.sync(); }
  function sync() {
    [['gap', S.gap * 100, 'oGap', Math.round(S.gap * 100) + '%'], ['leak', S.leak * 1000, 'oLeak', (S.leak * 1000).toFixed(1) + ' L/s'], ['byp', S.byp * 1000, 'oByp', (S.byp * 1000).toFixed(1) + ' L/s'], ['vol', S.vol, 'oVol', S.vol.toFixed(1) + ' m³'], ['thr', S.thr, 'oThr', S.thr ? S.thr + ' s/m²' : 'none']].forEach(([id, v, o, s]) => { const e = $(id); e.value = v; e.style.setProperty('--p', (v - e.min) / (e.max - e.min) * 100 + '%'); $(o).textContent = s; });
    ['speed', 'fric', 'fix', 'cases', 'rec'].forEach(i => $(i).sync()); document.querySelectorAll('[data-fix]').forEach(e => { e.hidden = e.dataset.fix !== S.fix; });
    const need = theory().need * 1000; $('fixNote').textContent = S.fix === 'none' ? 'Let the swing grow, then pick a fix. It acts from the time on the clock.' : (S.fix === 'bypass' ? `Opened at ${mmss(S.tFix)}. ` + (need > 0 ? `This leak needs at least ${need.toFixed(1)} L/s without wall friction.` : 'This leak needs no bypass.') : `Connected at ${mmss(S.tFix)}. ` + (S.thr ? 'The throttle takes energy out of the flow into the vessel.' : 'Without a throttle the vessel slows the swing but takes no energy out of it.' + (R.stop ? ' Here the peak ends higher than with no fix.' : '')));
    $('play').innerHTML = S.playing ? ICON.pause : ICON.play; $('play').setAttribute('aria-label', S.playing ? 'Pause' : 'Play'); $('of').textContent = 'of 9:00 min';
  }
  let raf = 0; function rebuild() { compute(); buildCharts(); cards(); sync(); frame(); }
  const later = () => { if (!raf) raf = requestAnimationFrame(() => { raf = 0; rebuild(); }); };
  seg('speed', [[1, '1×'], [2, '2×'], [4, '4×'], [8, '8×']], () => S.speed, v => { S.speed = v; sync(); });
  seg('cases', [['example', 'Example line'], ['bersimis', 'Near Bersimis']], () => Object.keys(CASES).find(k => Math.abs(CASES[k].gap - S.gap) < 1e-6 && Math.abs(CASES[k].leak - S.leak) < 1e-6), v => { Object.assign(S, CASES[v]); rebuild(); });
  seg('rec', [[true, 'On'], [false, 'Off']], () => S.rec, v => { S.rec = v; rebuild(); });
  seg('fric', [[true, 'On'], [false, 'Off']], () => S.friction, v => { S.friction = v; rebuild(); });
  seg('fix', [['none', 'None'], ['bypass', 'Bypass'], ['acc', 'Accumulator']], () => S.fix, v => { if (v !== S.fix) { S.fix = v; S.tFix = Math.min(S.t, TEND - 20); } rebuild(); });
  [['gap', 'gap', .01], ['leak', 'leak', .001], ['byp', 'byp', .001], ['vol', 'vol', 1], ['thr', 'thr', 1]].forEach(([id, k, s]) => $(id).addEventListener('input', e => { S[k] = +(e.target.value * s).toFixed(5); later(); }));
  $('scrub').addEventListener('input', e => { S.t = Math.min(+e.target.value, R.end); frame(); });
  const toggle = () => { if (!S.playing && S.t >= R.end - .1) S.t = 0; S.playing = !S.playing; sync(); }; $('play').addEventListener('click', toggle);
  $('again').addEventListener('click', () => { S.t = 0; S.playing = true; sync(); frame(); });
  { const s = $('trace'); let down = false; const go = e => { const b = s.getBoundingClientRect(); S.t = clamp((e.clientX - b.left - P.x0) / (P.x1 - P.x0) * TEND, 0, R.end); frame(); }; s.addEventListener('pointerdown', e => { down = true; s.setPointerCapture(e.pointerId); go(e); }); s.addEventListener('pointermove', e => down && go(e)); ['pointerup', 'pointercancel'].forEach(n => s.addEventListener(n, () => { down = false; })); }
  document.addEventListener('keydown', e => { if (e.code === 'Space' && !/BUTTON|INPUT|A/.test(e.target.tagName)) { e.preventDefault(); toggle(); } });

  tex('tx1', 'Q = K\\,(H_c - H)\\,\\sqrt{H}'); tex('tx2', 'm = \\dfrac{H_0}{H_c} > \\dfrac{1}{3}'); tex('tx3', '\\sigma = \\dfrac{a}{2L}\\ln\\dfrac{1 - SZ}{1 + SZ} - c_w'); tex('tx4', '\\dfrac{H_{max}}{H_0} = 1 + \\sqrt{b\\,(2-b)}'); tex('tx4b', 'b = \\dfrac{1}{m} - 1'); tex('tx5', 'Q_b > Q_0\\,\\dfrac{3m - 1}{1 - m}');
  function boot(s) {
    if (s && s.gap) Object.assign(S, s); else if (matchMedia('(prefers-reduced-motion:reduce)').matches) { S.playing = false; S.t = 240; }
    buildScene(); buildSeal(); rebuild();
    let wide = [innerWidth, $('scene').clientWidth].join(); const ro = new ResizeObserver(() => { const w = [innerWidth, $('scene').clientWidth].join(); if (w !== wide) { wide = w; buildScene(); buildSeal(); rebuild(); } }); ro.observe($('scene'));
    let p = 0; const tick = now => { const d = Math.min(.1, (now - p) / 1000); p = now; if (S.playing && !window.__hold) { S.t += d * S.speed; if (S.t >= R.end) { S.t = R.end; S.playing = false; sync(); } frame(); } requestAnimationFrame(tick); }; requestAnimationFrame(n => { p = n; tick(n); });
  }
  const hot = window.claude && window.claude.hot; if (hot && hot.snapshot) hot.snapshot(() => S);
  if (hot && hot.ready) hot.ready(boot); else boot(hot && hot.data);
})();
