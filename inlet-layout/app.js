{
const $ = i => document.getElementById(i), I = window.Inlet, NS = 'http://www.w3.org/2000/svg';
const INK = '#1b3149', MUTE = '#54687c', LINE = '#bccbd8', GAS = '#3b6ea5', ALARM = '#b83427', STEEL = '#8b9aa8', FIELD = '#f6f9fc';
const T = 1.2, FRAMES = 4200;
const DEF = { k: 101.6, m: 1.44, pset: 7.26, lift: 1.652, a: 890 };
const CASES = [
  ['Straight 2 in', { sections: [{ size: 2, len: 1.5 }], leg: null }],
  ['3 in, then 2 in', { sections: [{ size: 3, len: 0.75 }, { size: 2, len: 0.75 }], leg: null }],
  ['2 in, then 3 in', { sections: [{ size: 2, len: 0.75 }, { size: 3, len: 0.75 }], leg: null }],
  ['Leg to a spare valve', { sections: [{ size: 3, len: 0.75 }, { size: 2, len: 0.75 }], leg: { size: 2, len: 0.7, pos: 0.5 } }]];
const VAL = [['k', 'Spring rate', 20, 250, 0.4, v => v.toFixed(0) + ' N/mm'], ['m', 'Moving mass', 0.4, 4, 0.02, v => v.toFixed(2) + ' kg'],
  ['pset', 'Set pressure', 2, 40, 0.02, v => v.toFixed(1) + ' barg'], ['lift', 'Lift at the relief flow', 0.5, 11, 0.002, v => v.toFixed(1) + ' mm'], ['a', 'Speed of sound', 400, 1400, 10, v => v.toFixed(0) + ' m/s']];
const clone = o => JSON.parse(JSON.stringify(o));
let st = { ...clone(CASES[1][1]), ...DEF, kick: 0.02, speed: 40, cs: 1 }, R, sim, t = 0, playing = !matchMedia('(prefers-reduced-motion:reduce)').matches, last = 0, dirty = true;
const cfg = () => ({ k: st.k * 1000, m: st.m, pset: st.pset * 1e5, lift: st.lift / 1000, a: st.a, sections: st.sections, leg: st.leg });

const m2 = v => v.toFixed(2) + ' m';
const el = (n, a, tx) => { const e = document.createElementNS(NS, n); for (const k in a) e.setAttribute(k, a[k]); if (tx !== undefined) e.textContent = tx; return e; };
const tag = (n, a, tx = '') => '<' + n + Object.entries(a).map(([k, v]) => ` ${k}="${v}"`).join('') + '>' + tx + '</' + n + '>';
const txt = (x, y, s, o = {}) => tag('text', { x, y, fill: MUTE, 'font-size': 13.5, ...o }, s);

function opts(id, items, get, set) {
  const b = $(id); b.innerHTML = items.map(([, s], i) => `<button data-i="${i}">${s}</button>`).join('');
  b.onclick = e => { const i = e.target.dataset.i; if (i !== undefined) { set(items[i][0]); } };
  b.sync = () => [...b.children].forEach((c, i) => c.setAttribute('aria-pressed', String(items[i][0] === get())));
}
const fillBar = r => r.style.setProperty('--p', 100 * (r.value - r.min) / (r.max - r.min) + '%');
function slider(box, id, label, min, max, step, val, f, on) {
  const l = document.createElement('label'); l.className = 'sl'; l.innerHTML = `<span>${label}</span><output></output><input type="range" id="${id}" min="${min}" max="${max}" step="${step}">`;
  const r = l.querySelector('input'), o = l.querySelector('output'); r.value = val; o.textContent = f(+r.value); fillBar(r);
  r.oninput = () => { o.textContent = f(+r.value); fillBar(r); on(+r.value); }; box.append(l);
}
const sizeBtns = (cur, on) => { const d = document.createElement('div'); d.className = 'opts'; d.setAttribute('role', 'group'); d.setAttribute('aria-label', 'Pipe size');
  [2, 3, 4, 6].forEach(s => { const b = document.createElement('button'); b.textContent = s + ' in'; b.setAttribute('aria-pressed', String(s === cur)); b.onclick = () => on(s); d.append(b); }); return d; };

function controls() {
  const box = $('secs'); box.innerHTML = ''; const n = st.sections.length;
  st.sections.forEach((q, i) => {
    const d = document.createElement('div'); d.className = 'sec'; const h = document.createElement('div'); h.className = 'hd';
    h.append(n === 1 ? 'Whole line' : i === 0 ? 'At the vessel' : i === n - 1 ? 'At the valve' : 'Middle', sizeBtns(q.size, s => { q.size = s; st.cs = -1; controls(); update(); })); d.append(h);
    slider(d, 'len' + i, 'Length', 0.1, 3, 0.01, q.len, m2, v => { q.len = v; st.cs = -1; $('cases').sync(); update(); }); box.append(d);
  });
  $('add').disabled = n >= 4; $('del').disabled = n <= 1;
  const L = $('legBox'); L.hidden = !st.leg; L.innerHTML = '';
  if (st.leg) {
    const h = document.createElement('div'); h.className = 'hd'; h.append('Side leg', sizeBtns(st.leg.size, s => { st.leg.size = s; st.cs = -1; controls(); update(); })); L.append(h);
    slider(L, 'legLen', 'Length', 0.1, 2, 0.01, st.leg.len, m2, v => { st.leg.len = v; st.cs = -1; $('cases').sync(); update(); });
    slider(L, 'legPos', 'Distance from the vessel', 0.05, 0.95, 0.01, st.leg.pos, v => Math.round(v * 100) + '%', v => { st.leg.pos = v; st.cs = -1; $('cases').sync(); update(); });
  }
  ['cases', 'legOn', 'kick', 'speed'].forEach(i => $(i).sync());
}
opts('cases', CASES.map((c, i) => [i, c[0]]), () => st.cs, i => { Object.assign(st, clone(CASES[i][1])); st.cs = i; controls(); update(); });
opts('legOn', [[false, 'Off'], [true, 'On']], () => !!st.leg, v => { st.leg = v ? { size: 2, len: 0.7, pos: 0.5 } : null; st.cs = -1; controls(); update(); });
opts('kick', [[0.02, '2%'], [0.1, '10%'], [0.3, '30%'], [1, 'Full lift']], () => st.kick, v => { st.kick = v; $('kick').sync(); update(); });
opts('speed', [[100, 'Slowed 100×'], [40, '40×'], [10, '10×']], () => st.speed, v => { st.speed = v; $('speed').sync(); });
$('add').onclick = () => { if (st.sections.length < 4) st.sections.splice(st.sections.length - 1, 0, { size: 3, len: 0.4 }); st.cs = -1; controls(); update(); };
$('del').onclick = () => { if (st.sections.length > 1) st.sections.splice(st.sections.length - 2, 1); st.cs = -1; controls(); update(); };
function valveSliders() { const b = $('valve'); b.innerHTML = ''; VAL.forEach(([k, n, lo, hi, s, f]) => slider(b, 'v' + k, n, lo, hi, s, st[k], f, v => { st[k] = v; update(); }));
  const r = document.createElement('button'); r.className = 'plain'; r.textContent = 'Back to the 2J3 values'; r.onclick = () => { Object.assign(st, DEF); valveSliders(); update(); }; b.append(r);
  const p = document.createElement('p'); p.className = 'note'; p.textContent = 'Seat 40.7 mm and full lift 11.9 mm are fixed.'; b.append(p); }

let queued = false;
function update() { if (queued) return; queued = true; requestAnimationFrame(() => { queued = false; solve(); }); }
function solve() {
  const c = cfg(); R = I.check(c);
  const reaches = Math.min(150, Math.max(70, Math.round(110 * (R.total + (st.leg ? st.leg.len : 0)) / 1.5)));
  sim = I.simulate(c, st.kick, T, reaches, FRAMES); t = 0; dirty = true;
  const over = R.ratio > 1.0005, hits = sim.hits > 2, live = sim.endAmp > 0.012;
  let b, s = `The line is ${m2(R.total)} long and acts like a straight line of ${m2(R.Leq)}. The limit is ${m2(R.Lcrit)}.`;
  if (over) { b = 'Unstable: the oscillation grows'; s += hits ? ' It ends in chatter.' : live ? ' It settles into a small oscillation that does not reach the seat.' : ' It is just past the limit, so it grows slowly.'; }
  else if (hits && live) { b = 'Chatter on a line that passes the check'; s += ' This larger start is enough to keep the disc hitting its seat.'; }
  else { b = 'Stable: the oscillation dies out'; if (R.ratio > 0.97) s += ' It is close to the limit, so it dies out slowly.'; }
  $('sayB').textContent = b; $('sayT').textContent = s; $('say').dataset.s = over || (hits && live) ? 'bad' : 'ok';
  $('rT').textContent = m2(R.total); $('rF').textContent = R.f1.toFixed(0) + ' Hz'; $('rL').textContent = R.flim.toFixed(0) + ' Hz'; $('rE').textContent = m2(R.Leq); $('rC').textContent = m2(R.Lcrit); $('rR').textContent = R.ratio.toFixed(2);
  $('rR').style.color = $('rE').style.color = over ? ALARM : INK;
  $('l1').textContent = `Now: f_v = ${R.fv.toFixed(1)} Hz, S = ${R.S.toFixed(2)}, f_lim = ${R.flim.toFixed(0)} Hz`.replace('f_v', 'fᵥ').replace('f_lim', 'limit');
  $('l2').textContent = `Now: pipe frequency = ${R.f1.toFixed(0)} Hz`; $('l3').textContent = `Now: ${m2(R.Leq)} ${over ? '>' : '<'} ${m2(R.Lcrit)}`;
  drawScene(); drawFreq(); drawTrace(); drawClose();
}

/* ---------- main picture ---------- */
let G = {};
const bh = s => 9 + I.BORE[s] * 0.2;
const mix = (a, b, k) => a.map((v, i) => Math.round(v + (b[i] - v) * k));
const col = d => { const k = Math.max(-1, Math.min(1, d)); return 'rgb(' + (k > 0 ? mix([214, 226, 237], [197, 62, 48], k) : mix([214, 226, 237], [52, 104, 163], -k)) + ')'; };
function drawScene() {
  const v = $('scene'), W = v.clientWidth, H = v.clientHeight, x0 = W < 520 ? 84 : 118, xe = W - (W < 520 ? 78 : 118), y = W < 520 ? 304 : 262, lay = R.lay;
  const total = R.total, sc = (xe - x0) / Math.max(total, R.Leq, R.Lcrit, st.leg ? st.leg.pos * total + st.leg.len : 0, 1.6);
  v.setAttribute('viewBox', `0 0 ${W} ${H}`); G = { W, H, x0, y, sc, xv: x0 + total * sc };
  let s = '<defs><linearGradient id="st" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#b9c5d0"/><stop offset=".45" stop-color="#8b9aa8"/><stop offset="1" stop-color="#5e6f80"/></linearGradient><linearGradient id="vs" x1="0" x2="1" y1="0" y2="0"><stop offset="0" stop-color="#a9bccd"/><stop offset="1" stop-color="#d9e4ed"/></linearGradient><linearGradient id="pp"></linearGradient><linearGradient id="lg"></linearGradient></defs>';
  const vw = W < 520 ? 60 : 84;
  s += tag('rect', { x: x0 - vw, y: y - 82, width: vw, height: 130, rx: 20, fill: 'url(#vs)', stroke: INK, 'stroke-width': 2.5 });
  s += txt(x0 - vw / 2, y - 24, 'Vessel', { 'text-anchor': 'middle', fill: INK, 'font-weight': 600, 'font-size': 14 }) + (W < 520 ? '' : txt(x0 - vw / 2, y - 6, 'large', { 'text-anchor': 'middle', 'font-size': 13 }));
  // pressure trace frame
  const yb = y - 92; G.yb = yb;
  s += tag('line', { x1: x0, x2: G.xv - 44, y1: yb, y2: yb, stroke: MUTE, 'stroke-dasharray': '5 5', 'stroke-width': 1.2 });
  s += tag('path', { id: 'wave', fill: 'none', stroke: INK, 'stroke-width': 2.6, 'stroke-linejoin': 'round' }) + tag('path', { id: 'waveF', fill: '#3b6ea5', 'fill-opacity': 0.13, stroke: 'none' });
  // side leg behind the line
  if (lay.leg) {
    let xj = x0; for (let j = 0; j <= lay.leg.joint; j++) xj += lay.s[j].len * sc;
    const h = bh(lay.leg.size), yl = y + 58, px = lay.leg.len * sc, dn = yl - y, hx = Math.max(16, px - dn), x1 = xj + hx; G.leg = { xj, yl, hx, dn, h };
    s += tag('path', { d: `M${xj} ${y}V${yl}H${x1}`, fill: 'none', stroke: INK, 'stroke-width': h + 5, 'stroke-linejoin': 'round' }) + tag('path', { d: `M${xj} ${y}V${yl}H${x1}`, fill: 'none', stroke: 'url(#lg)', 'stroke-width': h, 'stroke-linejoin': 'round' });
    s += `<path d="M${x1} ${yl - 14}L${x1 + 26} ${yl + 14}V${yl - 14}L${x1} ${yl + 14}Z" fill="${INK}" stroke="${INK}" stroke-width="2" stroke-linejoin="round"/>`;
    s += txt(x1 + 34, yl + 5, x1 + 150 < W ? 'closed, ' + m2(lay.leg.len) + ' leg' : 'closed', { class: 'halo', fill: INK });
  } else G.leg = null;
  // main line
  let x = x0, d1 = '', d2 = ''; const seg = [];
  st.sections.forEach((q, i) => { const h = bh(q.size), x2 = x + q.len * sc; seg.push([x, x2, h, q]); x = x2; });
  const top = [], bot = []; seg.forEach(([a, b, h], i) => { const r = i && i < seg.length ? 7 : 0, r2 = i < seg.length - 1 ? 7 : 0; top.push([a + r, y - h / 2], [b - r2, y - h / 2]); bot.push([a + r, y + h / 2], [b - r2, y + h / 2]); });
  const hz = seg[seg.length - 1][2]; top[top.length - 1][0] += hz / 2; bot[bot.length - 1][0] += hz / 2;
  s += tag('path', { d: 'M' + top.map(p => p.join(' ')).join('L') + 'L' + bot.reverse().map(p => p.join(' ')).join('L') + 'Z', fill: 'url(#pp)', stroke: INK, 'stroke-width': 2.5, 'stroke-linejoin': 'round' });
  seg.forEach(([a, b, h, q]) => { const w = b - a; if (w > 40) s += txt((a + b) / 2 - (b === seg[seg.length - 1][1] && w > 110 ? 14 : 0), y - h / 2 - 8, w > (W < 520 && b === seg[seg.length - 1][1] ? 130 : 86) ? `${q.size} in, ${m2(q.len)}` : `${q.size} in`, { 'text-anchor': 'middle', fill: INK, class: 'halo' }); });
  // relief valve
  const X = G.xv, yt = y - hz / 2; G.yt = yt;
  s += `<path d="M${X - 13} ${yt + 3}V${yt - 20}H${X + 13}V${yt + 3}Z" fill="#d6e2ed" stroke="${INK}" stroke-width="2.5"/>`;
  s += `<path d="M${X - 30} ${yt - 20}h60v-14h34v-34h-34v-14h-60z" fill="url(#st)" stroke="${INK}" stroke-width="2.5" stroke-linejoin="round"/>` + tag('rect', { x: X - 21, y: yt - 74, width: 42, height: 46, fill: '#eef4f9', stroke: INK, 'stroke-width': 1.5 });
  s += `<path d="M${X - 15} ${yt - 28}h30" stroke="${INK}" stroke-width="3"/>` + tag('rect', { x: X - 20, y: yt - 168, width: 40, height: 86, rx: 5, fill: '#eef4f9', stroke: INK, 'stroke-width': 2.5 });
  s += tag('rect', { x: X - 25, y: yt - 180, width: 50, height: 13, rx: 3, fill: 'url(#st)', stroke: INK, 'stroke-width': 2.5 });
  s += tag('path', { id: 'spr', fill: 'none', stroke: GAS, 'stroke-width': 2.6, 'stroke-linejoin': 'round' }) + tag('rect', { id: 'dsc', x: X - 17, width: 34, height: 7, rx: 2, fill: INK }) + tag('circle', { id: 'fl', cx: X, cy: yt - 28, r: 26, fill: ALARM, opacity: 0 });
  s += txt(X + 34, yt - 118, W < 520 ? '' : 'relief valve', { fill: INK }) ;
  // length bars
  const yq = H - 62, over = R.ratio > 1.0005;
  const bar = (yy, L, c, lab) => { const w = L * sc, inn = w > (W < 520 ? 135 : 250); return tag('rect', { x: x0, y: yy - 12, width: w, height: 24, rx: 4, fill: c }) + txt(inn ? x0 + 12 : x0 + w + 8, yy + 5, lab, { fill: inn ? '#fff' : INK, 'font-weight': 600, 'font-size': 14, ...(inn ? {} : { class: 'halo' }) }); };
  s += bar(yq, R.Leq, over ? ALARM : GAS, W < 520 ? `acts like ${m2(R.Leq)}` : `acts like a straight line of ${m2(R.Leq)}`) + bar(yq + 32, R.Lcrit, INK, `limit ${m2(R.Lcrit)}`);
  s += tag('line', { x1: x0 + R.Lcrit * sc, x2: x0 + R.Lcrit * sc, y1: yq - 18, y2: yq + 46, stroke: INK, 'stroke-width': 2, 'stroke-dasharray': '4 3' });
  if (W >= 520) s += txt(x0 - 10, yq + 5, 'Equivalent', { 'text-anchor': 'end' }) + txt(x0 - 10, yq + 37, 'Critical', { 'text-anchor': 'end' });
  v.innerHTML = s;
}
function moveScene(f) {
  if (!$('wave')) return; const { x0, xv, yb, W, sc, yt } = G, nn = sim.nn, pb = sim.pbar, ref = 0.45 * pb, base = f * nn;
  const dev = i => Math.tanh((sim.prof[base + i] - pb) / ref); let d = '', stops = '', xx = x0;
  const pts = []; R.lay.s.forEach((q, j) => { const w = q.len * sc; for (let i = 0; i <= sim.n[j]; i++) pts.push([xx + w * i / sim.n[j], dev(sim.off[j] + i)]); xx += w; });
  const xm = xv - 44; pts.forEach(([a, b], i) => { if (a <= xm + 1) d += (i ? 'L' : 'M') + a.toFixed(1) + ' ' + (yb - 44 * b).toFixed(1); });
  $('wave').setAttribute('d', d); $('waveF').setAttribute('d', d + `L${xm.toFixed(1)} ${yb}L${x0} ${yb}Z`);
  const every = Math.max(1, Math.floor(pts.length / 24)); for (let i = 0; i < pts.length; i += every) stops += `<stop offset="${((pts[i][0] - x0) / (xv - x0 + 0.01)).toFixed(3)}" stop-color="${col(pts[i][1])}"/>`; $('pp').innerHTML = stops;
  if (G.leg) { const a = dev2(f, 0), b = dev2(f, sim.nd); $('lg').innerHTML = `<stop offset="0" stop-color="${col(a)}"/><stop offset="1" stop-color="${col(b)}"/>`; }
  const l = sim.lift[f] / I.XMAX, yd = yt - 35 - 32 * l; $('dsc').setAttribute('y', yd);
  let p = `M${xv} ${yd}V${yt - 88}`; const a = yt - 162, b = yt - 90 - 10 * l; for (let i = 0; i <= 10; i++) p += (i ? 'L' : 'M') + (xv + (i % 2 ? 13 : -13)) + ' ' + (b + (a - b) * i / 10).toFixed(1); $('spr').setAttribute('d', p);
  $('fl').setAttribute('opacity', (0.55 * hitGlow()).toFixed(2));
}
const dev2 = (f, i) => Math.tanh((sim.legp[f * (sim.nd + 1) + i] - sim.pbar) / (0.45 * sim.pbar));
function hitGlow() { let g = 0; for (let i = sim.hitAt.length - 1; i >= 0; i--) { const d = t - sim.hitAt[i]; if (d >= 0) { g = Math.max(0, 1 - d / 0.004); break; } } return g; }

/* ---------- frequencies ---------- */
function drawFreq() {
  const v = $('freq'), W = v.clientWidth, H = v.clientHeight, fm = 1.75 * R.flim, top = 86, bot = H - 26, Y = f => bot - (bot - top) * f / fm, xa = 62, xb = 128, inBand = f => f < R.flim;
  v.setAttribute('viewBox', `0 0 ${W} ${H}`);
  let s = txt(16, 27, 'Frequency, Hz', { fill: INK, 'font-weight': 600, 'font-size': 15 }) + txt(16, 46, 'Lowest pipe frequency must be', { 'font-size': 13 }) + txt(16, 63, 'above the limit', { 'font-size': 13 });
  s += tag('rect', { x: xa, y: top, width: xb - xa, height: bot - top, fill: '#e3ebf2', rx: 4 }) + tag('rect', { x: xa, y: Y(R.flim), width: xb - xa, height: Y(0) - Y(R.flim), fill: '#eab7b0' });
  const step = [10, 20, 25, 50, 100, 200].find(q => fm / q <= 7) || 500;
  for (let f = 0; f <= fm; f += step) s += txt(xa - 8, Y(f) + 5, f, { 'text-anchor': 'end', 'font-size': 13 }) + tag('line', { x1: xa - 4, x2: xa, y1: Y(f), y2: Y(f), stroke: MUTE });
  s += tag('line', { x1: xa, x2: xb, y1: Y(R.flim), y2: Y(R.flim), stroke: ALARM, 'stroke-width': 2.5 }) + tag('line', { x1: xa, x2: xb, y1: Y(R.fv), y2: Y(R.fv), stroke: INK, 'stroke-width': 1.5, 'stroke-dasharray': '4 3' });
  const lab = [[R.flim, 'limit ' + R.flim.toFixed(0), ALARM, 0], [R.fv, 'valve ' + R.fv.toFixed(0), INK, 0]];
  R.modes.filter(f => f < fm).slice(0, 4).forEach((f, i) => { const c = inBand(f) ? ALARM : GAS; s += tag('line', { x1: xa - 0, x2: xb + 14, y1: Y(f), y2: Y(f), stroke: c, 'stroke-width': 5, 'stroke-linecap': 'round' }); lab.push([f, `pipe ${f.toFixed(0)}`, c, 1]); });
  lab.sort((a, b) => b[0] - a[0]); let prev = -99; lab.forEach(q => { let yy = Y(q[0]) + 5; if (yy < prev + 19) yy = prev + 19; prev = yy; s += txt(xb + 22, yy, q[1], { fill: q[2], 'font-weight': q[3] ? 600 : 400, 'font-size': 14.5 }); });
  if (R.modes[0] > fm) s += txt(xb + 22, top + 5, `pipe ${R.f1.toFixed(0)} ↑`, { fill: GAS, 'font-weight': 600, 'font-size': 14.5 });
  v.innerHTML = s;
}

/* ---------- lift against time ---------- */
let TR = {};
function drawTrace() {
  const v = $('trace'), W = v.clientWidth, H = v.clientHeight, l = 52, r = 16, tp = 38, b = 30; let mx = 0; for (const q of sim.lift) mx = Math.max(mx, q);
  const top = Math.min(100, Math.max(20, Math.ceil(100 * mx / I.XMAX / 10) * 10)), X = q => l + (W - l - r) * q / T, Y = p => H - b - (H - tp - b) * p / top; TR = { X, Y, l, r, W, H, top, tp, b };
  v.setAttribute('viewBox', `0 0 ${W} ${H}`);
  let s = txt(16, 25, 'Disc lift, % of full lift', { fill: INK, 'font-weight': 600, 'font-size': 15 });
  const st5 = top <= 30 ? 10 : top <= 60 ? 20 : 25; for (let p = 0; p <= top; p += st5) s += tag('line', { x1: l, x2: W - r, y1: Y(p), y2: Y(p), stroke: p ? LINE : ALARM, 'stroke-width': p ? 1 : 2 }) + txt(l - 8, Y(p) + 5, p || 'seat', { 'text-anchor': 'end', 'font-size': 13, fill: p ? MUTE : ALARM });
  for (let q = 0; q <= T + 1e-9; q += W < 460 ? 0.4 : 0.2) s += txt(X(q), H - 9, q ? q.toFixed(1) + ' s' : '0', { 'text-anchor': q > T - 0.01 ? 'end' : 'middle', 'font-size': 13 });
  let d = ''; const n = sim.frames, px = Math.max(1, Math.floor(n / ((W - l - r) * 2))); // min and max per column keeps the envelope
  for (let i = 0; i < n; i += px) { let lo = 9, hi = 0; for (let k = i; k < Math.min(n, i + px); k++) { lo = Math.min(lo, sim.lift[k]); hi = Math.max(hi, sim.lift[k]); } const x = X(i * sim.dt).toFixed(1); d += (i ? 'L' : 'M') + x + ' ' + Y(100 * lo / I.XMAX).toFixed(1) + (hi > lo ? 'L' + x + ' ' + Y(100 * hi / I.XMAX).toFixed(1) : ''); }
  s += `<defs><clipPath id="cp"><rect id="cpr" x="${l}" y="0" height="${H}" width="0"/></clipPath></defs>` + tag('path', { d, fill: 'none', stroke: '#b4c4d2', 'stroke-width': 1.1 }) + tag('path', { d, fill: 'none', stroke: GAS, 'stroke-width': 1.5, 'clip-path': 'url(#cp)' });
  const seen = {}; sim.hitAt.forEach(h => { const x = Math.round(X(h) / 6); if (!seen[x]) { seen[x] = 1; s += tag('circle', { cx: x * 6, cy: Y(0), r: 3, fill: ALARM }); } });
  s += tag('line', { id: 'now', y1: tp - 6, y2: H - b, stroke: INK, 'stroke-width': 1.6 }) + tag('circle', { id: 'dot', r: 6, fill: ALARM, stroke: '#fff', 'stroke-width': 2 });
  v.innerHTML = s;
}
function moveTrace(f) { const x = TR.X(t); $('cpr').setAttribute('width', Math.max(0, x - TR.l)); $('now').setAttribute('x1', x); $('now').setAttribute('x2', x); $('dot').setAttribute('cx', x); $('dot').setAttribute('cy', TR.Y(100 * sim.lift[f] / I.XMAX)); }

/* ---------- disc and seat ---------- */
function drawClose() {
  const v = $('close'), W = v.clientWidth, H = v.clientHeight, cx = W / 2, ys = H - 62; v.setAttribute('viewBox', `0 0 ${W} ${H}`);
  let s = txt(16, 25, 'Disc and seat', { fill: INK, 'font-weight': 600, 'font-size': 15 }) + tag('text', { id: 'cl', x: W - 14, y: 25, 'text-anchor': 'end', 'font-size': 14, fill: INK, 'font-weight': 600 });
  s += tag('rect', { x: cx - 42, y: ys, width: 84, height: H - ys + 4, fill: '#8fb4d8' }) + `<path d="M${cx - 42} ${H + 4}V${ys}h-20v${H - ys + 4}z M${cx + 42} ${H + 4}V${ys}h20v${H - ys + 4}z" fill="#8b9aa8" stroke="${INK}" stroke-width="2.5"/>`;
  s += tag('path', { id: 'jet', fill: '#8fb4d8' }) + tag('circle', { id: 'fl2', cx, cy: ys, r: 60, fill: ALARM, opacity: 0 }) + tag('path', { id: 'dd', fill: '#33506e', stroke: INK, 'stroke-width': 2.5, 'stroke-linejoin': 'round' }) + tag('path', { id: 'ds', fill: 'none', stroke: GAS, 'stroke-width': 4, 'stroke-linejoin': 'round' });
  G.c = { cx, ys, H, W }; v.innerHTML = s;
}
function moveClose(f) {
  const { cx, ys } = G.c, l = sim.lift[f] / I.XMAX, room = ys - 118, y = ys - room * l - 2; $('cl').textContent = (l * 11.9).toFixed(1) + ' mm';
  $('dd').setAttribute('d', `M${cx - 58} ${y}h116v-13h-46v-13h-24v13h-46z`); let p = ''; const a = 40, b = y - 26; for (let i = 0; i <= 9; i++) p += (i ? 'L' : 'M') + (cx + (i % 2 ? 26 : -26)) + ' ' + (b + (a - b) * i / 9).toFixed(1); $('ds').setAttribute('d', p);
  const g = ys - y, wj = 58 + 50 * Math.min(1, l * 2); $('jet').setAttribute('d', g > 3 ? `M${cx - wj} ${y}H${cx + wj}L${cx + wj + 4} ${ys}H${cx - wj - 4}Z` : ''); $('fl2').setAttribute('opacity', (0.5 * hitGlow()).toFixed(2));
}

/* ---------- playback ---------- */
const ICON = { p: '<svg viewBox="0 0 20 20"><path d="M4 2h4v16H4zM12 2h4v16h-4z"/></svg>', r: '<svg viewBox="0 0 20 20"><path d="M5 2l13 8-13 8z"/></svg>' };
const icon = () => { $('play').innerHTML = playing ? ICON.p : ICON.r; $('play').setAttribute('aria-label', playing ? 'Pause' : 'Play'); };
$('play').onclick = () => { playing = !playing; if (playing && t >= T - 0.002) t = 0; icon(); dirty = true; }; $('again').onclick = () => { t = 0; playing = true; icon(); dirty = true; };
$('scrub').oninput = e => { t = e.target.value * T; dirty = true; };
{ const v = $('trace'); let down = false; const go = e => { const b = v.getBoundingClientRect(); t = Math.max(0, Math.min(T - 0.001, (e.clientX - b.left - TR.l) / (TR.W - TR.l - TR.r) * T)); dirty = true; };
  v.onpointerdown = e => { down = true; v.setPointerCapture(e.pointerId); go(e); }; v.onpointermove = e => down && go(e); v.onpointerup = v.onpointercancel = () => down = false; }
function tick(now) {
  const dt = Math.min(0.1, (now - last) / 1000 || 0); last = now;
  if (playing) { t += dt / st.speed; if (t >= T) { t = T - 0.001; playing = false; icon(); } dirty = true; }
  if (dirty && sim) { const f = Math.min(sim.frames - 1, Math.floor(t / sim.dt)); moveScene(f); moveTrace(f); moveClose(f); $('clock').textContent = (t * 1000).toFixed(0) + ' ms'; $('scrub').value = t / T; fillBar($('scrub')); dirty = false; }
  requestAnimationFrame(tick);
}
$('of').textContent = `of ${T * 1000} ms real time`;
let ready = false;
controls(); valveSliders(); icon(); solve(); ready = true; requestAnimationFrame(tick);
const ro = new ResizeObserver(() => { if (ready) { drawScene(); drawFreq(); drawTrace(); drawClose(); dirty = true; } }); ro.observe($('scene')); ro.observe($('trace'));
window.__demo = { get R() { return R; }, get sim() { return sim; }, set(o) { Object.assign(st, o); controls(); valveSliders(); solve(); }, at(x) { t = x; playing = false; icon(); dirty = true; } };
}
