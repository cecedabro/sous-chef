"""How much is it: "2 onions" -> 320 g. Only from a weight in the recipe, or from the weights in the food tables. Never guessed."""
import re
from dataclasses import dataclass
from .mixes import FRACTIONS, GRAMS

# How many decilitres. American cup and spoons, as in our open recipes.
VOLUME = {'cup': 2.366, 'tablespoon': .148, 'tbsp': .148, 'teaspoon': .0493, 'tsp': .0493, 'ml': .01, 'cl': .1, 'dl': 1, 'l': 10, 'liter': 10, 'litre': 10, 'pint': 4.73, 'quart': 9.46}
THINGS = {'clove': 'clove', 'slice': 'slice', 'stalk': 'stalk', 'fillet': 'fillet', 'leaf': 'leaf'}
NUMBER = r'(?:(\d+)\s+(\d)\s*/\s*(\d)|(\d+)\s*/\s*(\d+)|(\d+(?:[.,]\d+)?)?\s*([½¼¾⅓⅔⅛])|(\d+(?:[.,]\d+)?))'
RANGE = r'(?:\s*(?:-|–|to)\s*' + NUMBER.replace('(\\', '(?:\\').replace('([', '(?:[') + ')?'

@dataclass(frozen=True)
class Weight:
    grams: float
    because: str

def number(m):
    a, b, c, d, e, f, g, h = m.groups()[:8]
    if a: return int(a) + int(b) / (int(c) or 1)
    if d: return int(d) / (int(e) or 1)
    if g: return float((f or '0').replace(',', '.')) + FRACTIONS[g]
    return float(h.replace(',', '.'))

def grams(k, ingredient, line):
    """-> Weight, or None when we do not know. Of "2-3 onions" it takes the 2."""
    for m in re.finditer(NUMBER + RANGE + r'\s*-?\s*([a-zA-Z]+)\b', line):                    # a weight always wins: "4 fillets (24 ounces)"
        unit = m[9].lower(); unit = unit if unit in GRAMS else unit.rstrip('s')
        if unit not in GRAMS: continue
        packs = re.match(r'\s*' + NUMBER + r'(?=.*\b(?:cans?|tins?|packs?|packages?|packets?|bags?|jars?|boxe?s?|each)\b)', line) if m.start() else None
        if not packs or number(packs) == 1: return Weight(number(m) * GRAMS[unit], f'{number(m):g} {m[9]}, in the recipe')
        if re.match(r'\s*\S+\s*(?:x|×|\()', line) or 'each' in line: return Weight(number(packs) * number(m) * GRAMS[unit], f'{number(packs):g} times {number(m):g} {m[9]}, in the recipe')
        return None                                                                           # "2 cans (400 g)": each, or together?
    first = re.match(r'\s*' + NUMBER + RANGE + r'\s*([a-zA-Z]+)?', line)
    if not first: return None
    n, unit = number(first), (first[9] or '').lower(); unit = unit if unit in VOLUME else unit.rstrip('s')
    known = {u: (g, f'"{food}", {k.sources[source][0]}') for u, g, food, source in k.portions(ingredient)}
    if unit in VOLUME:
        if ingredient == 'water': return Weight(n * VOLUME[unit] * 100, f'{n:g} {first[9]} of water, 100 g per decilitre')
        if 'tablespoon' in known and 'decilitre' not in known and unit in ('tablespoon', 'tbsp', 'teaspoon', 'tsp'):
            g, food = known['tablespoon']; part = 1 if unit in ('tablespoon', 'tbsp') else 1/3
            return Weight(n * g * part, f'{n:g} {first[9]}; a tablespoon is {g:g} g ({food})')
        if 'decilitre' in known:
            g, food = known['decilitre']
            return Weight(n * VOLUME[unit] * g, f'{n:g} {first[9]}; a decilitre is {g:g} g ({food})')
        return None
    part = re.search(r'\b(cloves?|slices?|stalks?|fillets?|lea(?:f|ves)|wedges?|florets?|ribs?|halves|half|pieces?|segments?|strips?|cubes?|juiced|juice|zest|peel|rind)\b', re.split(r'[,(]', line)[0].lower())
    if part and unit not in VOLUME:                                                           # "3 garlic cloves" are not three bulbs
        unit = part[1] if part[1] in THINGS else 'leaf' if part[1] == 'leaves' else part[1].rstrip('s')
        if THINGS.get(unit) not in known: return None
        g, food = known[THINGS[unit]]; return Weight(n * g, f'{n:g} {part[1]}; one is {g:g} g ({food})')
    if unit in ('can', 'tin') and (tin := known.get('can drained') or known.get('can')):
        g, food = tin; return Weight(n * g, f'{n:g} {first[9]}; one is {g:g} g ({food})')
    if 'piece' not in known and 'piece medium' in known: known['piece'] = known['piece medium']
    if 'piece' in known and not re.match(r'(?:can|tin|pack|package|packet|bag|box|jar|bottle|bunch|handful|head|stick|pinch|dash|sprig|piece|inch|cm|strip|cube|part|drop|glass|bowl|scoop|block|sheet|bulb|knob|spoon|ladle|envelope|container|carton)', unit):
        g, food = known['piece']; return Weight(n * g, f'{n:g} of about {g:g} g ({food})')
    return None

def state_of(line):
    """"2 cans of chickpeas" are not dry chickpeas: that differs a factor three. None = as the recipe says nothing about it."""
    if re.search(r'(?i)\b(?:cans?|tins?|canned|tinned|drained)\b', line): return 'tinned'
    if re.search(r'(?i)(?<!pre-)\b(?:cooked|leftover|boiled)\b', line): return 'cooked'
    return 'dried' if re.search(r'(?i)\bdr(?:y|ied)\b', line) else None


def profile(k, ingredient, state=None):
    """The nutrition of this food in this state. Tinned and cooked may stand in for each other; a borrowed profile only when there is nothing else."""
    for s in {'tinned': ('tinned', 'cooked'), 'cooked': ('cooked', 'tinned'), 'dried': ('dried',)}.get(state, ()):
        n = k.nutrition(ingredient, s)
        if n and not n.note.startswith('borrowed'): return n
    return k.nutrition(ingredient)


def when_cooked(k, ingredient, state=None):
    """How many grams one gram of this becomes in the pan: dry lentils drink water. From the water in both profiles; the dry part stays the same."""
    now, cooked = profile(k, ingredient, state), k.nutrition(ingredient, 'cooked')
    if not now or not cooked or now.state in ('cooked', 'tinned') or 'water' not in now.values or 'water' not in cooked.values: return 1
    return max(1, (100 - now.values['water'][1]) / (100 - cooked.values['water'][1]))


def nutrition(k, weighed):
    """[(ingredient, grams)] or [(ingredient, grams, state)] -> {nutrient: (name, amount, unit, how many of them we know it for)}. A missing value is not zero, so the count matters."""
    out = {}
    for i, g, *state in weighed:
        n = profile(k, i, *state)
        for x, (name, v, unit, how) in (n.values if n else {}).items():
            a, c = out.get(x, (name, 0, unit, 0))[1::2]
            out[x] = (name, a + (0 if how == 'below' else v) * g / 100, unit, c + 1)               # "less than 2" adds nothing: the sum is "at least"
    return out
