"""What somebody must not have, typed with a mistake or in another way. Rather no dishes than one with what they avoid.

First the ways of saying it that we understand become "without" or "zonder" (plain). Then finder.without reads that.
What is left and still sounds like "leave something out" we did not understand (doubt): no dishes, only a question.
"""
import re

from engine import dutch

LEAVE = dutch.WORDS['leave out']
MARKS = ('zonder', 'without', 'geen', 'free', 'vrij', 'vrije', 'vry', 'vrye')                  # one letter off one of these still counts
SAID = {*MARKS, 'no', 'allergic', 'allergisch', 'allergy', 'allergie', 'intolerant', 'intolerance', 'intolerantie'}
SUFFIX = ('vrij', 'vrije', 'free', 'vry', 'vrye')
ALONE = re.compile(r'(?i)free|vrij|vry|allerg|intoler|(?<!\S)-\w')          # said so, one unknown food is already too many to show dishes
FINE = {('free', 'range'), ('vrije', 'uitloop'), ('tree', 'nut'), ('tree', 'nuts')}
WORD = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?")
ONE_OF = '|'.join(sorted(map(re.escape, LEAVE), key=len, reverse=True))
PLAIN = (
    (r'(?<!\S)-(?=[^\W\d_])', 'zonder '),                                                          # curry -pinda
    (r'\b(?:free (?:of|from)|allergic to|allergy to|except|minus)\b', 'without'),
    (r'\b(?:vrij van|allergisch voor|allergie voor|behalve)\b', 'zonder'),
    (rf'\b({ONE_OF})[\s-]*(?:allergy|allergie|intolerant|intolerance|intolerantie)\b', r'zonder \1'),
    (rf'\b({ONE_OF})[\s-]+(vrije?)\b(?!\s+uitloop)', r'\1\2'),                                     # pinda vrij
    (rf'\b({ONE_OF})free\b', r'\1-free'))


def plain(text):
    for was, now in PLAIN:
        text = re.sub(rf'(?i){was}', now, text)
    return text


def doubt(rest, known, titled, near):
    """rest: what finder.without left. known(word), titled(two words side by side in a title), near(a, b): at most one letter off.
    -> [(start, end, what it should probably be)] of the words that sound like "leave out" """
    said = [(m.start(), m.end(), m[0].lower()) for m in WORD.finditer(rest)]
    left = lambda w: w in LEAVE or len(w) > 2 and any(near(w, x) for x in LEAVE)
    out = []
    for n, (a, b, w) in enumerate(said):
        before, after = said[n - 1][2] if n else '', said[n + 1][2] if n + 1 < len(said) else ''
        if (w, after) in FINE or titled(before, w) or titled(w, after):                             # "no bake", "green curry"
            continue
        if after in ('of', 'from', 'van') and n + 2 < len(said):                                    # "ree of pinda"
            after = said[n + 2][2]
        meant = next((x for x in MARKS if len(w) > 2 and near(w, x)), None)
        allergy = next((x for x in ('allergic', 'allergisch', 'allergy', 'allergie') if len(w) > 4 and not known(w) and near(w, x)), None)
        ends = [(w[:-size], x) for x in SUFFIX for size in (len(x), len(x) - 1, len(x) + 1) if len(w) > size + 1 and near(w[-size:], x)]     # every way to cut it: eirij is ei + rij, not e + irij
        cut = next(((food, x) for food, x in ends if left(food)), None) or next(((food, x) for food, x in ends if w.endswith(x) or len(food) > 3 and known(food)), None)      # "currry" ends like "vry", but has no food in front
        if w in SAID or w.startswith(('allerg', 'intoler')) or 'intoleran' in w or allergy:
            out.append((a, b, allergy or w))
        elif meant and (not known(w) or left(before) or left(after)):
            out.append((a, b, meant))
        elif cut and (not known(w) or w.endswith(SUFFIX)):
            out.append((a, b, cut[0] + cut[1]))
    return out
