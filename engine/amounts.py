"""How much is it: "2 onions" -> 320 g. Only from a weight in the recipe, or from the weights in the food tables. Never guessed."""
import collections
import functools
import re
from dataclasses import dataclass
from . import dutch
from .mixes import FRACTIONS, GRAMS

# How many decilitres. American cup and spoons, as in our open recipes.
VOLUME = {'cup': 2.366, 'tablespoon': .148, 'tbsp': .148, 'teaspoon': .0493, 'tsp': .0493, 'ml': .01, 'cl': .1, 'dl': 1, 'l': 10, 'liter': 10, 'ltr': 10, 'litre': 10, 'pint': 4.73, 'pt': 4.73, 'quart': 9.46, 'qt': 9.46, 'deciliter': 1, 'decilitre': 1}
ONES = ('stick', 'head', 'cube', 'sprig')                       # "1 stick of butter": only where a table weighs one
THINGS = {'clove': 'clove', 'slice': 'slice', 'stalk': 'stalk', 'fillet': 'fillet', 'leaf': 'leaf'}
NUMBER = r'(?:(\d+)\s+(\d)\s*/\s*(\d)|(\d+)\s*/\s*(\d+)|(\d+(?:[.,]\d+)?)?\s*([½¼¾⅓⅔⅛])|(\d+(?:[.,]\d+)?))'
RANGE = r'(?:\s*(?:-|–|to)\s*' + NUMBER.replace('(\\', '(?:\\').replace('([', '(?:[') + ')?'

@dataclass(frozen=True)
class Weight:
    grams: float
    because: str

def number(m):
    """The number in a match of NUMBER: "1 1/2", "1/2", "1½", or 1.5"""
    whole, over, under, half, of, before, sign, plain = m.groups()[:8]
    if whole: return int(whole) + int(over) / (int(under) or 1)
    if half: return int(half) / (int(of) or 1)
    if sign: return float((before or '0').replace(',', '.')) + FRACTIONS[sign]
    return float(plain.replace(',', '.'))


def tidy(line):
    """The same number in one way of writing: "1,000 g" -> "1000 g", "1-1/2 cups" -> "1 1/2 cups", "2 dozen eggs" -> 24 eggs"""
    line = re.sub(r'(?i)^\s*(?:at least|up to|about|approximately)\s+(?=[\d½¼¾⅓⅔⅛])', '', line)
    line = re.sub(r'(?i)(?<=\s)metric (?=cup|tablespoon|teaspoon|tbsp|tsp)', '', line)
    line = re.sub(r'(?<![\d.,])([1-9]\d{0,2}),(\d{3})(?![\d,])', r'\1\2', line)
    line = re.sub(r'(?<!\d)(\d+)-(\d/\d)', r'\1 \2', line)
    return re.sub(r'(?i)^\s*(\d+|a|one|half a)? ?dozen\b', lambda m: str({'a': 12, 'one': 12, 'half a': 6, '': 12}.get((m[1] or '').lower()) or int(m[1]) * 12), line)


