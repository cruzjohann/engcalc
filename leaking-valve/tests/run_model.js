/* Runs the calculation of the demo (../model.js) in Node.
   Input on stdin: a list of runs. Output: for each run the time step, the pressure and flow at the valve and, if asked, more.
   { p: settings of the line, T: seconds, fix: { kind: 'bypass' | 'acc', t, flow, gas, throttle }, all: true for the water balance } */
const { Line } = require('../model.js');
const RAMP = 10;                                                    // the bypass opens over 10 s, as on the page
const runs = JSON.parse(require('fs').readFileSync(0, 'utf8'));
process.stdout.write(JSON.stringify(runs.map(r => {
  const l = new Line(r.p), n = Math.round(r.T / l.dt), v = l.N, f = r.fix, k0 = f ? Math.round(f.t / l.dt) : Infinity;
  const H = [l.H[v]], out = { dt: l.dt, Z: l.Z, T4: l.T4, limit: l.limit(), rest: l.H[v] - l.H0 * (r.p.kick == null ? 0.02 : r.p.kick), mode: l.mode(l.slopeAtStatic(), l.leak + l.bypass), H };
  if (r.all) { out.in = [l.Q[0]]; out.out = [l.Q[v]]; out.mean = [mean(l)]; out.V = [l.V]; out.gas = [l.accC]; out.acc = [0]; }
  for (let k = 1; k <= n; k++) {
    if (k > k0) { if (f.kind === 'bypass') l.set({ bypass: f.flow * Math.min(1, (l.t - f.t) / RAMP) }); else if (!(l.accV > 0)) l.set({ accV: f.gas, accR: f.throttle }); }
    l.step(); H.push(l.H[v]);
    if (r.all) { out.in.push(l.Q[0]); out.out.push(l.Q[v]); out.mean.push(mean(l)); out.V.push(l.V); out.gas.push(l.accC); out.acc.push(l.qa || 0); }
  }
  return out;
})));
function mean(l) { let s = 0; for (let i = 0; i <= l.N; i++) s += l.H[i] * (i === 0 || i === l.N ? 0.5 : 1); return s / l.N; }
