"""Which food in a table is which ingredient of ours.

Two kinds of links, in two places:
    data/links/<table>.csv         by hand, always wins
    data/links/auto/<table>.csv    made here by comparing names; written again on every run, never edit it
    data/links/never.csv           names that look right and are not, with the reason

A link by name is only used when its numbers agree with what we already have for that ingredient (see `odd`).
"""
import collections, csv, re
from . import names
from .cards import LINKS
from .tables import PREFIX

HEADER = ('ingredient', 'state', 'food_code', 'food')


def read(path):
    """A link file as a list of dicts. Lines with # are comments."""
    if not path.exists():
        return []
    with path.open(encoding='utf-8') as f:
        return list(csv.DictReader(line for line in f if not line.startswith('#')))


def by_hand(table):
    return [(r['ingredient'], r['state'], PREFIX[table] + r['food_code'], r['match']) for r in read(LINKS/f'{table}.csv')]


def profile(food):
    """The numbers that show whether two foods can be the same."""
    return {n: food.values[n][0] for n in ('energy-kcal', 'water', 'protein', 'fat', 'salt') if n in food.values}


def odd(food, others):
    """Why these numbers do not fit the other foods for this ingredient, or None. Wide limits: a carrot differs, but not three times."""
    mine = profile(food)
    for n, least in (('energy-kcal', 60), ('water', 20), ('protein', 8), ('fat', 12), ('salt', 2)):
        theirs = sorted(o[n] for o in map(profile, others) if n in o)
        if n not in mine or not theirs:
            continue
        middle = theirs[len(theirs) // 2]
        low, high = sorted((mine[n], middle))
        if high - low > least and high > 1.5 * low:
            return f'{n} is {mine[n]:g}, the others say about {middle:g}'
    return None


ADDED = re.compile(r'(?i)\bsalted\b|\bwith (?:added )?(?:salt|fat|oil|butter|sugar)|\bsweetened\b|rapeseed oil')         # not "unsalted", not "without salt"

# Which states may be compared with each other
ALIKE = {'raw': 'fresh', 'as-sold': 'fresh', 'cooked': 'cooked', 'tinned': 'tinned', 'dried': 'dried', 'smoked': 'smoked'}


class ByName:
    """Finds links by comparing names, one table after the other, in order of preference"""

    def __init__(self, tables, alias, group):
        self.tables, self.group = tables, group
        self.known = names.index(alias)
        self.never = {(r['table'], r['food_code'], r['ingredient']): r['why'] for r in read(LINKS/'never.csv')}
        self.food = {t: {f.code: f for f in foods} for t, foods in tables.items()}
        self.hand = {t: by_hand(t) for t in tables}
        self.dropped = []                                                        # (table, food, ingredient, why)
        self.trusted = collections.defaultdict(list)                             # (ingredient, kind of state) -> foods we already believe
        for t, links in self.hand.items():
            for i, state, code, _ in links:
                if code not in self.food[t]:
                    raise SystemExit(f'data/links/{t}.csv: food {code} for {i} does not exist (any more)')
                self.trusted[i, ALIKE[state]].append(self.food[t][code])

    def refused(self, table, food, ingredient, state):
        """Why this name may not be a link, or None"""
        if why := self.never.get((table, food.code.removeprefix(PREFIX[table]), ingredient)):
            return why
        if self.group[ingredient] == 'spice' and state == 'raw':
            return 'a raw spice is a fresh plant, not what is in the jar'
        if ADDED.search(food.name) and (state == 'cooked' or self.group[ingredient] == 'nut and seed') and 'salt' not in ingredient:
            return 'made with salt, fat or sugar that we would count twice'
        return None

    def candidates(self, table):
        """{(ingredient, state): the plainest food with that name}, for what has no link by hand"""
        done = {(i, state) for i, state, _, _ in self.hand[table]}
        used = {code for _, _, code, match in self.hand[table] if match == 'same'}     # "close" is a loan: ancho pepper for ancho powder. The food still has its own name
        plainest = lambda f: (bool(ADDED.search(f.name)), len(f.name), f.code)          # without salt or fat first; then the shortest name
        best = {}
        for f in self.tables[table]:
            if f.code in used or not f.values or not (hit := names.find(f.name, self.known)):
                continue
            if why := self.refused(table, f, *hit):
                self.dropped.append((table, f.name, hit[0], why))
            elif hit not in done and (hit not in best or plainest(f) < plainest(best[hit])):
                best[hit] = f
        return best

    def links(self, table):
        """The candidates whose numbers agree with the tables before this one"""
        out = []
        for (i, state), f in sorted(self.candidates(table).items(), key=lambda c: c[0]):
            if why := odd(f, self.trusted[i, ALIKE[state]]):
                self.dropped.append((table, f.name, i, why))
            else:
                out.append((i, state, f.code, f.name))
        for i, state, code, _ in out:                                            # only now: a table does not judge itself
            self.trusted[i, ALIKE[state]].append(self.food[table][code])
        return out


def by_name(tables, alias, group):
    """-> {table: [(ingredient, state, code, food name)]} and the links we threw away with the reason."""
    finder = ByName(tables, alias, group)
    return {t: finder.links(t) for t in tables}, finder.dropped


def write(auto):
    (LINKS/'auto').mkdir(exist_ok=True)
    for t, links in auto.items():
        with (LINKS/'auto'/f'{t}.csv').open('w', encoding='utf-8', newline='') as f:
            f.write('# Made by python3 -m pipeline build, by comparing names. Do not edit: put corrections in ../never.csv or in the file by hand.\n')
            w = csv.writer(f, lineterminator='\n')
            w.writerow(HEADER)
            w.writerows((i, state, c.removeprefix(PREFIX[t]), name) for i, state, c, name in links)
