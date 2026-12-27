"""Is the database right? Every check says what it found. `wrong` stops the update, `look` is a list for a person."""
import collections, sqlite3
from .build import DB

# What a person may see. Below this the update stops, so a new version of a source can never quietly take things away.
AT_LEAST = {'ingredients': 1700, 'with a nutrition profile of their own': 1050, 'with a weight for a piece or a spoon': 500, 'with a number in Wikidata': 1200, 'recipes': 4100, 'recipes with steps we can read': 4100, 'recipes that name a kitchen tool': 2100, 'cuisines on the map': 120,
            'in the season calendar': 20, 'on the list of EFSA': 80, 'with a footprint': 480, 'with a measured taste': 120, 'with vegan or vegetarian known': 1150, 'with an allergen that a source confirms': 200}


def coverage(db):
    one = lambda q: db.execute(q).fetchone()[0]
    count = lambda table, column='ingredient_id': one(f'SELECT count(DISTINCT {column}) FROM {table}')
    return {
        'ingredients': one('SELECT count(*) FROM ingredient'),
        'with a nutrition profile of their own': count('nutrition_link'),
        'with a weight for a piece or a spoon': count('portion'),
        'with a number in Wikidata': count('identity'),
        'with numbers in other databases': count('external_id'),
        'with a page in the open cookbook': count('guide'),
        'with something that can replace it': count('substitute', 'from_id'),
        'in the season calendar': count('season'),
        'on the list of EFSA': count('botanical'),
        'with a footprint': count('footprint_link'),
        'with a measured taste': count('taste_link'),
        'with vegan or vegetarian known': count('diet'),
        'with an allergen that a source confirms': one('SELECT count(DISTINCT ingredient_id) FROM allergen WHERE source_id IS NOT NULL'),
        'recipes': one('SELECT count(*) FROM recipe'),
        'recipes with steps we can read': count('recipe_work', 'recipe_id'),
        'recipes that name a kitchen tool': count('recipe_tool', 'recipe_id'),
        'recipes that name a pan or tray that matters': count('recipe_vessel', 'recipe_id'),
        'recipes with nutrition in one serving': one('SELECT count(*) FROM recipe_serving WHERE why IS NULL'),
        'cuisines on the map': count('cuisine_place', 'cuisine'),
        'claims with a source': one("SELECT count(*) FROM claim WHERE source_id <> 'our own draft'"),
    }


def impossible(db):
    """Foods with more than 100 g in 100 g, or energy that does not fit what is in it (Regulation 1169/2011: 4, 4, 9, 7 and 2 kcal per gram)."""
    values = collections.defaultdict(dict)
    parts = ('water', 'protein', 'fat', 'carbohydrate', 'fibre', 'alcohol', 'energy-kcal')
    for code, n, a in db.execute(f'SELECT code, nutrient, amount FROM nutrition_value WHERE nutrient IN ({",".join("?" * len(parts))})', parts):
        values[code][n] = a
    out = []
    for code, name, source, ingredient in db.execute('SELECT code, name_en, source_id, ingredient_id FROM nutrition_link JOIN nutrition_food USING (code) ORDER BY ingredient_id, code'):
        v = values[code]
        if {'protein', 'fat', 'carbohydrate'} <= set(v):
            total = sum(v.get(p, 0) for p in parts[:-1])
            if total > (113 if source == 'cofid' else 106):                 # the British count starch as sugar, that is 10% more
                out.append((ingredient, name, source, f'{total:.0f} g in 100 g'))
            energy = 4 * v['protein'] + 9 * v['fat'] + 4 * v['carbohydrate'] + 2 * v.get('fibre', 0) + 7 * v.get('alcohol', 0)
            if 'energy-kcal' in v and abs(energy - v['energy-kcal']) > max(25, .25 * v['energy-kcal']) and source != 'cofid':
                out.append((ingredient, name, source, f'{v["energy-kcal"]:.0f} kcal, but the parts make {energy:.0f}'))
    return out


def most_wanted(db, table, n=30):
    """The ingredients that most recipes use and that have nothing in this table"""
    return db.execute(f'''SELECT i.id, count(DISTINCT l.recipe_id) AS used FROM ingredient i JOIN recipe_line_ingredient l ON l.ingredient_id = i.id
        WHERE i.id NOT IN (SELECT ingredient_id FROM {table}) GROUP BY i.id ORDER BY used DESC, i.id LIMIT ?''', (n,)).fetchall()


def check(path=DB):
    """-> (coverage, what is wrong, what to look at)"""
    db = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    have = coverage(db)
    wrong = [f'only {have[k]} {k}, there should be at least {v}' for k, v in AT_LEAST.items() if have[k] < v]
    lonely = db.execute("SELECT count(*) FROM claim LEFT JOIN source ON source.id = source_id WHERE source.id IS NULL AND source_id <> 'our own draft'").fetchone()[0]
    if lonely:
        wrong.append(f'{lonely} claims name a source that has no card')
    return have, wrong, {'numbers that cannot be right': impossible(db), 'no nutrition': most_wanted(db, 'nutrition_link'), 'no weight': most_wanted(db, 'portion'), 'no Wikidata number': most_wanted(db, 'identity')}
