"""Spice mixtures, marinades and flavour bases: what is in them, and in what proportion when the source gives amounts."""
import re
from . import dutch
from .matching import key, words

SPOONS = {'tsp': 1, 'teaspoon': 1, 'tbsp': 3, 'tablespoon': 3, 'cup': 48, 'pinch': 1/16, 'dash': 1/8, 'spoon': 3}       # in teaspoons
GRAMS = {'g': 1, 'gram': 1, 'gm': 1, 'kg': 1000, 'ounce': 28.35, 'oz': 28.35, 'lb': 453.6, 'pound': 453.6}
FRACTIONS = {'½': .5, '¼': .25, '¾': .75, '⅓': 1/3, '⅔': 2/3, '⅛': .125}
FLAVOUR = ('spice', 'herb', 'nut and seed', 'vegetable', 'fruit', 'sauce and condiment', 'oil and fat', 'wild plant')
ALSO = {'bonito-flakes', 'dried-shrimp', 'anchovy', 'shrimp-paste'}                       # fish that is there for its taste
# Too general to say what is in it ("seasoning", "herbs", "fat"), or itself a mixture, which an article mostly names to compare with.
NOT_A_PART = {'date', 'mixed-salad-greens', 'seasoned-salt', 'mixed-herbs', 'shortening', 'mixed-vegetables', 'mixed-fruit', 'mixed-nuts', 'curry-powder', 'garam-masala', 'chaat-masala', 'berbere', 'ras-el-hanout', 'za-atar', 'panch-phoron', 'five-spice-powder', 'mixed-spice',
              'pumpkin-pie-spice', 'old-bay-seasoning', 'cajun-seasoning', 'taco-seasoning', 'poultry-seasoning', 'barbecue-rub', 'italian-seasoning', 'bouquet-garni', 'pesto', 'gochujang', 'salsa', 'hot-sauce', 'chili-sauce', 'barbecue-sauce', 'ketchup', 'curry-paste', 'sambal'}
ENDS = r'(?m)^#+ (?:history|etymology|see also|name|names|origin|uses?|usage|commercial|in popular culture)\b.*$'

def amount(line):
    """'1½ tbsp cumin' -> ('spoons', 4.5). Grams between brackets count too. None = no amount we can compare."""
    line = re.sub(r'(\d)\s*(?:-|–|to)\s*\d+(?:[.,]\d+)?(?=\s*[a-zA-Z])', r'\1', dutch.amount(line))      # "1-2 theelepels": the 1
    number = r'(\d+(?:[.,]\d+)?)?\s*(\d/\d|[½¼¾⅓⅔⅛])?\s*'
    for table, kind in ((SPOONS, 'spoons'), (GRAMS, 'grams')):
        for m in re.finditer(number + r'([a-zA-Z]+)\b', line):
            unit = m[3].lower(); unit = unit if unit in table else unit.rstrip('s')
            if unit not in table or not (m[1] or m[2]): continue
            part = FRACTIONS.get(m[2]) or (int(m[2][0]) / int(m[2][2]) if m[2] and m[2][2] != '0' else 0)
            return kind, (float((m[1] or '0').replace(',', '.')) + part) * table[unit]
    return None

def shares(lines):
    """[(ingredient, text)] -> {ingredient: share of the whole}. Empty unless at least 80% of the lines can be compared in the same unit."""
    for kind in ('spoons', 'grams'):
        got = [(i, a[1]) for i, t in lines if (a := amount(t)) and a[0] == kind]
        if len(got) >= 3 and len(got) >= 0.8 * len(lines):
            total = sum(a for _, a in got); out = {}
            for i, a in got: out[i] = out.get(i, 0) + a / total
            return out
    return {}

def named_in(text, names, group):
    """Ingredients that an article names, in the order of the text.

    The opening says what is in it; later parts also name what you eat it with. So the opening counts when it names three or more, else all but history, name and use.
    """
    body = re.sub(r'^---.*?^---', '', text, flags=re.S | re.M); title = key(re.search(r'^# (.+)$', body, re.M)[1]); body = re.sub(r'^# .+$', '', body, count=1, flags=re.M)
    opening = _names(re.split(r'(?m)^#', body)[0], names, group, title)
    return opening if len(opening) >= 3 else _names(re.split(ENDS, body)[0], names, group, title)

def _names(text, names, group, title):
    w = words(text); longest = max(len(n.split()) for n in names); out, at = [], 0
    while at < len(w):
        for size in range(min(longest, len(w) - at), 0, -1):
            i = names.get(' '.join(w[at:at + size]))
            if i:
                if (group[i] in FLAVOUR or i in ALSO) and i not in NOT_A_PART and key(i.replace('-', ' ')) != title: out.append(i)
                at += size; break
        else: at += 1
    if not re.search(r'(?i)savou?ry\s*(?:,|\band\b|\)|\.)|summer savou?ry', text): out = [i for i in out if i != 'savory']       # "a savory dish"
    return list(dict.fromkeys(out))