PACKS = r'(?=.*\b(?:cans?|tins?|packs?|packages?|packets?|bags?|jars?|boxe?s?|each|elk|per stuk)\b)'
MOST = 50                                                     # "400 kipfilet" is 400 g that lost its g, not 400 pieces
OWN_SIZE = {'pearl-onion', 'baby-potato'}                                    # weighs nothing like the onion it is a kind of
CUT = r'chopped|sliced|diced|grated|shredded|crumbled|mashed|ground|cubes|halves|packed'
PART = r'\b(cloves?|slices?|stalks?|fillets?|lea(?:f|ves)|wedges?|florets?|ribs?|halves|half|pieces?|segments?|strips?|cubes?|juiced|juice|zest|peel|rind)\b'
NOT_ONE = re.compile(r'(?:punnet|portion|serving|bundle|slab|rack|volume|square|chunk|round|squirt|grind|sprinkle|couple|teacup|shot|tuber|link|rasher|can|tin|pack|package|packet|bag|box|jar|bottle|bunch|handful|head|stick|pinch|dash|sprig|piece|inch|cm|strip|cube|part|drop|glass|bowl|scoop|block|sheet|bulb|knob|spoon|ladle|envelope|container|carton|cup)')
EACH_PERSON = re.compile(r'(?i)\b(?:per person|per persoon|for each person|p\.p\.)')
SOME_OF_EACH = re.compile(r'(?i)[\W\d½¼¾]*(?:ea\.?|each)\b.*,.*\band\b')       # "2 each chicken thighs, legs, and breasts": we would count only the thighs
SIZES = ('small', 'medium', 'large')
BIRDS = {'chicken', 'turkey', 'duck', 'goose'}
PARTS = r'(?i)\b(?:breasts?|thighs?|legs?|wings?|drumsticks?|borst\w*|dij\w*|poten|bouten|vleugels?)\b'
DUTCH_CAN = re.compile(r'(?i)\bblik')
IN_WATER = {'corn', 'pea', 'mushroom', 'cherry', 'olive', 'black-olive', 'green-olive', 'pineapple', 'canned-pineapple'}
ONE_CAN = re.compile(r'(?i)^\W*(?:1|one|een)?\s*(?:can|tin|blik|blikje)\b')
UNSURE = object()                                              # "2 cans (400 g)": each, or together?


def grams(k, ingredient, line):
    """-> Weight, or None when we do not know. Of "2-3 onions" it takes the 2. A weight in the recipe always wins."""
    written, line = line, dutch.amount(tidy(line))
    if EACH_PERSON.search(re.sub(r'\([^)]*\)', '', line)): return None                                     # "2 potatoes per person": for how many people?
    said = said_weight(line)
    if said: return None if said is UNSURE else said
    if ingredient == 'bacon':
        line = re.sub(r'(?i)\bstrip(s?)\b', r'slice\1', line)
    if ingredient in BIRDS and re.search(PARTS, line): return None               # a chicken breast does not weigh a chicken
    if ingredient.startswith('chicken') and SOME_OF_EACH.match(line) or ingredient == 'pork-chop' and re.search(r'(?i)\bthin\b', line): return None
    first = re.match(r'\s*' + NUMBER + RANGE + r'\s*([a-zA-Z]+)?', line)
    if not first: return None
    n, word = number(first), first[9] or ''
    known = {u: (g, f'"{food}", {k.sources[source][0]}') for u, g, food, source in k.portions(ingredient)}
    if ingredient == 'bacon' and state_of(line) == 'cooked':                    # a slice gets much lighter in the pan
        known = {'slice': known['slice cooked']} if 'slice cooked' in known else {}
    unit = word.lower() if word.lower() in VOLUME else word.lower().rstrip('s')
    if unit in VOLUME: return by_volume(ingredient, n, word, unit, known, line)
    if unit in ONES and unit in known: return times(n, word, known[unit])
    if 'cube' in known and re.search(r'(?i)\bcubes?\b', line): return times(n, 'cubes', known['cube'])               # "2 chicken stock cubes"
    if 'can small' in known and re.match(r'(?i)[\W\d]*\(?small\)? (?:can|tin)s?\b', line): return times(n, 'small can', known['can small'])
    if 'package' in known and unit in ('package', 'packet', 'pack', 'box', 'boxe'): return times(n, word, known['package'])
    if ingredient == 'chicken-breast' and 'piece' in known and re.search(r'(?i)\bbreast hal(?:f|ves)\b', line):
        return Weight(n * known['piece'][0] / 2, f'{n:g} halves of a breast of {known["piece"][0]:g} g ({known["piece"][1]})')
    if unit in ('can', 'tin'): return times(n, word, known.get('can drained') or known.get('can') or can_size(k, ingredient, written))
    part = re.search(PART, re.split(r'[,(]', line)[0].lower())
    if part: return by_part(n, part[1], known)
    named = next((u for u in known if u.startswith('piece ') and u[6:] not in SIZES and re.search(rf'(?i)\b{re.escape(u[6:])}\b', line)), None)          # "1 top sirloin steak"
    if named: return None if state_of(line) == 'cooked' or n >= MOST else times(n, named[6:], known[named])
    return None if NOT_ONE.match(unit) or n >= MOST or ingredient in OWN_SIZE else by_piece(n, unit, known)



