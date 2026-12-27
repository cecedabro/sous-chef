"""Read the food tables. Each reader gives the same thing: a list of Food, with our own names for the nutrients (knowledge/nutrients.yaml).

A value that is missing stays missing. It never becomes zero. What the source calls a trace or "less than" keeps that mark.
"""
import csv, functools, gzip, io, json, re, warnings, zipfile
from dataclasses import dataclass, field
import yaml
from engine.knowledge import TABLES
from .cards import LINKS, ROOT, SOURCES

warnings.filterwarnings('ignore', module='openpyxl')         # it complains about the header of the original files


@dataclass
class Food:
    code: str                                                # unique over all tables: 'no:06.722'
    name: str
    group: str | None = None
    latin: str | None = None
    url: str | None = None                                   # the page of this one food at the source
    values: dict = field(default_factory=dict)               # nutrient -> (amount per 100 g, None | trace | below | calculated)
    weighs: dict = field(default_factory=dict)               # piece, clove, tablespoon, decilitre ... -> grams


@functools.cache
def nutrients():
    return yaml.safe_load((ROOT/'knowledge/nutrients.yaml').read_text(encoding='utf-8'))


def called(table):
    """What this table calls it -> what we call it"""
    return {str(n['called'][table]): i for i, n in nutrients().items() if table in n['called']}


def number(text):
    """'<0,5' -> (0.5, 'below'), 'traces' -> (0, 'trace'), 'n.d.' -> None"""
    t = str(text if text is not None else '').strip().replace(',', '.')
    if t.lower() in ('trace', 'traces', 'tr', 'tr.'):
        return 0.0, 'trace'
    m = re.fullmatch(r'(<?)\s*(-?\d+(?:\.\d+)?(?:[eE]-?\d+)?)', t)
    return (max(0.0, float(m[2])), 'below' if m[1] else None) if m else None


def fill_in(food):
    """The few things we may calculate from the same table. Always marked."""
    v = food.values
    if 'salt' not in v and 'sodium' in v:                    # the rule for EU labels, Regulation 1169/2011
        v['salt'] = (round(v['sodium'][0] * 2.5 / 1000, 4), 'calculated')
    if v.get('salt', (0, ''))[1] == 'below' and 'sodium' in v and v['salt'][0] > v['sodium'][0] * 2.5 / 1000 + .1:              # red wine: "salt < 2 g" where they mean mg
        v['salt'] = (round(v['sodium'][0] * 2.5 / 1000, 4), v['sodium'][1] or 'calculated')
    if v.get('salt', (0, ''))[1] != 'calculated' and v.get('sodium', (0, 'x'))[1] is None:      # a few salt values do not fit the sodium in the same row: then the sodium counts
        from_sodium = v['sodium'][0] * 2.5 / 1000
        if 'salt' in v and v['salt'][0] > 2 * from_sodium + .1:
            v['salt'] = (round(from_sodium, 4), 'calculated')
    return food


def sheet(path, name=0):
    import openpyxl
    book = openpyxl.load_workbook(path, read_only=True)
    rows = (book.worksheets[name] if isinstance(name, int) else book[name]).iter_rows(values_only=True)
    return [tuple(' '.join(v.split()) if isinstance(v, str) else v for v in row) for row in rows]      # a line break inside a name is only for the eye


def ciqual():
    """France. The headings are written like 'Vitamin C (mg 100 g)'."""
    rows = sheet(SOURCES/'ciqual/ciqual-2025-en.xlsx')
    names, column = called('ciqual'), {}
    for n in range(9, 83):
        heading = ' '.join(rows[0][n].replace('(vitamine E)(', '(').split())
        m = re.match(r'(.*?) ?\((kJ|kcal|g|mg|µg) 100 ?m?g\)$', heading)
        if not m:
            raise ValueError(f'CIQUAL: I cannot read the heading "{heading}"')
        i = re.sub(r'[^a-z0-9]+', '-', f'{m[1]} {m[2] if m[2] in ("kJ", "kcal") else ""}'.lower()).strip('-')
        if i in names:
            column[n] = names[i]
    for r in rows[1:]:
        values = {i: v for n, i in column.items() if (v := number(r[n]))}
        if 'vitamin-e' not in values:                        # half of the foods only have it under this name
            alpha = next((number(r[n]) for n in range(9, 83) if rows[0][n].lower().startswith('alpha-tocopherol')), None)
            if alpha:
                values['vitamin-e'] = alpha
        yield fill_in(Food(str(r[6]), r[7], r[3], url=f'https://ciqual.anses.fr/#/aliments/{r[6]}', values=values))


THING = re.compile(r'(?:pcs|clove|slice|tablespoon|teaspoon|decilitre|fillet|floret|stalk|leaf|ring|cube)\b')


