#!/usr/bin/env python3
"""How good is the cuisine guess? Every recipe is guessed while it does not count itself. Usage: python3 tools/measure_cuisines.py"""
import math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from engine.cuisines import NO_FINGERPRINT, look_alike
from engine.knowledge import Knowledge

k = Knowledge(); true = {}; names = [c for c in k.cuisines if c not in NO_FINGERPRINT]
for c, rs in ((c, k.cuisines[c]) for c in names):
    for r in rs: true.setdefault(r, set()).add(c)
test = [r for r in true if len(k.recipes[r]) >= 3]
for soften in [float(x) for x in sys.argv[1:]] or [0.2, 0.3, 0.4]:
    first = three = loss = 0; per = {c: [0, 0] for c in names}; bins = {}
    for r in test:
        g = look_alike(k, k.recipes[r], without=r, soften=soften)
        hit = g[0][0] in true[r]; first += hit; three += any(c in true[r] for c, *_ in g[:3])
        loss -= math.log(max(sum(s for c, s, _ in g if c in true[r]), 1e-9))
        for c in true[r]: per[c][0] += g[0][0] == c; per[c][1] += 1
        b = bins.setdefault(int(g[0][1] * 5), [0, 0, 0]); b[0] += 1; b[1] += hit; b[2] += g[0][1]
    n = len(test)
    print(f'soften {soften}: {n} recipes, first guess right {first/n:.0%}, in the first three {three/n:.0%}, error {loss/n:.3f}')
    print('   said -> true: ' + ', '.join(f'{b[2]/b[0]:.0%} -> {b[1]/b[0]:.0%} (n={b[0]})' for _, b in sorted(bins.items())))
print('per cuisine: ' + ', '.join(f'{c} {a/max(b,1):.0%} of {b}' for c, (a, b) in sorted(per.items(), key=lambda x: -x[1][0]/max(x[1][1],1))))
print(f'random guessing: {1/len(names):.0%}; always the biggest: {max(sum(c in true[r] for r in test) for c in names)/len(test):.0%}')
