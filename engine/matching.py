"""Names of ingredients: read the list, and find the ingredient in a line of text."""
import collections, re, sys, unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LIST = ROOT/'data/ingredients.txt'

# Words that say how much, how big or how prepared, but not WHICH food. Leaving one out never changes the food.
SKIP = set('''cup c tablespoon tbsp tbs tb teaspoon tsp ounce oz fl fluid pound lb gram gramme g gm kg kilogram kilo mg ml milliliter
 millilitre l liter litre dl cl cm mm inch in pinch dash ea each slice can tin jar package pkg pack packet sachet bunch stick
 head piece pc quart qt pint pt gallon handful drop bottle bag box part knob scoop size sized strip ear block tub
 carton container envelope sheet ball glass bowl spoon spoonful dessertspoon container loaf fillet wedge lump
 large medium small whole fresh freshly dried dry frozen canned tinned chopped finely thinly coarsely roughly sliced slice diced minced
 grated shredded crushed peeled cooked uncooked raw ripe of a an about to x and plus some few approximately approx heaping heaped level
 hot cold warm boiling lukewarm good quality extra very big long short thick thin medium-sized cut into bite cubed halved quartered
 seeded deseeded pitted cored washed rinsed drained trimmed packed sifted softened melted beaten toasted roasted ground powdered
 squeezed organic unpeeled boneless skinless boned skinned lean unsalted salted sweetened unsweetened plain mild sharp optional the your
 more less as needed for garnish serving taste with your favorite favourite prepared store bought homemade leftover standard
 reduced low sodium free instant smooth crumbled pure natural mixed assorted generous scant several one two three four five six
 half quarter dozen torn separated divided room temperature chilled young tender firm soft blanched steamed boiled lightly well full
 stale julienned shelled unbaked metric regular desired crusty pasteurized pasteurised seedless punnet rasher portion serving couple sprinkle grind refrigerated loosely tightly thumb broken
 cleaned bundle snipped squirt teacup shaved deveined link mini overripe unripe wide any various edible tbl stewing imperial deciliter decilitre cool volume least amount fine coarse coarsely square chunk
 pureed mashed waxy starchy live pre rack slab tuber active refined stoned loose round quick valencian heinz
 lbs sprig stalk branch blade splash firmly jumbo average overly day old additional little few bulb light strained unsprayed unbleached bleached leaf leave filet wild'''.split())
# These turn a food into another food. If one is left over, the match is not sure.
CUT = re.compile(r'[,;:]| for | to taste| as (?:needed|required)| - | – |\bsuch as\b|\bcut (?:into|in)\b|\bpreferably\b|\bi\.e\.|\be\.g\.')

def fold(s):
    s = unicodedata.normalize('NFKD', s.lower().replace('ß', 'ss').replace('đ', 'd'))
    return ''.join(c for c in s if not unicodedata.combining(c))
KEEP_S = {'hummus', 'asparagus', 'couscous', 'molasses', 'citrus', 'bitters', 'swiss', 'brussels', 'schnapps', 'haas', 'is', 'as', 'gas', 'us', 'octopus', 'anis', 'cos', 'cassis'}
def singular(w):
    if w in ('chilies', 'chillies', 'chiles', 'chilis', 'chillis'): return {'chilies': 'chili', 'chillies': 'chilli', 'chiles': 'chile', 'chilis': 'chili', 'chillis': 'chilli'}[w]
    if len(w) < 4 or w in KEEP_S or w.endswith(('ss', 'us', 'is')): return w
    if w.endswith('ies') and len(w) > 4 and w not in ('cookies', 'brownies'): return w[:-3] + 'y'
    if w.endswith('leaves'): return w[:-3] + 'f'
    if w in ('loaves', 'halves'): return w[:-3] + 'f'
    if w.endswith(('oes', 'ches', 'shes', 'xes', 'sses')) and w not in ('quiches',): return w[:-2]
    if w.endswith('s'): return w[:-1]
    return w
DOUBLE_ZERO = re.compile(r'(?<![\d.,])(?:tipo |type )?00[ -]?(?=(?:flour|bloem)\b)')          # numbers are left out below, but "00 flour" is another flour than "flour"
def words(s): return [singular(w) for w in re.findall(r"[a-z]+(?:'[a-z]+)?", DOUBLE_ZERO.sub('tipo ', fold(s)).replace('’', "'").replace('-', ' '))]
def key(s): return ' '.join(words(s))
def slug(s): return re.sub(r'[^a-z0-9]+', '-', fold(s)).strip('-')

