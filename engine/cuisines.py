"""Which cuisine do these ingredients look like?

Method: naive Bayes. For every cuisine: how normal is each ingredient there, compared with all cuisines? Those add up.
Every cuisine starts equal, so a big collection does not win by its size. How good it is: tools/measure_cuisines.py.
"""
import math

NO_FINGERPRINT = {'american'}      # a mix of everything: only 3% of these recipes were recognised
SMOOTH = 0.5            # so an ingredient that was never seen in a cuisine does not rule it out
SOFTEN = 0.4           # the raw method is far too sure of itself; tools/measure_cuisines.py finds this value

def look_alike(k, items, without=None, soften=SOFTEN):
    """-> [(cuisine, share from 0 to 1, [ingredients that point to it most])], highest first"""
    cuisines = {c: r for c, r in k.cuisines.items() if c not in NO_FINGERPRINT}
    sizes = {c: len(r - {without}) for c, r in cuisines.items()}
    items = [i for i in items if any(k.used_in.get(i, set()) & r - {without} for r in cuisines.values())]
    share = {c: {i: (len(k.used_in[i] & r - {without}) + SMOOTH) / (sizes[c] + 2 * SMOOTH) for i in items} for c, r in cuisines.items()}
    if not items: return []
    middle = {i: sum(math.log(share[c][i]) for c in share) / len(share) for i in items}
    points = {c: {i: math.log(share[c][i]) - middle[i] for i in items} for c in share}
    total = {c: soften * sum(p.values()) for c, p in points.items()}
    top = max(total.values()); weight = {c: math.exp(t - top) for c, t in total.items()}; s = sum(weight.values())
    return [(c, weight[c] / s, [i for i, p in sorted(points[c].items(), key=lambda x: -x[1])[:3] if p > 0]) for c in sorted(weight, key=weight.get, reverse=True)]
