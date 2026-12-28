"""What the sources chat found for places where we had nothing: numbers from another food table, and weights of a cup, a piece or a slice.

The files are data/fill/fill.csv and weights.csv. Without them the build goes on: then those places stay "not known".
"""
import yaml

from . import link
from .cards import ROOT
from .check_links import lines, wrong
from .tables import PREFIX

FOLDER = ROOT/'data/fill'
VALUES = {'ingredient': 'ingredient', 'state': 'state', 'nutrient': 'nutrient', 'table': 'table', 'food_code': 'never code', 'match': 'match'}
WEIGHTS = {'ingredient': 'ingredient', 'unit': 'any', 'grams': 'number', 'table': 'table', 'food_code': 'never code', 'row': 'any', 'match': 'match'}


def check(ingredients, foods, folder=FOLDER):
    """-> every mistake as "file line n: what". foods: {table: [Food]}"""
    out, by = [], {(t, f.code.removeprefix(PREFIX[t])): f for t, some in foods.items() for f in some}
    known = dict(ingredients=set(ingredients), codes={t: {c for t2, c in by if t2 == t} for t in foods})
    for name, columns in (('fill.csv', VALUES), ('weights.csv', WEIGHTS)):
        if not (folder/name).exists():
            continue
        head, *rows = lines(folder/name)
        if head[1] != list(columns):
            out.append(f'data/fill/{name} line {head[0]}: the first line must be {",".join(columns)}')
            continue
        for n, cells in rows:
            row, where = dict(zip(columns, cells)), f'data/fill/{name} line {n}: '
            if len(cells) != len(columns):
                out.append(where + f'{len(cells)} fields, there must be {len(columns)}')
                continue
            mistakes = [m for c, kind in columns.items() if kind != 'nutrient' and (m := wrong(kind, row[c], row, known))]
            food = by.get((row['table'], row['food_code']))
            if not food and not mistakes:
                mistakes = [f'"{row["table"]}" is no food table with a food "{row["food_code"]}"']
            if food and 'nutrient' in row and row['nutrient'] not in food.values:
                mistakes.append(f'{row["table"]} has no number for "{row["nutrient"]}" in food "{row["food_code"]}"')
            if 'grams' in row and not mistakes and float(row['grams']) <= 0:
                mistakes.append('a weight must be more than 0')
            out += [where + m for m in mistakes]
    return out


def cooking(k, folder=FOLDER, choices=ROOT/'knowledge/cooking.yaml'):
    """What stays after cooking -> (rows for cooking_kind, rows for cooking_left, every mistake). k: Knowledge, for the families. No files: nothing"""
    if not (choices.exists() and (folder/'cooking.csv').exists()):
        return [], [], []
    said, rows = yaml.safe_load(choices.read_text(encoding='utf-8')), link.read(folder/'cooking.csv')
    kinds = {x['kind'] for x in said['kinds']} | {'alcohol'}
    left = [(r['kind'], r['method'], r['liquid'], r['nutrient'], float(r['left']), r['source'], r['row']) for r in rows]
    wrong = [f'data/fill/cooking.csv: {r[:4]}: unknown kind, nutrient or source, or no share between 0 and 1' for r in left if r[0] not in kinds or r[3] not in k.nutrients or r[5] not in k.sources or not 0 < r[4] <= 1]
    of = []
    for i, group in k.group.items():
        family = set(k.family(i))
        kind = next((x['kind'] for x in said['kinds'] if not family & set(x.get('not', ())) and (family & set(x.get('for', ())) or group in x.get('groups', ()))), None)
        if kind and not family & set(said['already']):
            of.append((i, kind))
    return of, left, wrong


def cooking_weights(folder=FOLDER):
    return [(r['kind'], r['method'], float(r['weight']), r['source'], r['row']) for r in link.read(folder/'cooking-weight.csv')]


def servings(folder=FOLDER):
    """{(recipe, 'people' or 'pieces'): (number, what one is called)}, for recipes where we could not read it"""
    return {(r['recipe'], r['kind']): (r['number'], r['thing']) for r in link.read(folder/'servings.csv')}


def check_servings(recipes, folder=FOLDER):
    """-> every mistake, like check"""
    return [f'data/fill/servings.csv: {what}: {r["recipe"]}' for r in link.read(folder/'servings.csv')
            for what, wrong in (('unknown recipe', r['recipe'] not in recipes), ('must be people or pieces', r['kind'] not in ('people', 'pieces')), ('not a number above 0', not (r['number'].isdecimal() and int(r['number'])))) if wrong]


def add(db):
    """After our own links and weights: what is there already always stays"""
    db.executemany('INSERT INTO nutrition_fill VALUES (?,?,?,?,?)', [(r['ingredient'], r['state'], r['nutrient'], PREFIX[r['table']] + r['food_code'], r['match']) for r in link.read(FOLDER/'fill.csv')])
    db.executemany('INSERT OR IGNORE INTO portion VALUES (?,?,?,?)', [(r['ingredient'], r['unit'], float(r['grams']), PREFIX[r['table']] + r['food_code']) for r in link.read(FOLDER/'weights.csv')])
