"""Which food in a table is which ingredient of ours.

Two kinds of links, in two places:
    data/links/<table>.csv         by hand, always wins
    data/links/auto/<table>.csv    made here by comparing names; written again on every run, never edit it
    data/links/never.csv           names that look right and are not, with the reason

A link by name is only used when its numbers agree with what we already have for that ingredient (see `odd`).
"""
import collections, csv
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
    return {n: food.values[n][0] for n in ('energy-kcal', 'water', 'protein', 'fat') if n in food.values}


def odd(food, others):
    """Why these numbers do not fit the other foods for this ingredient, or None. Wide limits: a carrot differs, but not three times."""
    mine = profile(food)
    for n, least in (('energy-kcal', 60), ('water', 20), ('protein', 8), ('fat', 12)):
        theirs = sorted(o[n] for o in map(profile, others) if n in o)
        if n not in mine or not theirs:
            continue
        middle = theirs[len(theirs) // 2]
        low, high = sorted((mine[n], middle))
        if high - low > least and high > 1.5 * low:
            return f'{n} is {mine[n]:g}, the others say about {middle:g}'
    return None


# Which states may be compared with each other
ALIKE = {'raw': 'fresh', 'as-sold': 'fresh', 'cooked': 'cooked', 'tinned': 'tinned', 'dried': 'dried', 'smoked': 'smoked'}


def by_name(tables, alias, group):
    """-> {table: [(ingredient, state, code, food name)]} and the links we threw away with the reason."""
    known = names.index(alias)
    never = {(r['table'], r['food_code']): r['why'] for r in read(LINKS/'never.csv')}
    for t, c in never:
        if t in tables and PREFIX[t] + c not in {f.code for f in tables[t]}:
            raise SystemExit(f'data/links/never.csv: {t} has no food {c}. Write the code as the table does, without our letters in front')
    accepted = collections.defaultdict(list)                                     # (ingredient, kind of state) -> foods we already trust
    code = {t: {f.code: f for f in foods} for t, foods in tables.items()}
    hand = {t: by_hand(t) for t in tables}
    for t, links in hand.items():
        for i, state, c, _ in links:
            if c not in code[t]:
                raise SystemExit(f'data/links/{t}.csv: food {c} for {i} does not exist (any more)')
            accepted[i, ALIKE[state]].append(code[t][c])
    out, dropped = {}, []
    for t, foods in tables.items():                                              # in order of preference
        done = {(i, state) for i, state, _, _ in hand[t]}
        used = {c for _, _, c, _ in hand[t]}
        best = {}
        for f in foods:
            short = f.code.removeprefix(PREFIX[t])
            if f.code in used or not f.values or not (hit := names.find(f.name, known)):
                continue
            i, state = hit
            if (t, short) in never:
                dropped.append((t, f.name, i, never[t, short]))
            elif group[i] == 'spice' and state == 'raw':
                dropped.append((t, f.name, i, 'a raw spice is a fresh plant, not what is in the jar'))
            elif (i, state) not in done:
                rank = ('with salt' in f.name.lower(), len(f.name), f.code)      # without salt first; then the shortest name, that is the plainest food
                if (i, state) not in best or rank < best[i, state][0]:
                    best[i, state] = rank, f
        out[t] = []
        for (i, state), (_, f) in sorted(best.items()):
            why = odd(f, accepted[i, ALIKE[state]])
            if why:
                dropped.append((t, f.name, i, why))
                continue
            out[t].append((i, state, f.code, f.name))
        for i, state, c, _ in out[t]:                                            # only now: a table does not judge itself
            accepted[i, ALIKE[state]].append(code[t][c])
    return out, dropped


def write(auto):
    (LINKS/'auto').mkdir(exist_ok=True)
    for t, links in auto.items():
        with (LINKS/'auto'/f'{t}.csv').open('w', encoding='utf-8', newline='') as f:
            f.write('# Made by python3 -m pipeline build, by comparing names. Do not edit: put corrections in ../never.csv or in the file by hand.\n')
            w = csv.writer(f, lineterminator='\n')
            w.writerow(HEADER)
            w.writerows((i, state, c.removeprefix(PREFIX[t]), name) for i, state, c, name in links)
