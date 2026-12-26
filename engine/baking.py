"""Bread: the dough in baker's percentages, and when to start.

Flour is 100%, everything else is a share of the flour by weight. Water also hides in milk, eggs and butter; how much comes from the nutrition tables.
"""
from dataclasses import dataclass

FLOURS = {'flour', 'whole-wheat-flour', 'spelt-flour', 'rye-flour', 'semolina'}
WET = {'dairy and egg', 'drink and liquid'}

@dataclass(frozen=True)
class Dough:
    flour: float            # grams
    percent: dict           # ingredient -> % of the flour
    water: float            # % plain water
    all_water: float        # % water, also what is in milk, egg, butter and honey
    missing: tuple          # ingredients without a weight: the numbers are too low if one of these is wet
    because: tuple

@dataclass(frozen=True)
class Moment:
    step: str
    start: float            # minutes after you begin
    end: float
    longest: float          # the end if everything takes as long as the recipe allows
    hands: bool             # do you have to be there?

def is_flour(k, i): return bool(FLOURS & set(k.family(i)))

def dough(k, recipe):
    """None when there is no weighed flour in it."""
    grams, missing = {}, []
    for i in recipe.ingredients:
        for _, u in recipe.uses_of(i):
            if u.grams is None:
                if i not in missing: missing.append(i)
            else: grams[i] = grams.get(i, 0) + u.grams
    flour = sum(g for i, g in grams.items() if is_flour(k, i))
    if not flour: return None
    hidden, because = 0, []
    for i, g in grams.items():
        if is_flour(k, i) or i == 'water': continue
        n = k.nutrition(i); w = n and n.values.get('water')
        if not w: continue
        hidden += g * w[1] / 100
        if g * w[1] / 100 > flour / 100: because.append(f'{k.names[i]}: {w[1]:g}% water ("{n.food}", {k.sources[n.source][0]})')
    pct = lambda g: 100 * g / flour
    return Dough(flour, {i: pct(g) for i, g in grams.items()}, pct(grams.get('water', 0)), pct(grams.get('water', 0) + hidden), tuple(missing), (f'{flour:g} g flour is 100%', *because))

def plan(recipe):
    """Every step with its start and end, as early as possible. -> (moments, steps without a time). A step waits for the steps it uses."""
    out, unknown = {}, []
    for s in recipe.steps.values():                     # steps are in order: a step only uses earlier ones
        before = [out[u.item] for u in s.uses if u.item in recipe.steps]
        start, late = max((m.end for m in before), default=0), max((m.longest for m in before), default=0)
        if s.minutes is None: unknown.append(s.id)
        out[s.id] = Moment(s.id, start, start + (s.minutes or 0), late + (s.minutes_to or s.minutes or 0), s.method not in ('rest', 'chill', 'marinate', 'soak') and not (recipe.heat[s.id] != 'none' and (s.minutes or 0) >= 10))
    return list(out.values()), unknown
