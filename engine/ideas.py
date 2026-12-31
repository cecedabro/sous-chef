"""Unusual combinations with a reason.

The idea is a chain. A goes with B, B goes with C, but A and C were never seen together. B is the bridge that may make it work.
The engine only proposes combinations. Whether it tastes good is for the cook to find out.
"""
import collections, random
from dataclasses import dataclass

from .knowledge import STRONG_LINK
from .methods import Methods

STAR = {'herb', 'fruit', 'vegetable', 'nut and seed', 'dairy and egg', 'sauce and condiment', 'fish'}      # what may be the surprise. Flour or stock with leek surprises nobody
MEAT_FISH = {'meat', 'fish'}
CARRIES_FLAVOUR = {'herb', 'spice', 'fruit', 'vegetable', 'sauce and condiment', 'nut and seed'}         # milk or flour joins everything, so it explains nothing
MIN_USE = 8             # an ingredient in fewer recipes gives no solid proof

@dataclass(frozen=True)
class Idea:
    start: str
    bridge: str
    surprise: str
    method: str
    because: list
    warning: str

def _strength(p):
    """0 to 1: the better of our own recipes (6 times more than chance = 1) and FlavorGraph (0.45 = 1)."""
    ours = p.recipes / p.expected / 6 if p.recipes >= 3 and p.expected else 0
    return min(1, max(ours, (p.flavorgraph or 0) / 0.45))

def _friends(k, a):
    """What clearly goes with a, with the proof."""
    out = {}
    for b, rs in k.used_in.items():
        if b == a or b in k.basics or len(rs) < MIN_USE or k.related(a, b): continue
        p = k.pair(a, b)
        if p.status == 'common' and _strength(p) >= 0.4: out[b] = p
    return out

def _any_kind(k, a):
    """The recipes with this or with a kind of it: a hard-boiled egg is an egg too"""
    return {r for i, rs in k.used_in.items() if a in k.family(i) for r in rs}

def _where(k, a, b):
    """The cuisine that uses this pair most, counted per recipe of that cuisine."""
    both = k.used_in[a] & k.used_in[b]
    n = {c: len(both & r) for c, r in k.cuisines.items() if len(both & r) >= 2}
    return max(n, key=lambda c: n[c] / len(k.cuisines[c])) if n else None

def _methods(k, a):
    """Methods with heat that are used more in recipes with a than in others."""
    m = Methods(); mine = k.used_in[a]; count = lambda rs: collections.Counter(x for r in rs for x in k.recipe_methods.get(r, ()) if m.heat(x) != 'none' and x not in ('melt', 'reduce'))
    here, all_ = count(mine), count(k.recipes)
    return {x: (n, len(mine)) for x, n in here.items() if n >= 3 and n / len(mine) > all_[x] / len(k.recipes)}

def surprise(k, start, seed=None):
    """One idea for this ingredient, or None if there is too little proof. The same seed gives the same idea."""
    rnd = random.Random(seed); near = _friends(k, start); chains = []
    for bridge in sorted(b for b in near if k.group[b] in CARRIES_FLAVOUR):
        for c in sorted(_friends(k, bridge)):
            if c in near or k.group[c] not in STAR or any(k.related(x, c) for x in k.basics | {start}) or k.group[c] == k.group[start] or MEAT_FISH >= {k.group[c], k.group[start]}: continue
            if k.pair(start, c).status == 'new' and not _any_kind(k, start) & _any_kind(k, c): chains.append((bridge, c))
    methods = _methods(k, start)
    if not chains: return None
    weight = [(_strength(k.pair(start, b)) * _strength(k.pair(b, c))) ** 2 for b, c in chains]
    bridge, c = rnd.choices(chains, weight)[0]; method = rnd.choice(sorted(methods)) if methods else 'no heat'
    n = k.names; because = []
    for a, b in ((start, bridge), (bridge, c)):
        p = k.pair(a, b); both = sorted(k.used_in[a] & k.used_in[b]); where = _where(k, a, b); proof = []
        if both: proof.append(f'in {p.recipes} of our recipes, by chance {p.expected:.1f}, for example "{k.titles[both[0]]}" (catalogue/{'' if both[0].startswith(('own/', 'public-domain/', 'boston/')) else 'recipes/'}{both[0]}.md)')
        if where: proof.append(f'most at home in {where} cooking')
        if p.flavorgraph: proof.append(f'FlavorGraph link {p.flavorgraph:.2f}, strong from {STRONG_LINK}')
        because.append(f'{n[a]} + {n[b]}: ' + '; '.join(proof))
    because.append(f'{n[start]} + {n[c]}: never together in our {len(k.recipes)} recipes, nor any kind of them, and no link in FlavorGraph. New for our data; someone may well have made it')
    if methods: because.append(f'{method}: named in {methods[method][0]} of the {methods[method][1]} recipes with {n[start]}, more than usual')
    raw = any(k.group[i] in MEAT_FISH for i in (start, bridge, c))
    return Idea(start, bridge, c, method, because, 'Has meat or fish: use the core temperatures in safety/README.md.' if raw else 'Not checked for allergies or food safety.')

def show(k, i):
    n = k.names; title = f'{n[i.start]} + {n[i.surprise]}, joined by {n[i.bridge]}. Method: {i.method}'
    return '\n'.join([title, '=' * len(title), *(f'  - {b}' for b in i.because), f'  ! {i.warning} This is an idea, not a tested recipe.'])