def norway():
    """Norway. Also what a piece or a spoon weighs."""
    names = called('norwegian-food-table')
    for f in json.loads(gzip.decompress((SOURCES/'norwegian-food-table/foods.json.gz').read_bytes()))['foods']:
        values = {names[c['nutrientId']]: (c['quantity'], None) for c in f['constituents'] if c['nutrientId'] in names and c.get('quantity') is not None}
        for ours, theirs in (('energy-kcal', 'calories'), ('energy-kj', 'energy')):
            if f[theirs].get('quantity') is not None:
                values[ours] = (f[theirs]['quantity'], None)
        weighs = {re.sub(r'[()]', '', p['portionName'].replace('pcs', 'piece')): p['quantity'] for p in f['portions'] if p['unit'] == 'g' and p['quantity'] > 0 and THING.match(p['portionName'])}
        yield fill_in(Food('no:' + f['foodId'], f['foodName'].strip(), latin=f.get('latinName') or None, url=f.get('uri'), values=values, weighs=weighs))


def britain():
    """Britain. Three sheets. N = there is some, but nobody knows how much: left out."""
    names, foods = called('cofid'), {}
    for tab in ('1.3 Proximates', '1.4 Inorganics', '1.5 Vitamins'):
        rows = sheet(SOURCES/'cofid/cofid-2021.xlsx', tab)
        column = {n: names[c] for n, c in enumerate(rows[1]) if c in names}
        here = set()
        for r in rows[3:]:
            if not r[0]:
                continue
            code = 'uk:' + r[0]
            if code in here:
                code += '-2'                                 # 13-669 is used for two foods
            here.add(code)
            food = foods.setdefault(code, Food(code, r[1].strip(), r[3]))
            food.values.update({i: v for n, i in column.items() if (v := number(r[n]))})
    yield from map(fill_in, foods.values())


def switzerland():
    """Switzerland. One row per food; also the density of liquids, so a decilitre has a weight."""
    names = called('swiss-food-table')
    rows = sheet(SOURCES/'swiss-food-table/swiss-food-composition-database.xlsx', 'Generic Foods')
    column = {n: names[c] for n, c in enumerate(rows[2]) if c in names}
    at = {c: n for n, c in enumerate(rows[2]) if c}
    for r in rows[3:]:
        if not r[0] or 'per 100g' not in str(r[at['Matrix unit']]):
            continue
        density = number(r[at['Density']])
        yield fill_in(Food(f'ch:{r[0]}', r[at['Name']].strip(), r[at['Category']], values={i: v for n, i in column.items() if (v := number(r[n]))},
                           weighs={'decilitre': round(density[0] * 100, 1)} if density and density[0] else {}))


def germany():
    """Germany. Every nutrient has three columns: the amount, where it comes from (measured, calculated, a book ...) and the reference."""
    names = called('german-food-table')
    text = gzip.decompress((SOURCES/'german-food-table/foods.csv.gz').read_bytes()).decode('utf-8')
    rows = csv.reader(io.StringIO(text))
    column = {}
    for n, heading in enumerate(next(rows)):
        m = re.match(r'(\S+) .*\[(\S+)/100 ?g\]$', heading)
        if m and m[1] in names:
            column[n] = names[m[1]], .001 if (m[2], nutrients()[names[m[1]]]['unit']) == ('µg', 'mg') else 1
    for r in rows:
        values = {}
        for n, (i, size) in column.items():
            v = (0.0, 'trace') if r[n].startswith('<') and not r[n][1:].strip()[:1].isdigit() else number(r[n])        # <LOD, <LOQ: too little to measure
            if v:
                values[i] = (round(v[0] * size, 6), v[1])
        yield fill_in(Food('de:' + r[0], ' '.join(r[2].split()), url='https://blsdb.de/bls', values=values))


def sweden():
    """Sweden. Collected from their public service by pipeline/fetch.py."""
    names = called('swedish-food-table')
    for number_, f in json.loads(gzip.decompress((SOURCES/'swedish-food-table/foods.json.gz').read_bytes())).items():
        values = {}
        for name, (amount, unit, kind) in f['values'].items():
            i = names.get(name) or names.get(f'{name}:{unit}')
            if i and amount is not None:
                values[i] = (max(0.0, amount), 'below' if kind == 'BL' else None)
        yield fill_in(Food('se:' + number_, f['name'].strip(), latin=f.get('latin') or None, values=values))


# In the American table a weight belongs to words. Only these say one thing clearly.
CUP, SPOON, TEASPOON = 2.366, .1479, .0493                   # decilitres
ONE = re.compile(r'(?:(?:large|medium|small|whole|fruit|item|piece|each|clove|slice|stalk|fillet|leaf|spear|pepper|sprig)\b[ ,]*)+$')


