"""Which other table fills an empty place in a nutrition profile -> data/fill/fill.csv. Run after the build: .venv/bin/python data/fill/fill.py

A profile comes from one table, and that table often has an empty cell: the French one has no folate for an onion, five others do.
This chooses, per empty number, ONE food in ONE other table. The number itself is not in the file: the build reads it in the table.

The rules:
  1. Only an empty place is filled. A number that is there stays, also "less than 2".
  2. Only the same food in the same state, by our own links. A few more are chosen by hand below, with the reason.
  3. The food must fit the profile: energy, water, protein, fat and salt (the check of pipeline/link.py).
  4. Europe first, in our order of tables. America only when no European table has a number.
  5. The other tables are witnesses. When most of them say something else (more than three times, and enough to matter), the next table is tried.
     Two that do not agree, and nobody else: then we do not know, and the place stays empty.
  6. A zero is only believed when the other tables say about nothing too (1% of what you need in a day). Norway says 0 potassium for cream, Sweden 100.
     A zero that nobody else confirms is only taken where it is to be expected (`EXPECTED`): B12 in a vegetable, fibre in meat.
  7. "Less than 20" is no answer when that could be a real part of what you need in a day.
Protein, fat, carbohydrate and energy are never filled: they belong together.
"""
import csv, statistics, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
import yaml
from engine.knowledge import TABLES, Knowledge
from pipeline.link import ALIKE, odd
from pipeline.tables import PREFIX, Food

FILE = ROOT/'data/fill/fill.csv'
HEADER = ('ingredient', 'state', 'nutrient', 'table', 'food_code', 'match')
NUTRIENTS = ('fibre', 'sugars', 'fat-saturated', 'salt', 'iron', 'calcium', 'magnesium', 'zinc', 'potassium', 'selenium',
             'vitamin-a', 'retinol', 'vitamin-c', 'vitamin-d', 'vitamin-e', 'vitamin-b12', 'folate')       # what the filter and its upper limits use
PART_OF = {'sugars': 'carbohydrate', 'fat-saturated': 'fat', 'retinol': 'vitamin-a'}       # can never be more than the whole
TIMES, MATTERS = 3, .05                                      # the same limits as pipeline/outliers.py
NOTHING = .01                                                # part of a day's need that still counts as nothing
LIMITS = {'fat-saturated': 20, 'sugars': 90, 'retinol': 750, 'folate': 330}       # where knowledge/ has no daily amount under this name: only to see if a difference matters

PLANTS = {'vegetable', 'fruit', 'herb', 'spice', 'nut and seed', 'plant protein and pulse', 'grain, pasta and bread', 'oil and fat'}
MEAT = {'meat', 'fish', 'dairy and egg'}
EXPECTED = {'vitamin-b12': PLANTS, 'retinol': PLANTS, 'vitamin-d': PLANTS, 'vitamin-a': {'grain, pasta and bread'}, 'vitamin-c': {'grain, pasta and bread', 'meat', 'dairy and egg'}, 'fibre': MEAT, 'sugars': MEAT}
HAS_IT = {('vitamin-d', w) for w in ('mushroom', 'chanterelle', 'morel', 'porcini')} | {('vitamin-c', w) for w in ('pig-s-blood', 'pork-liver', 'beef-liver', 'calf-liver', 'chicken-liver', 'duck-liver')}       # not to be expected here
SUGAR = {'caster-sugar', 'vanilla-sugar'}                     # nothing but sugar

# Foods that are not linked, but are right for the empty places. (ingredient, state): [(food, same or close)]
MORE = {
    ('self-rising-flour', 'as-sold'): [('uk:11-888', 'same')],                # the French one has 14 numbers, the British one 39
    ('water', 'as-sold'): [('no:13.033', 'same'), ('de:N110000', 'same')],    # tap water, next to distilled water in the British table
    ('jasmine-rice', 'raw'): [('no:05.306', 'same'), ('uk:11-874', 'same')],  # Thai fragrant rice is jasmine rice
    ('stewing-beef', 'raw'): [('no:03.051', 'same'), ('uk:18-077', 'same')],
    ('plum-tomato', 'raw'): [('no:06.754', 'close'), ('de:G561100', 'close'), ('uk:13-517', 'close'), ('ch:348', 'close')],       # an ordinary tomato
    ('bell-pepper', 'raw'): [('no:06.048', 'close'), ('de:G543100', 'close'), ('uk:13-524', 'close'), ('ch:360', 'close')],       # the red one; ours is all colours
    ('spaghetti', 'dried'): [('no:05.016', 'same'), ('de:E401000', 'same'), ('ch:800', 'same')],       # pasta without egg is the same dough in every shape
    ('macaroni', 'dried'): [('no:05.016', 'same'), ('de:E401000', 'same'), ('ch:800', 'same')],
    ('penne', 'raw'): [('no:05.016', 'same'), ('de:E401000', 'same'), ('ch:800', 'same')],
    ('white-onion', 'raw'): [('no:06.042', 'close'), ('de:G480100', 'close'), ('uk:13-499', 'close'), ('ch:368', 'close')],       # the profile is already that of the ordinary onion
    ('cake-flour', 'as-sold'): [('uk:11-886', 'close'), ('ch:1135', 'close'), ('se:1941', 'close')],   # white wheat flour, a little less fine
    ('pork-loin', 'raw'): [('ch:42', 'same'), ('uk:18-522', 'same')],
}