STORAGE = ('staple', 'fresh', 'fridge', 'freezer', 'drink')
ALLERGENS = ('gluten', 'crustacean', 'egg', 'fish', 'peanut', 'soy', 'milk', 'nut', 'celery', 'mustard', 'sesame', 'sulphite', 'lupin', 'mollusc')

def load_list():
    ing, alias, rel, allerg, seen = [], {}, [], [], {}
    grp = storage = None; errors = []
    for n, line in enumerate(LIST.read_text(encoding='utf-8').splitlines(), 1):
        line = line.strip()
        if not line or line.startswith('//'): continue
        if line.startswith('#'):
            grp, storage = [x.strip() for x in line[1:].split('|')]; continue
        head, *rest = [x.strip() for x in line.split(';')]
        if len(both := [x.strip() for x in head.split(' = ')]) != 2 or not all(both):
            errors.append(f'line {n}: write "English name = Dutch name": {line[:60]}'); continue
        en, nl = both
        if len(rest) > 2: errors.append(f'line {n}: more than two ";" in {en}')
        if rest and re.search(r'[<~!?]', rest[0]): errors.append(f'line {n}: {en} has a < ~ ! or ? between the names. Those belong after the second ";"')
        if storage not in STORAGE: errors.append(f'line {n}: "{storage}" is not a way to keep food. Use one of: {", ".join(STORAGE)}')
        i = slug(en)
        if i in seen: errors.append(f'line {n}: {en} is already on line {seen[i]}')
        seen[i] = n
        ing.append((i, en, nl, grp, storage))
        names = [(en, 'en'), (nl, 'nl')]
        for a in (rest[0].split(',') if rest else []):
            a = a.strip()
            if a: names.append((a[3:], 'nl') if a.startswith('nl:') else (a, 'en'))
        for a, lang in names:
            k = (key(a), lang)
            if alias.get(k, i) != i: errors.append(f'line {n}: "{a}" ({lang}) is used by {alias[k]} and {i}')
            alias.setdefault(k, i)
        for m in re.finditer(r'([<~!?])([^<~!?]+)', rest[1] if len(rest) > 1 else ''):
            op, val = m[1], m[2].strip()
            if op in '<~': rel.append((i, slug(val), {'<': 'kind_of', '~': 'made_from'}[op], n))
            elif val not in ALLERGENS: errors.append(f'line {n}: "{val}" is not one of the 14 allergens: {", ".join(ALLERGENS)}')
            else: allerg.append((i, val, {'!': 'contains', '?': 'may_contain'}[op]))
    ids = {x[0] for x in ing}
    errors += [f'line {n}: {f} points to {t}, which does not exist' for f, t, _, n in rel if t not in ids]
    up = collections.defaultdict(list)
    for f, t, ty, _ in rel:
        if ty == 'kind_of': up[f].append(t)
    for i in ids:
        path, todo = set(), list(up[i])
        while todo:
            p = todo.pop()
            if p == i: errors.append(f'{i} is a kind of itself'); break
            if p not in path: path.add(p); todo += up[p]
    if errors: sys.exit('data/ingredients.txt\n' + '\n'.join(errors))
    return ing, alias, [r[:3] for r in rel], allerg