@functools.lru_cache(maxsize=1)
def can_sizes(k):
    """{(language, ingredient): [grams]}: how big a can is, in the recipes that say it, such as "1 can (14 oz) black beans" """
    out = collections.defaultdict(list)
    for text, i in k.plain_lines():
        if ONE_CAN.match(text) and (said := said_weight(dutch.amount(tidy(text)))) and said is not UNSURE:
            out['nl' if DUTCH_CAN.search(text) else 'en', i].append(said.grams)
    return out


def can_size(k, ingredient, line=''):
    """-> (grams, why) or None. The middle one of at least three, or two that say about the same. Dutch cans apart: ours of tomato paste is 70 g, theirs 170 g.

    Not for beans, fish and other things in water: the can weighs more than what you eat.
    """
    if k.group[ingredient] in ('plant protein and pulse', 'fish') or ingredient in IN_WATER or re.search(r'(?i)\bdrained|uitgelekt', line):
        return None
    some = sorted(can_sizes(k).get(('nl' if DUTCH_CAN.search(line) else 'en', ingredient), ()))
    if len(some) < 2 or len(some) == 2 and some[1] > some[0] * 1.15:
        return None
    return some[(len(some) - 1) // 2], f'the usual can of {k.names[ingredient]} in {len(some)} of our recipes'


def times(n, word, one):
    """n of something that weighs `one` = (grams, food)"""
    return Weight(n * one[0], f'{n:g} {word}; one is {one[0]:g} g ({one[1]})') if one else None


def said_weight(line):
    """"4 fillets (24 ounces)", "3 (400 g) tins" -> the weight that stands there. None = no weight in it."""
    for m in re.finditer(NUMBER + RANGE + r'\s*-?\s*([a-zA-Z]+)\b', line):
        unit = m[9].lower() if m[9].lower() in GRAMS else m[9].lower().rstrip('s')
        if unit not in GRAMS: continue
        n = number(m)
        packs = (re.match(r'\s*' + NUMBER + PACKS, line) or re.match(r'\s*' + NUMBER + r'\s*(?:x|×|maal)\s', line)) if m.start() else None
        if packs and number(packs) != 1:
            each = re.match(r'\s*\S+\s*(?:x|×|\()', line) or re.match(r'\s*' + NUMBER + r'\s*maal\b', line) or re.search(r'\b(?:each|elk|per stuk)\b', line)
            return Weight(number(packs) * n * GRAMS[unit], f'{number(packs):g} times {n:g} {m[9]}, in the recipe') if each else UNSURE
        more = re.match(r'\s*' + NUMBER + r'\s*(?:oz|ounces?)\b', line[m.end():]) if unit in ('lb', 'pound') else None                 # 1 lb 4 oz
        extra = number(more) * GRAMS['oz'] if more else 0
        return Weight(n * GRAMS[unit] + extra, f'{n:g} {m[9]}{more[0] if more else ""}, in the recipe')
    return None


def by_volume(ingredient, n, word, unit, known, line):
    """Cups and spoons, with what a decilitre or a spoon of this food weighs. Chopped onion weighs another amount than whole."""
    if ingredient == 'water': return Weight(n * VOLUME[unit] * 100, f'{n:g} {word} of water, 100 g per decilitre')
    if 'teaspoon' in known and unit in ('teaspoon', 'tsp'): return times(n, word, known['teaspoon'])
    if 'tablespoon' in known and 'decilitre' not in known and unit in ('tablespoon', 'tbsp', 'teaspoon', 'tsp'):
        g, food = known['tablespoon']
        return Weight(n * g * (1 if unit in ('tablespoon', 'tbsp') else 1/3), f'{n:g} {word}; a tablespoon is {g:g} g ({food})')
    if 'teaspoon' in known and 'decilitre' not in known and unit in ('tablespoon', 'tbsp'):
        g, food = known['teaspoon']
        return Weight(n * 3 * g, f'{n:g} {word}; three teaspoons of {g:g} g ({food})')
    cut = re.search(rf'(?i)\b({CUT})\b', line)
    measure = next((u for u in (state_of(line) == 'cooked' and 'decilitre cooked', cut and f'decilitre {cut[1].lower()}', 'decilitre') if u in known), None)
    if not measure: return None
    g, food = known[measure]
    return Weight(n * VOLUME[unit] * g, f'{n:g} {word}; a {measure} is {g:g} g ({food})')


def by_part(n, word, known):
    """"3 garlic cloves" are not three bulbs, and "2 lemons, juiced" are two lemons"""
    thing = THINGS.get('leaf' if word == 'leaves' else word if word in THINGS else word.rstrip('s'))
    return times(n, word, known.get(thing))


def by_piece(n, word, known):
    """"4 potatoes", "1 small onion". A size that the table does not have: the ordinary one."""
    size = f'piece {word}' if word in SIZES else 'piece'
    one = known.get(size) or known.get('piece') or known.get('piece medium')
    return Weight(n * one[0], f'{n:g} of about {one[0]:g} g ({one[1]})') if one else None


def state_of(line):
    """"2 cans of chickpeas" are not dry chickpeas: that differs a factor three. None = as the recipe says nothing about it."""
    if re.search(r'(?i)\b(?:cans?|tins?|canned|tinned|drained|blik(?:jes?)?|potjes?|uitgelekte?)\b', line): return 'tinned'
    if re.search(r'(?i)(?<!pre-)\b(?:cooked|leftover|boiled|gekookte?)\b', line): return 'cooked'
    line = re.sub(r'(?i)\b(?:washed|rinsed|cleaned|drained|patted)\b[\s,]*(?:and |then )?(?:\w+ )?(?:dried|dry)\b', '', line)                     # parsley that you washed and dried is fresh
    return 'dried' if re.search(r'(?i)\b(?:dry|dried|gedroogde?|droge)\b', line) else None


def profile(k, ingredient, state=None):
    """The nutrition of this food in this state. Tinned and cooked may stand in for each other; a borrowed profile only when there is nothing else."""
    for s in {'tinned': ('tinned', 'cooked'), 'cooked': ('cooked', 'tinned'), 'dried': ('dried',)}.get(state, ()):
        n = k.nutrition(ingredient, s)
        if n and not n.note.startswith('borrowed'): return n
    return k.nutrition(ingredient)


def when_cooked(k, ingredient, state=None):
    """How many grams one gram of this becomes in the pan: dry lentils drink water, and the dry part stays the same.

    From the water before and after, both from the same food table. More tables: the middle one. No table has both: 1.
    """
    now = profile(k, ingredient, state)
    if not now or now.state in ('cooked', 'tinned'): return 1
    grows = []
    for states in k.water(ingredient).values():
        dry = next((states[s] for s in dict.fromkeys((now.state, 'dried', 'raw', 'as-sold')) if s in states), None)
        if dry is not None and 'cooked' in states: grows.append((100 - dry) / (100 - states['cooked']))
    return max(1, sorted(grows)[len(grows) // 2]) if grows else 1


def nutrition(k, weighed, left=None):
    """[(ingredient, grams)] or [(ingredient, grams, state)] -> {nutrient: (name, amount, unit, how many of them we know it for)}. A missing value is not zero, so the count matters.

    left: (how many-th food, its profile, nutrient) -> the share that is still there after cooking. None: everything
    """
    out = {}
    for at, (i, g, *state) in enumerate(weighed):
        n = profile(k, i, *state)
        for x, (name, v, unit, how) in (n.values if n else {}).items():
            a, c = out.get(x, (name, 0, unit, 0))[1::2]
            out[x] = (name, a + (0 if how == 'below' else v) * g / 100 * (left(at, n, x) if left else 1), unit, c + 1)               # "less than 2" adds nothing: the sum is "at least"
    return out
