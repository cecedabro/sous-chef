"""How much is left after peeling, boning or shelling. Worked out from the British table, that has the same food twice.

"Bananas, raw, flesh only" has 1.2 g of protein in 100 g; "Bananas, raw, flesh only, weighed with skin" has 0.8. The skin has nothing in it,
so 0.8 / 1.2 = 66% of what you buy is banana. We do that for five nutrients, and believe it only when they agree.
"""
import collections
import csv
import re
import statistics

from .cards import LINKS, SOURCES
from .tables import PREFIX, sheet

NOT_AS_WE_BUY_IT = {'duck', 'sea-bass', 'pork-belly'}       # duck without its skin and fat, a sea bass that is cleaned already, belly that is sold without bones here

AGREE = .1                                                  # the nutrients may differ this much, else the two foods are not the same
COUNT = ('water', 'protein', 'potassium', 'carbohydrate', 'energy-kcal')
LEAST = {'water': 10, 'protein': 1, 'potassium': 50, 'carbohydrate': 2, 'energy-kcal': 20}           # below this, rounding decides the answer
WITH = re.compile(r',? weighed with (.+)$')


def share(whole, bare):
    """-> how much of the whole is eaten, or None"""
    ratios = [whole.values[n][0] / bare.values[n][0] for n in COUNT if n in whole.values and n in bare.values and bare.values[n][0] >= LEAST[n]]
    if len(ratios) < 3 or max(ratios) - min(ratios) > AGREE or not .1 < statistics.median(ratios) < 1:
        return None
    return round(statistics.median(ratios), 2)


def plain(name):
    """The same food, whatever the order of the words: 'Lemons, flesh only, raw' = 'Lemons, peeled, flesh only'"""
    return frozenset(name.split(', ')) - {'raw', 'average', 'peeled'}


def pairs(foods):
    """[(what is thrown away, share, food with it, food without it)]"""
    by_name = {f.name: f for f in foods}
    by_plain = {plain(f.name): f for f in foods if not WITH.search(f.name)}
    for f in foods:
        if not (m := WITH.search(f.name)):
            continue
        bare = by_name.get(f.name[:m.start()]) or by_plain.get(plain(f.name[:m.start()]))
        if bare and (part := share(f, bare)):
            yield m[1], part, f, bare


def alive():
    """{code: share} of the food that the British table itself calls "purchased alive": mussels in their shell. It gives that share as "edible proportion"."""
    rows = iter(sheet(SOURCES/'cofid/cofid-2021.xlsx', '1.2 Factors'))
    head = next(rows)
    code, what, share_at = (head.index(x) for x in ('Food Code', 'Description', 'Edible proportion'))
    return {PREFIX['cofid'] + str(r[code]): float(r[share_at]) for r in rows if r[code] and 'purchased alive' in str(r[what]).lower() and re.fullmatch(r'0?\.\d+', str(r[share_at]))}


def read(foods, links):
    """foods: the British table. links: {code: [ingredient]} of raw or as-sold food -> [(ingredient, thrown away, share, code with, code without)], one for each ingredient"""
    out, by_hand = collections.defaultdict(list), collections.defaultdict(list)
    with (LINKS/'edible.csv').open(encoding='utf-8') as f:
        for r in csv.DictReader(line for line in f if not line.startswith('#')):
            by_hand['uk:' + r['food_code']].append(r['ingredient'])
    found = list(pairs(foods))
    if lost := by_hand.keys() - {bare.code for _, _, _, bare in found}:
        raise SystemExit(f'data/links/edible.csv: {", ".join(sorted(lost))} gives no share. Does the British table have the same food with its peel or bone?')
    for away, part, whole, bare in found:
        for i in {*links.get(bare.code, ()), *by_hand.get(bare.code, ())}:
            if i not in NOT_AS_WE_BUY_IT:
                out[i].append((away, part, whole.code, bare.code))
    for code, part in alive().items():
        for i in links.get(code, ()):
            out[i].append(('shells', part, code, code))
    return [(i, *sorted(some, key=lambda x: (len(x[0]), x[2]))[0]) for i, some in sorted(out.items())]
