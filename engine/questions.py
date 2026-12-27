"""The questions of the salmon evening (docs/06-engine.md, section 7). Every answer has its reasons."""
import math

from .knowledge import STRONG_LINK
from .recipe import Finding

SURE = 6.6                              # evidence() above this is chance in fewer than 1 of 100 cases


def what_is(k, safety, ingredient):
    """1. Is salmon a fish, and what follows from that?"""
    line = [k.names[i] for i in k.family(ingredient)]
    out = [Finding('ok', ' → '.join(line), ('ingredient list, data/ingredients.txt',))]
    got = safety.core_temperature(ingredient)
    if got: out.append(Finding('ok', f'heat it to {got[0]} °C in the middle', (*safety.why(ingredient, got[1]), *safety.cite(got[1]))))
    for r in safety.find('vulnerable', ingredient): out.append(Finding('ok', r.get('text') or f"pregnant, very young, old or ill: not {r['avoid']}", (*safety.why(ingredient, r), *safety.cite(r))))
    for a, level in k.allergens(ingredient): out.append(Finding('ok', f"allergen: {level.replace('_', ' ')} {a}", ('Open Food Facts, made by volunteers, says so too; still an unchecked draft' if a in k.confirmed(ingredient) else 'only our own unchecked draft',)))
    return out

def missing(k, recipe, at_home):
    """3. What am I missing, and is it essential?"""
    out, hero = [], main_ingredient(k, recipe)
    for i in recipe.ingredients:
        have = [h for h in at_home if i in k.family(h)]             # cheddar counts as cheese, not the other way round
        if have or i == 'water': continue
        if i == hero or k.names[i].split()[0].lower() in recipe.title.lower():
            out.append(Finding('problem', f'{k.names[i]}: missing, and essential', ('it is in the name of the dish, or it is what the dish is about',))); continue
        others = k.used_in.get(hero, set()) - {recipe.source}; n = len(others & k.used_in.get(i, set()))
        out.append(Finding('advice', f'{k.names[i]}: missing, probably not essential', (f'not in the name of the dish; {n} of {len(others)} other recipes with {k.names[hero]} use it',)))
    return out

def main_ingredient(k, recipe):
    """What the dish is about: the first meat or fish, else the heaviest ingredient, else the first."""
    animal = [i for i in recipe.ingredients if k.group[i] in ('meat', 'fish')]
    heavy = sorted(((u.grams, i) for i in recipe.ingredients for _, u in recipe.uses_of(i) if u.grams), reverse=True)
    return (animal or [i for _, i in heavy] or recipe.ingredients)[0]

def evidence(p, uses_a, uses_b, recipes):
    """How sure are we that two things are together more often than by chance? The log-likelihood ratio (Dunning, 1993).

    "Four times as often as by chance" says little when it is 3 recipes, and a lot when it is 60. This number knows the difference.
    """
    both, only_a, only_b = p.recipes, uses_a - p.recipes, uses_b - p.recipes
    seen = (both, only_a, only_b, recipes - uses_a - only_b)
    chance = (uses_a * uses_b, uses_a * (recipes - uses_b), (recipes - uses_a) * uses_b, (recipes - uses_a) * (recipes - uses_b))
    return 2 * sum(n * math.log(n * recipes / c) for n, c in zip(seen, chance) if n and c)


def goes_with(k, ingredient, n=10):
    """8. What goes with salmon, and what is the proof? The best proof first: our own recipes, FlavorGraph, or both. Then what only FlavorGraph shows."""
    ours, theirs = [], []
    for b in k.names.keys() - k.basics - {ingredient}:
        p = k.pair(ingredient, b)
        if k.related(ingredient, b):
            continue
        strong = (p.flavorgraph or 0) >= STRONG_LINK
        if p.recipes >= 3 and p.recipes > 1.2 * p.expected:
            proof = evidence(p, len(k.used_in[ingredient]), len(k.used_in[b]), len(k.recipes))
            if proof >= SURE or strong:
                ours.append((proof * (2 if strong else 1), b, p))
        elif strong:
            theirs.append((p.flavorgraph, b, p))
    out = []
    for _, b, p in sorted(ours, key=lambda x: (-x[0], x[1]))[:n]:
        because = [f'{p.recipes} of our {len(k.used_in[ingredient])} recipes with {k.names[ingredient]} have it, {p.recipes / p.expected:.1f} times as often as by chance']
        if (p.flavorgraph or 0) >= STRONG_LINK:
            because.append(f'also a strong pair in FlavorGraph, from about a million recipes ({p.flavorgraph:.2f})')
        out.append(Finding('ok', k.names[b], tuple(because)))
    for score, b, p in sorted(theirs, key=lambda x: (-x[0], x[1]))[:n]:
        out.append(Finding('ok', k.names[b], (f'a strong pair in FlavorGraph, from about a million recipes ({score:.2f}); ' + (f'in {p.recipes} of our own recipes' if p.recipes else 'not in our own recipes'),)))
    return out


def at_the_same_time(recipe):
    """9. What can I do while something else is on the heat?"""
    out = []
    for s in recipe.steps.values():
        if recipe.heat[s.id] == 'none': continue
        free = [o.id for o in recipe.steps.values() if o.id not in recipe.before(s.id) and s.id not in recipe.before(o.id)]
        if free: out.append(Finding('ok', f"during \"{s.id}\"{f' ({s.minutes:g} minutes)' if s.minutes else ''}: {', '.join(free)}", ('these steps do not need each other',)))
    return out or [Finding('ok', 'nothing: every step needs the one before it', ('followed the steps back to their ingredients',))]
