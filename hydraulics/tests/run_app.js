// Runs the app's own engine, taken straight from ../index.html, on a list of models.
// Usage: node run_app.js models.json results.json [path/to/index.html]
const fs = require('fs'), path = require('path');
const [, , inFile, outFile, html] = process.argv;
const page = fs.readFileSync(html || path.join(__dirname, '..', 'index.html'), 'utf8');
const engine = page.slice(page.indexOf('/*ENGINE-START*/'), page.indexOf('/*ENGINE-END*/'));
const api = new Function(engine + ';return {solve, systemCurve, FIT, fitK, friction, colebrook, orificeK, orificeLimits, pumpH, pumpEff, pumpNPSHr, curveOf, viscFactors, waterProps, erosional, elemDetail, APP_VERSION};')();
const job = JSON.parse(fs.readFileSync(inFile, 'utf8'));
const out = { version: api.APP_VERSION };
if (job.models) out.results = job.models.map(m => { const r = api.solve(m, m.set || { vmax: 0, vmin: 0, C: 100, Patm: 101.325 }); return { ok: r.ok, status: r.status, checks: r.checks, res: r.res, iters: r.iters }; });
if (job.system) out.system = job.system.map(s => api.systemCurve(s.model, { Patm: 101.325 }, s.id, s.q));
if (job.call) out.call = job.call.map(c => api[c.f](...c.a));
if (job.fit) out.fit = api.FIT;
fs.writeFileSync(outFile, JSON.stringify(out));
