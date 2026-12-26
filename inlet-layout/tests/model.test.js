// Run: node tests/model.test.js
const I = require('../model.js'); let bad = 0;
const ok = (n, got, want, tol) => { const g = Math.abs(got - want) <= tol; if (!g) bad++; console.log((g ? 'ok   ' : 'FAIL ') + n + ': ' + got.toFixed(4) + ' (expected ' + want.toFixed(4) + ')'); };
const V = { k: 101600, m: 1.44, pset: 726000, a: 890, lift: 0.001655 };
const E = {"a": 0.80325, "b": 1.3244, "c": 1.27607, "d": 0.88856, "s": 5.34491}; // from the Python model
const base = o => ({ ...V, leg: null, ...o });
const L0 = I.valve(V).Lcrit;
ok('f_v, Hz', I.valve(V).fv, 42.27, 0.02); ok('L_crit, m', L0, 1.394, 0.004);
const r = (s, leg) => I.check(base({ sections: s, leg })).Leq / L0;
ok('straight line', r([{ size: 2, len: L0 }]), 1, 1e-6);
ok('3 in then 2 in', r([{ size: 3, len: L0 / 2 }, { size: 2, len: L0 / 2 }]), E.a, 0.0006);
ok('2 in then 3 in', r([{ size: 2, len: L0 / 2 }, { size: 3, len: L0 / 2 }]), E.b, 0.0006);
ok('leg of 0.5 L_crit at mid-line', r([{ size: 2, len: L0 }], { size: 2, len: L0 / 2, pos: 0.5 }), E.c, 0.0006);
ok('3 in line, 2 in leg', r([{ size: 3, len: L0 / 2 }, { size: 2, len: L0 / 2 }], { size: 2, len: 0.3 * L0, pos: 0.5 }), E.d, 0.0008);
// time-domain runs either side of the limit
const run = (s, k) => I.simulate(base({ sections: s }), k, 2.0, 120, 6000);
ok('0.95 of the limit, 2% start dies out', run([{ size: 2, len: 0.95 * L0 }], 0.02).endAmp, 0, 0.002);
ok('1.05 of the limit, 2% start, small loop, % of full lift', 100 * run([{ size: 2, len: 1.05 * L0 }], 0.02).endAmp, E.s, 0.25);
const two = f => [{ size: 3, len: 0.5 / E.a * f * L0 }, { size: 2, len: 0.5 / E.a * f * L0 }];
const g = run(two(1.05), 0.02); ok('3 then 2 in, 1.05 of its limit, ends in chatter', g.hits > 5 ? 1 : 0, 1, 0);
ok('3 then 2 in, 0.95 of its limit, dies out', run(two(0.95), 0.02).endAmp, 0, 0.002);
console.log(bad ? bad + ' failed' : 'all passed'); process.exit(bad ? 1 : 0);
