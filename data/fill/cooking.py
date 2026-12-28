"""What stays after cooking, taken from two official tables: data/fill/cooking.csv (vitamins and minerals) and cooking-weight.csv (weight).
Which line goes with which food is chosen in knowledge/cooking.yaml.   .venv/bin/python data/fill/cooking.py"""
import collections
import csv
import gzip
import json
import pathlib
import statistics

import yaml

ROOT = pathlib.Path(__file__).resolve().parents[2]
COOKING = yaml.safe_load((ROOT/'knowledge/cooking.yaml').read_text(encoding='utf-8'))
METHODS = ('boil', 'simmer', 'steam', 'fry', 'bake', 'grill')
WET = ('boil', 'simmer', 'steam')
HEAD, WEIGHT_HEAD = ['kind', 'method', 'liquid', 'nutrient', 'left', 'source', 'row'], ['kind', 'method', 'weight', 'low', 'high', 'foods', 'source', 'row']
OURS = {'301': 'calcium', '303': 'iron', '304': 'magnesium', '305': 'phosphorus', '306': 'potassium', '307': 'sodium', '309': 'zinc', '312': 'copper',
        '401': 'vitamin-c', '404': 'vitamin-b1', '405': 'vitamin-b2', '406': 'vitamin-b3', '415': 'vitamin-b6', '417': 'folate', '418': 'vitamin-b12',
        '392': 'vitamin-a', '321': 'beta-carotene'}
SWEDISH = {'THIACLHCL': 'vitamin-b1', 'RIBF': 'vitamin-b2', 'VITC': 'vitamin-c', 'VITB12': 'vitamin-b12', 'VITB6': 'vitamin-b6', 'FOL': 'folate'}
# Potassium is in the Swedish list too, but is 1 for nearly everything, also for boiled vegetables: it looks not filled in, so we leave it out.


def american():
    out = collections.defaultdict(dict)
    for line in (ROOT/'data/sources/usda-retention/retn06.txt').read_text(encoding='latin-1').splitlines():
        if line.strip():
            code, _, name, nutrient, _, percent, _ = (c.strip('~') for c in line.split('^'))
            out[int(code)]['name'] = name
            if percent:  # empty = the source has no factor
                out[int(code)][nutrient] = float(percent)/100
    return out


def swedish():
    """Per way of cooking: the factors most ingredients have, and the weight after / before of every ingredient."""
    factors, weights = collections.defaultdict(collections.Counter), collections.defaultdict(list)
    with gzip.open(ROOT/'data/sources/swedish-food-table/recipe-factors.json.gz', 'rt', encoding='utf-8') as f:
        dishes = json.load(f)
    for parts in dishes.values():
        for p in parts:
            how = p.get('tillagningsfaktor')
            if how:
                factors[how][tuple(sorted((SWEDISH[x['euroFIRkod']], round(x['faktor'], 3)) for x in p['retentionsFaktorer'] if x['euroFIRkod'] in SWEDISH))] += 1
                if p.get('viktForeTillagning') and p.get('viktEfterTillagning'):
                    weights[how].append(p['viktEfterTillagning']/p['viktForeTillagning'])
    return {how: dict(c.most_common(1)[0][0]) for how, c in factors.items()}, weights


def rows():
    usa, (sweden, weights) = american(), swedish()
    out, heavy = [], []
    for k in COOKING['kinds']:
        for method in METHODS:
            line = k.get(method) or (k.get('boil') if method == 'simmer' else None)
            if not line:
                continue
            europe = {} if method in WET or 'sweden' not in line else sweden[line['sweden']]
            codes = line.get('usda', {})
            for liquid, code in (codes if isinstance(codes, dict) else {'': codes}).items():
                for number, nutrient in OURS.items():
                    if nutrient not in europe and number in usa[code] and nutrient not in COOKING['left_out'].get(code, ()):
                        out.append([k['kind'], method, liquid, nutrient, f'{usa[code][number]:.2f}', 'usda-retention', f"{code:04d} {usa[code]['name']}"])
            for nutrient, left in europe.items():
                out.append([k['kind'], method, '', nutrient, f'{left:.2f}', 'swedish-food-table', line['sweden']])
            how = line.get('weight') or line.get('sweden')
            if how and method != 'steam':
                w = weights[how]
                if min(w) == max(w) == 1:  # nothing lost in the oven: not filled in, so not known
                    continue
                heavy.append([k['kind'], method, f'{statistics.median(w):.2f}', f'{min(w):.2f}', f'{max(w):.2f}', str(len(w)), 'swedish-food-table', how])
    for minutes, code in COOKING['alcohol'].items():
        out.append(['alcohol', f'{minutes} min', '', 'alcohol', f"{usa[code]['221']:.2f}", 'usda-retention', f"{code:04d} {usa[code]['name']}"])
    return out, heavy


def write(name, says, head, lines):
    with open(ROOT/'data/fill'/name, 'w', encoding='utf-8', newline='') as f:
        f.write(f'# {says} Made by data/fill/cooking.py, the choices are in knowledge/cooking.yaml. Do not edit.\n')
        csv.writer(f, lineterminator='\n').writerows([head, *lines])


if __name__ == '__main__':
    left, heavy = rows()
    write('cooking.csv', 'The share of the raw amount that is still there after cooking.', HEAD, left)
    write('cooking-weight.csv', 'Weight after cooking divided by weight before: the middle, lowest and highest of the foods in the source. Only for the weight of a portion.', WEIGHT_HEAD, heavy)
    print(len(left), 'factors,', len(heavy), 'weights')
