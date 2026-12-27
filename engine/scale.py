"""The same recipe for more or fewer people: "1 1/2 cups flour" for twice as many -> "3 cups flour"."""
import re

from .amounts import NUMBER, number, tidy
from .dutch import NUMBERS

NICE = ((0, ''), (.125, '⅛'), (.25, '¼'), (1/3, '⅓'), (.5, '½'), (2/3, '⅔'), (.75, '¾'), (1, ''))

COUNTED = re.compile(rf'(?i)^(\s*)({"|".join(NUMBERS)})\b(?! (?:beetje|paar|halve|half|klein|snufje|scheut))')           # "twee eieren"


def nice(x):
    """1.5 -> 1½, 340.2 -> 340"""
    if x >= 10:
        return f'{x:.0f}'
    part, sign = min(NICE, key=lambda n: abs(x - int(x) - n[0]))
    whole = int(x) + (part == 1)
    return f'{whole or ""}{sign}' or f'{x:.2g}'


UNIT = r'(?:g|kg|ml|cl|dl|l|gr|grams?|el|tl|eetlepels?|theelepels?|(?:grote |kleine )?kop(?:pen|jes?)?|fl\.? oz|fluid ounces?|ounces?|oz|pounds?|lbs?|cups?|tablespoons?|tbsp|teaspoons?|tsp|lit(?:re|er)s?|pints?|quarts?|sticks?)'
BEFORE = r"""(\s*(?:(?:about|ca\.?|c\.a\.|approximately|circa|ongeveer|ruim|minimaal|maximaal|minstens|at\ least|up\ to|±|~)\s*)?
              (?:(?:the\s+)?(?:(?:grated|finely grated)\s+)?(?:juice|zest|sap|rasp)(?:\s+(?:and|en|\+|&)\s+(?:juice|zest|sap|rasp))?\s+(?:of|van)\s+(?:about\s+)?)?)"""
PACK = r'(?:cans?|tins?|packages?|packets?|packs?|pkgs?\.?|jars?|bottles?|bags?|boxes|box|containers?|blik(?:ken|jes?)?|pak(?:ken|jes?)?|pot(?:ten|jes?)|zak(?:ken|jes?)?)'
BETWEEN = r'\s*(?:-|–|to|or|à|á|a|tot|of)\s*'
EITHER = re.compile(rf'(\(\s*(?:about |~)?|/|\bor\s|\bplus\s|\+\s?|\band\s|\ben\s|\bmet\s|\bwith\s|(?<=lb)\s|(?<=pound)\s|(?<=pounds)\s)(\s*)(?P<much>{NUMBER}(?:\s*(?:-|–|to)\s*{NUMBER})?)(?=\s*-?\s*{UNIT}\b)', re.I)
PER_PIECE = re.compile(r'(?i)\b(?:each|per|every|apiece|at a time|elke?|ieder|balls?|patties|portions of|pieces of|balletjes)\b')          # says how much for one, and one stays one


def _grow(text, factor):
    """Every number in this piece of text, times the factor: '250–375' -> '500–750'"""
    return re.sub(NUMBER, lambda m: nice(number(m) * factor), text)


def scale(text, factor):
    """Only the amounts change, never the words. A range keeps both ends. "2 (400 g) cans" stays 400 g for each can."""
    if factor == 1:
        return text
    text = COUNTED.sub(lambda m: m[1] + NUMBERS[m[2].lower()], tidy(text))
    text = re.sub(rf'(?i)^(\s*[\d½]+ (?:of|à|tot) )({"|".join(NUMBERS)})\b', lambda m: m[1] + NUMBERS[m[2].lower()], text)      # "1 of twee teentjes"
    m = re.match(rf'{BEFORE}(?P<much>{NUMBER}(?:{BETWEEN}{NUMBER})?)', text, re.I | re.X)
    if not m:
        return text
    out, rest = m[1] + _grow(m['much'], factor), text[m.end():]
    if re.match(r'\s*-?\s*(?:inch|cm\b|")', rest):                               # a 1-inch piece of ginger
        return text
    if re.match(r'\s*-?\s*\(', rest):                                      # "2 (400 g) cans": the size of one can
        return out + rest
    if number(re.match(NUMBER, m['much'])) == 1 and re.match(rf'(?i)\s*{PACK}\b[^(]{{0,12}}\([^)]*\d[^)]*{UNIT}\b[^)]*\)', rest):      # "1 can (6 oz)": the size of one, too
        return out + (rest if re.search(r'(?i)\([^)]*\b(?:each|elk)\b', rest) else re.sub(r'(,[^)]*)?\)', lambda e: ' each' + e[0], rest, count=1))
    return out + EITHER.sub(lambda e: e[1] + e[2] + _grow(e['much'], factor), rest)          # "4 cups (500 g) flour": both


def _clause(text, at):
    """The part of the sentence around this place, up to the nearest comma or full stop"""
    ends = [m.start() for m in re.finditer(r'[.;,:](?=\s|$)', text)]
    return text[max([e for e in ends if e < at], default=0):min([e for e in ends if e >= at], default=len(text))]


def scale_step(text, factor, things=()):
    """In the steps the original stays, with the new amount behind it: "add 1 cup [2 cup] of the milk", "beat the 8 eggs [4]".

    Only amounts with a unit, or a number right before a thing of this dish. Never times or temperatures, and never what
    is for one piece: "1 tsp filling on each wedge" is still 1 tsp.
    """
    if factor == 1:
        return text
    unit = rf'(?P<unit>{UNIT})\b(?!\s*(?:pan|pot|dish|tin|ramekin|ladle|measure|baking|each))'
    grown = lambda m, new: m[0] if PER_PIECE.search(_clause(m.string, m.start())) else f'{m[0]} [{new}]'
    names = '|'.join(re.escape(t) for t in sorted(things, key=len, reverse=True))
    if names:
        text = re.sub(rf'(?i)(?<![\d./–-])(?<!of the )\b(\d{{1,2}})( (?:large |medium |small )?(?:{names})(?:e?s|en)?)\b(?! each)', lambda m: grown(m, nice(int(m[1]) * factor)), text)
    much = rf'(?<![\d./½¼¾⅓⅔⅛\[])(?P<much>{NUMBER}(?:{BETWEEN}{NUMBER})?)\s*-?\s*{unit}'
    return re.sub(much, lambda m: grown(m, f"{_grow(m['much'], factor)} {m['unit']}"), text)