def daily():
    """{nutrient: what an adult needs in a day}, only to see if a difference matters"""
    load = lambda name: {n: v[0] for n, v in yaml.safe_load((ROOT/'knowledge'/name).read_text(encoding='utf-8'))['amounts'].items()}
    return LIMITS | load('daily-intake.yaml') | load('reference-intakes.yaml')      # EFSA goes first, as in the filter


def differ(a, b, need):
    low, high = sorted((a, b))
    return high - low > MATTERS * need and high > TIMES * low


def choose(some, need, expected=False):
    """some: [(table, code, match, amount, note)] in our order -> one of them or None, with rules 4 to 7. expected: is a zero to be expected here?"""
    some = [s for s in some if not (s[4] == 'below' and s[3] > MATTERS * need)]      # s[3]: "less than" this much
    size = lambda s: 0 if s[4] in ('below', 'trace') else s[3]
    europe = [s for s in some if s[0] != 'usda-sr-legacy']
    for s in europe or some:
        others = [size(o) for o in some if o is not s]
        middle = statistics.median(others) if others else None
        if size(s) == 0 and not (expected if middle is None else middle <= NOTHING * need):
            continue
        if middle is None or not differ(size(s), middle, need):
            return s
    return None


def rows(k):
    need, out, open_ = daily(), [], []
    values = {}
    for code, n, amount, note in k.db.execute('SELECT code, nutrient, amount, note FROM nutrition_value'):
        values.setdefault(code, {})[n] = (amount, note)
    table = dict(k.db.execute('SELECT code, source_id FROM nutrition_food'))
    group = dict(k.db.execute('SELECT code, grp FROM nutrition_food'))
    lone = set(k.db.execute('SELECT ingredient_id, code, nutrient FROM outlier'))
    links = {}
    for i, state, code, match in k.db.execute('SELECT ingredient_id, state, code, match FROM nutrition_link ORDER BY ingredient_id, state, code'):
        links.setdefault(i, []).append((state, code, match))
    for i in sorted(links):
        for state in dict.fromkeys(s for s, _, _ in links[i]):
            mine = k.nutrition(i, state)                      # the profile this ingredient has in this state
            have = {n: v for n, v in values[mine.code].items() if (i, mine.code, n) not in lone}
            here = Food(mine.code, mine.food, values=have)
            near = [(c, m) for s, c, m in links[i] if m == 'same' and ALIKE[s] == ALIKE[state] and c != mine.code]
            near = sorted(dict.fromkeys(near + MORE.get((i, state), [])), key=lambda c: (TABLES.index(table[c[0]]), c[0]))
            near = [(c, m) for c, m in near if not odd(Food(c, '', values=values[c]), [here])]
            for n in NUTRIENTS:
                if n in have:
                    continue
                some = [(table[c], c, m, *values[c][n]) for c, m in near if n in values[c] and (i, c, n) not in lone and not unreliable(c, n, values[c][n], group[c])]
                whole = have.get(PART_OF.get(n))
                some = [s for s in some if not whole or s[3] <= whole[0] * 1.05 + .1]
                if best := choose(some, need[n], i in SUGAR or k.group[i] in EXPECTED.get(n, ()) and (n, i) not in HAS_IT):
                    out.append((i, state, n, best[0], best[1].removeprefix(PREFIX[best[0]]), best[2]))
                else:
                    open_.append((i, state, n, len(some)))
    return out, open_


def unreliable(code, nutrient, value, group):
    """The British table says 0 folate for 28 of its 61 herbs and spices, also for saffron, where America finds 93. That is an empty place, not a zero."""
    return code.startswith('uk:') and group == 'H' and nutrient in ('folate', 'vitamin-c') and value[0] == 0


if __name__ == '__main__':
    found, open_ = rows(Knowledge())
    with FILE.open('w', encoding='utf-8', newline='') as f:
        f.write('# Which food in another table fills an empty place in a profile. Made by data/fill/fill.py, where the rules are. Do not edit: change the script.\n')
        w = csv.writer(f, lineterminator='\n')
        w.writerow(HEADER)
        w.writerows(found)
    print(f'{len(found)} filled for {len({r[0] for r in found})} ingredients; {len(open_)} stay not known, {sum(o[3] > 0 for o in open_)} of them because the tables do not agree')