class Matcher:
    """Finds the ingredient in a line. 'sure' only if every leftover word is harmless."""
    def __init__(s, alias): s.names = {n: i for (n, l), i in alias.items() if l == 'en'}; s.max = max(len(n.split()) for n in s.names)
    def one(s, text):
        w = words(text)
        if ' '.join(w) in s.names: return s.names[' '.join(w)], 'sure'
        best = None
        for size in range(min(s.max, len(w)), 0, -1):
            for at in range(len(w) - size, -1, -1):          # the last word is usually the food itself
                hit = s.names.get(' '.join(w[at:at + size]))
                if hit:
                    left = [x for x in w[:at] + w[at + size:] if x not in SKIP]
                    if not left: return hit, 'sure'
                    # "slab pork spareribs": the longest name wins, a tie goes to the last one
                    best = best or hit
        if best == 'black-pepper' and re.search(r'(?i)\bpeppers\b', text): best = 'chili-pepper'     # peppers are not pepper
        return (best, 'unsure') if best else (None, 'unknown')
    def line(s, text):
        t = re.sub(r'\([^)]*\)|\[[^\]]*\]', ' ', text)
        m = re.search(r'\b(juice|zest|rind|peel) (?:of|from)\b.*?\b(lemon|lime|orange|grapefruit)', t, re.I)
        if m: t = f'{m[2]} {m[1]}'
        t = re.sub(r'(?i)\b(?:low|non|reduced|full)[- ]?fat\b|\bfat[- ]free\b|\bor (?:more|less)\b|\bor (?:to taste|as needed)\b.*|\baccording to\b.*|\bsee (?:note|recipe).*', ' ', t)
        t = re.sub(r'(?i)\bbone[- ]in\b|\bfree[- ]range\b|\bcut[- ]up\b|\bhigh[- ]quality\b|^\s*up to\b|\bat least\b|\bsuitable for\b.*|\bking arthur\b|\b(?:a )?(?:little )?bit of\b', ' ', t)
        t = re.sub(r'(?i)\bskin[- ]on\b(?: one side)?|\bwith (?:the )?skin(?: on)?(?: one side)?\b|\bcent(?:er|re)[- ]cut\b', ' ', t)      # not "chicken skin"
        t = re.sub(r'(?i)\bcloves?\b(?=.*\bgarlic\b)|(?<=garlic) cloves?\b', ' ', t)
        parts = [p for p in CUT.split(re.sub(r'\d+[.,]\d+|\d+:\d+', ' ', t).strip(' ,;:-')) if words(p)]
        t = next((p for p in parts if s.one(p)[0] or not all(x in SKIP for x in words(p))), '')      # "boneless, skinless chicken breast"
        if not t: return [], 'unknown'
        raw, rest = ' , '.join(parts), parts[parts.index(t) + 1:]
        # "peanut, canola or corn oil", "chicken or vegetable broth": the last word belongs to every item
        m = re.search(r'(?i)(?:,|\bor\b|/).*?\b(oil|broth|stock|vinegar|flour|juice|leaves|tortillas?)\b', raw)
        if m and key(t + ' ' + m[1]) and s.one(t + ' ' + m[1])[1] == 'sure' and ' or ' not in t and not t.lower().endswith(m[1].lower()): t += ' ' + m[1]
        if re.search(r'(?i)\b(tsp|teaspoons?|pinch|dash|ground)\b.*\bred pepper\b(?! (?:flake|paste))', t): t = 'cayenne pepper'
        full = s.one(t)
        others = [o for o in rest if s.one(o)[1] == 'sure' and s.one(o)[0] != full[0]]          # "carrot, celery, etc."
        if others and full[0]: return list(dict.fromkeys([full[0]] + [s.one(o)[0] for o in others])), 'unsure'
        if full[1] == 'sure': return [full[0]], 'sure'
        parts = [p for p in re.split(r'\bor\b|/| and (?=\w)|\band/or\b|&|\+', t) if words(p) and not all(x in SKIP for x in words(p))]
        if len(parts) > 1:
            tail = parts[-1].split()[-1].strip('.').lower()
            if tail in ('oil', 'broth', 'stock', 'vinegar', 'flour', 'juice', 'leaves', 'tortilla', 'tortillas'):
                parts = [f'{p} {tail}' if not p.strip().lower().endswith(tail) and s.one(f'{p} {tail}')[1] == 'sure' else p for p in parts]
            got = [s.one(p) for p in parts]
            hits = list(dict.fromkeys(g[0] for g in got if g[0]))
            if hits: return hits, 'sure' if all(g[1] == 'sure' for g in got) else 'unsure'
        return ([full[0]] if full[0] else []), full[1]

def ingredient_lines(raw):
    """Drop table headings and sub-headings; from a table row keep the first cell with words in it."""
    for x in raw:
        if x.lstrip().startswith('|'):
            cells = [c.strip() for c in x.strip().strip('|').split('|')]
            if re.fullmatch(r'(?i)\W*(ingredients?|item|name|component|amount|quantity|count|volume|weight)\W*', cells[0]) or cells[0].startswith('**') or not re.search('[A-Za-z]', cells[0]): continue
            if re.match(r'(?i)(component|total|for |step)', cells[0]): continue
            x = cells[0]
        if not re.search('[A-Za-z]', x) or re.fullmatch(r'\W*[^0-9½¼¾⅓⅔]*:\W*', x): continue
        yield x.strip()
