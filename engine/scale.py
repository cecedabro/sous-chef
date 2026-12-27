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


def scale(text, factor):
    """Only the amounts change, never the words. A range keeps both ends. "2 (400 g) cans" stays 400 g for each can."""
    if factor == 1:
        return text
    text = COUNTED.sub(lambda m: m[1] + NUMBERS[m[2].lower()], tidy(text))
    m = re.match(r'(\s*(?:about |ca\.? |approximately |circa |ongeveer |ruim |± ?)?)' + r'(?P<first>' + NUMBER + r')(?:(?P<to>\s*(?:-|–|to|or|à|á|a|tot|of)\s*)(?P<last>' + NUMBER + r'))?', text, re.I)
    if not m:
        return text
    grow = lambda part: nice(number(re.fullmatch(NUMBER, part)) * factor)
    out = m[1] + grow(m['first']) + (m['to'] + grow(m['last']) if m['last'] else '')
    rest = text[m.end():]
    if re.match(r'\s*-?\s*(?:inch|cm\b|")', rest):                               # a 1-inch piece of ginger
        return text
    if re.match(r'\s*-?\s*\(', rest):                                      # "2 (400 g) cans": the size of one can
        return out + rest
    either = re.compile(r'(\(|/|\bor\s|\bplus\s|\+\s?|\band\s|(?<=lb)\s|(?<=pound)\s|(?<=pounds)\s)(\s*)(' + NUMBER + r')(\s*-?\s*(?:g|kg|ml|cl|dl|l|grams?|ounces?|oz|pounds?|lbs?|cups?|tablespoons?|tbsp|teaspoons?|tsp)\b)', re.I)
    return out + either.sub(lambda e: e[1] + e[2] + grow(e[3]) + e[e.lastindex], rest)          # "4 cups (500 g) flour": both


def scale_step(text, factor, things=()):
    """In the steps the original stays, with the new amount behind it: "add 1 cup [2 cup] of the milk", "beat the 8 eggs [4]".

    Only amounts with a unit, or a number right before a thing of this dish. Never times or temperatures.
    """
    if factor == 1:
        return text
    unit = r'(\s*-?\s*)(g|kg|ml|cl|dl|l|grams?|ounces?|oz|pounds?|lbs?|cups?|tablespoons?|tbsp|teaspoons?|tsp|litres?|liters?|pints?|quarts?|el|tl|eetlepels?|theelepels?)\b(?!\s*(?:pan|pot|dish|tin|ramekin|ladle|measure|baking|each))'
    names = '|'.join(re.escape(t) for t in sorted(things, key=len, reverse=True))
    if names:
        text = re.sub(rf'(?i)(?<![\d./–-])(?<!of the )\b(\d{{1,2}})( (?:large |medium |small )?(?:{names})(?:e?s|en)?)\b(?! each)', lambda m: f'{m[0]} [{nice(int(m[1]) * factor)}]', text)
    return re.sub(r'(?<![\d./½¼¾⅓⅔⅛])' + NUMBER + unit, lambda m: f'{m[0]} [{nice(number(m) * factor)} {m[m.lastindex]}]', text)
