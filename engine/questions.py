"""The questions of the salmon evening (docs/06-engine.md, section 7). Every answer has its reasons."""
from .knowledge import STRONG_LINK
from .recipe import Finding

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

def goes_with(k, ingredient, n=10):
    """8. What goes with salmon, and what is the proof? First what our own recipes show, then what only FlavorGraph shows."""
    ours, theirs = [], []
    for b in k.names.keys() - k.basics - {ingredient}:
        p = k.pair(ingredient, b)
        if k.related(ingredient, b): continue
        if p.recipes >= 3 and p.recipes > 1.5 * p.expected: ours.append((p.recipes / p.expected, b, p))
        elif (p.flavorgraph or 0) >= STRONG_LINK: theirs.append((p.flavorgraph, b, p))
    out = []
    for ratio, b, p in sorted(ours, reverse=True)[:n]:
        because = [f'{p.recipes} of our {len(k.used_in[ingredient])} recipes with {k.names[ingredient]} have it, {ratio:.1f} times as often as by chance']
        if (p.flavorgraph or 0) >= STRONG_LINK: because.append(f'also a strong pair in FlavorGraph, from about a million recipes ({p.flavorgraph:.2f})')
        out.append(Finding('ok', k.names[b], tuple(because)))
    for score, b, p in sorted(theirs, reverse=True)[:n]:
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
