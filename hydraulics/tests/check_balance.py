"""The answers of the page, put into the equations of the second solver. Nothing is solved here, so this also covers the networks
that the second solver cannot solve by itself. Usage: python3 check_balance.py [number] [seed]"""
import random, sys
import numpy as np
from check_networks import N, SEED, TABLE, app, balancing, design
from independent_solver import Net

R = random.Random(SEED); models = [balancing(R) if R.random() < .75 else design(R) for _ in range(N)]; a = app({'models': models}, 'b'); worst = 0; ne = nn = done = 0; bad = []; no = 0; unsettled = 0
for k, m in enumerate(models):
    r = a['results'][k]
    if not r['ok']: no += 1; continue
    if any('no single steady answer' in c['msg'] for c in r['checks']): unsettled += 1; continue
    e, n, skip = Net(m, TABLE).solve(at=r['res']); done += 1; ne += n; nn += skip; closed = any(x['p'].get('st') in ('closed', 'off') for x in m['nodes'])
    if e > (2e-3 if closed else 1e-4): bad.append((k, e, r['status']))
    else: worst = max(worst, e)
print(f"app version {a['version']}: {N} networks. Answers checked: {done}, with {ne} equations. Refused by the page: {no}. No single steady answer: {unsettled}")
print(f'largest imbalance in one equation: {worst:.1e} (kPa or m3/h). Equations left out because they concern a cut-off leg without a pressure: {nn}')
for b in bad[:12]: print('  ', b)
print('ALL PASS' if not bad else f'{len(bad)} NETWORKS DO NOT BALANCE'); sys.exit(bool(bad))