def american_weight(amount, words, grams):
    """('1', 'cup, chopped', 160) -> ('cup, chopped', 67.6 grams per decilitre)"""
    words = words.strip().lower()
    for unit, size in (('cup', CUP), ('tbsp', SPOON), ('tablespoon', SPOON), ('tsp', TEASPOON), ('teaspoon', TEASPOON)):
        if re.fullmatch(rf'{unit}s?', words):
            return 'decilitre', grams / amount / size
        if m := re.match(rf'{unit}s?[ ,(]+(chopped|sliced|diced|grated|shredded|whole|ground|crumbled|cubes|pieces|halves|mashed|packed|unpacked|crushed|minced|dry)\b', words):
            return f'decilitre {m[1]}', grams / amount / size
    if re.match(r'can,? (?:drained|total)', words):
        return 'can drained' if 'drained' in words else 'can', grams / amount
    words = re.sub(r'^potato (?=large|medium|small)|(?<=large) \(.*|(?<=small) \(.*|(?<=medium) \(.*', '', words)          # potato medium (2-1/4" to 3-1/4" dia)
    if ONE.match(words):
        thing = next((t for t in ('clove', 'slice', 'stalk', 'fillet', 'leaf', 'spear', 'sprig') if t in words), 'piece')
        size = next((s for s in ('large', 'medium', 'small') if s in words), '')
        return f'{thing} {size}'.strip(), grams / amount
    return None


def usa():
    """The United States, only where Europe has nothing. Big, and strong in what a cup or a piece weighs."""
    names = called('usda-sr-legacy')
    box = zipfile.ZipFile(SOURCES/'usda-sr-legacy/sr-legacy-2018-04.zip')
    top = 'FoodData_Central_sr_legacy_food_csv_2018-04/'
    rows = lambda name: csv.DictReader(io.TextIOWrapper(box.open(top + name), encoding='utf-8'))
    group = {r['id']: r['description'] for r in rows('food_category.csv')}
    foods = {r['fdc_id']: Food('us:' + r['fdc_id'], r['description'], group.get(r['food_category_id']), url=f'https://fdc.nal.usda.gov/food-details/{r["fdc_id"]}/nutrients') for r in rows('food.csv')}
    extra = {}                                               # needed for a calculation, not a nutrient of ours
    for r in rows('food_nutrient.csv'):
        if r['nutrient_id'] in names:
            foods[r['fdc_id']].values[names[r['nutrient_id']]] = (float(r['amount']), None)
        elif r['nutrient_id'] in ('1005', '1108', '1120'):   # carbohydrate with fibre, alpha-carotene, cryptoxanthin
            extra[r['fdc_id'], r['nutrient_id']] = float(r['amount'])
    for r in rows('food_portion.csv'):
        words = r['modifier'] or r['portion_description']
        if (amount := float(r['amount'] or 0)) and (got := american_weight(amount, words, float(r['gram_weight']))):
            foods[r['fdc_id']].weighs.setdefault(got[0], round(got[1], 1))
    for i, f in foods.items():
        v, more = f.values, lambda n: extra.get((i, n))
        if more('1005') is not None and 'fibre' in v:
            v['carbohydrate'] = (round(max(0, more('1005') - v['fibre'][0]), 2), 'calculated')
        if 'retinol' in v and 'beta-carotene' in v:          # retinol equivalents: beta-carotene counts for 1/6, the other two for 1/12
            v['vitamin-a'] = (round(v['retinol'][0] + v['beta-carotene'][0] / 6 + ((more('1108') or 0) + (more('1120') or 0)) / 12, 1), 'calculated')
        yield fill_in(f)


def believable(table, read_foods):
    """The same reader, without the numbers that data/links/never-values.csv calls wrong"""
    def foods():
        with (LINKS/'never-values.csv').open(encoding='utf-8') as f:
            wrong = {(r['food_code'], r['nutrient']): False for r in csv.DictReader(l for l in f if not l.startswith('#')) if r['table'] == table}      # -> did it take something away?
        for food in read_foods():
            bare = food.code.removeprefix(PREFIX[table])
            for (code, nutrient) in wrong:
                if code in ('', bare) and food.values.pop(nutrient, None) is not None:
                    wrong[code, nutrient] = True
            yield food
        if idle := [f'{code or "every food"}, {nutrient}' for (code, nutrient), done in wrong.items() if not done]:
            raise SystemExit(f'data/links/never-values.csv, {table}: takes nothing away for {"; ".join(idle)}. Is the name right, or did the table repair it?')
    return foods


# The order is the order of preference: French first (most nutrients), the rest of Europe next, America last.
_ALL = {'ciqual': ciqual, 'german-food-table': germany, 'norwegian-food-table': norway, 'cofid': britain, 'swiss-food-table': switzerland, 'swedish-food-table': sweden, 'usda-sr-legacy': usa}
READERS = {t: believable(t, _ALL[t]) for t in TABLES if t in _ALL or exit(f'{t} is in TABLES (engine/knowledge.py) but has no reader in pipeline/tables.py')}                                  # the order is in engine/knowledge.py
PREFIX = {'ciqual': '', 'german-food-table': 'de:', 'norwegian-food-table': 'no:', 'cofid': 'uk:', 'swiss-food-table': 'ch:', 'swedish-food-table': 'se:', 'usda-sr-legacy': 'us:'}
