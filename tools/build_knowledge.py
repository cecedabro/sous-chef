#!/usr/bin/env python3
"""Build data/knowledge.db from the text files and datasets in this repo. Usage: python3 tools/build_knowledge.py [--missing]

Every dataset has a card in data/sources/<id>/source.yaml. Its files are checked first and never changed.
"""
import collections, csv, gzip, hashlib, json, math, re, sqlite3, sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine.matching import Matcher, ingredient_lines, key, load_list      # noqa: E402
from engine import mixes                                                  # noqa: E402
from engine.methods import Methods                                         # noqa: E402

SCHEMA, DB = ROOT/'data/schema.sql', ROOT/'data/knowledge.db'
RECIPES, SOURCES = ROOT/'catalogue/recipes/index.jsonl', ROOT/'data/sources'
CARD = ('id', 'name', 'makers', 'url', 'licence', 'retrieved', 'kind', 'gives', 'limits', 'files')
SENSES = ('sweet', 'sour', 'bitter', 'umami', 'salt', 'fat')

def load_sources():
    """Read and check every source card. A missing field or a changed file stops the build."""
    cards, errors = [], []
    for f in sorted(SOURCES.glob('*/source.yaml')):
        c = yaml.safe_load(f.read_text(encoding='utf-8'))
        errors += [f'{f.parent.name}: "{k}" is missing' for k in CARD if c.get(k) in (None, '')]
        if c.get('id') != f.parent.name: errors.append(f'{f.parent.name}: the id must be the folder name')
        if c.get('kind') not in ('measured', 'counted', 'written'): errors.append(f'{f.parent.name}: unknown kind')
        for name, want in (c.get('files') or {}).items():
            p = f.parent/name
            if not p.exists(): errors.append(f'{f.parent.name}: {name} is missing')
            elif hashlib.sha256(p.read_bytes()).hexdigest() != want: errors.append(f'{f.parent.name}: {name} was changed')
        listed = set(c.get('files') or {}) | {'source.yaml'}
        errors += [f'{f.parent.name}: {p.name} is not on the card' for p in f.parent.iterdir() if p.name not in listed and p.name != '.DS_Store']
        cards.append(c)
    if errors: sys.exit('\n'.join(errors))
    return cards

def add_taste(db):
    """The Dutch taste database: all foods, and the link to our ingredients."""
    src = 'dutch-taste-database'
    for r in csv.DictReader((SOURCES/src/'database.csv').open(encoding='utf-8-sig')):
        db.execute('INSERT INTO taste_food VALUES (?,?,?,?,?,?,?)', (r['Food_code'], r['Product_description_EN'], r['Product_description_NL'], r['Product_brand'], r['Food_group_EN'], r['Preparation_method'], src))
        db.executemany('INSERT INTO taste_score VALUES (?,?,?,?,?)', [(r['Food_code'], s, float(r['m_'+s]), float(r['sd_'+s]) if r['sd_'+s] else None, int(r['no_'+s]) if r['no_'+s] else None) for s in SENSES if r['m_'+s] != ''])
    rows = csv.DictReader(l for l in (ROOT/f'data/links/{src}.csv').open(encoding='utf-8') if not l.startswith('#'))
    db.executemany('INSERT INTO taste_link VALUES (?,?,?)', [(r['ingredient'], r['state'], r['food_code']) for r in rows])

def add_nutrition(db):
    """The French CIQUAL table: all foods and nutrients, and the link to our ingredients."""
    import openpyxl, warnings
    warnings.simplefilter('ignore')         # openpyxl complains about the header of the original file
    rows = list(openpyxl.load_workbook(SOURCES/'ciqual/ciqual-2025-en.xlsx', read_only=True).worksheets[0].iter_rows(values_only=True)); head = rows[0]
    cols = {}
    for n in range(9, 83):
        text = ' '.join(head[n].replace('(vitamine E)(', '(').split()); m = re.match(r'(.*?) ?\((kJ|kcal|g|mg|µg) 100 ?m?g\)$', text)
        if not m: sys.exit(f'CIQUAL: I cannot read the heading "{text}"')
        cols[n] = (re.sub(r'[^a-z0-9]+', '-', f'{m[1]} {m[2] if m[2] in ("kJ", "kcal") else ""}'.lower()).strip('-'), m[1].rstrip(','), m[2])
    db.executemany('INSERT INTO nutrient VALUES (?,?,?,?)', [(*c, n) for n, c in cols.items()])
    for r in rows[1:]:
        db.execute('INSERT INTO nutrition_food VALUES (?,?,?,?)', (str(r[6]), r[7], r[3], 'ciqual'))
        for n, (i, _, _) in cols.items():
            v = str(r[n] if r[n] is not None else '-').strip().replace(',', '.')
            if v in ('-', ''): continue
            note = 'trace' if v == 'traces' else 'below' if v.startswith('<') else None
            db.execute('INSERT INTO nutrition_value VALUES (?,?,?,?)', (str(r[6]), i, 0 if note == 'trace' else float(v.lstrip('< ')), note))
    add_nutrition_links(db, 'ciqual')

def add_nutrition_links(db, src, prefix=''):
    rows = csv.DictReader(l for l in (ROOT/f'data/links/{src}.csv').open(encoding='utf-8') if not l.startswith('#'))
    db.executemany('INSERT INTO nutrition_link VALUES (?,?,?,?)', [(r['ingredient'], r['state'], prefix + r['food_code'], r['match']) for r in rows])

# The other tables use other names for the same nutrient. Left: theirs, right: ours (from CIQUAL). A nutrient that is counted in another way is left out.
NORWAY = {'Vann': 'water', 'Fett': 'fat', 'Mettet': 'fa-saturated', 'Enumet': 'fa-mono', 'Flerum': 'fa-poly', 'Kolest': 'cholesterol', 'Karbo': 'carbohydrate', 'Stivel': 'starch', 'Mono+Di': 'sugars', 'Fiber': 'fibres', 'Protein': 'protein',
          'NaCl': 'salt', 'Alko': 'alcohol', 'Vit A RE': 'vitamin-a-activity-retinol-equivalent', 'Retinol': 'retinol', 'B-karo': 'beta-carotene', 'Vit D': 'vitamin-d', 'Vit E': 'vitamin-e', 'Vit B1': 'vitamin-b1-or-thiamin',
          'Vit B2': 'vitamin-b2-or-riboflavin', 'Niacin': 'vitamin-b3-or-niacin', 'Vit B6': 'vitamin-b6', 'Folat': 'vitamin-b9-or-total-folates', 'Vit B12': 'vitamin-b12', 'Vit C': 'vitamin-c', 'Ca': 'calcium', 'Fe': 'iron', 'Na': 'sodium',
          'K': 'potassium', 'Mg': 'magnesium', 'Zn': 'zinc', 'Se': 'selenium', 'Cu': 'copper', 'P': 'phosphorus', 'I': 'iodine'}
COFID = {'WATER': 'water', 'PROT': 'protein', 'FAT': 'fat', 'CHO': 'carbohydrate', 'KCALS': 'energy-regulation-eu-no-1169-2011-kcal', 'KJ': 'energy-regulation-eu-no-1169-2011-kj', 'STAR': 'starch', 'TOTSUG': 'sugars', 'ALCO': 'alcohol',
         'AOACFIB': 'fibres', 'SATFOD': 'fa-saturated', 'MONOFOD': 'fa-mono', 'POLYFOD': 'fa-poly', 'CHOL': 'cholesterol', 'NA': 'sodium', 'K': 'potassium', 'CA': 'calcium', 'MG': 'magnesium', 'P': 'phosphorus', 'FE': 'iron', 'CU': 'copper',
         'ZN': 'zinc', 'CL': 'chloride', 'MN': 'manganese', 'SE': 'selenium', 'I': 'iodine', 'RET': 'retinol', 'RETEQU': 'vitamin-a-activity-retinol-equivalent', 'VITD': 'vitamin-d', 'VITE': 'vitamin-e', 'VITK1': 'vitamin-k1',
         'THIA': 'vitamin-b1-or-thiamin', 'RIBO': 'vitamin-b2-or-riboflavin', 'NIAC': 'vitamin-b3-or-niacin', 'VITB6': 'vitamin-b6', 'VITB12': 'vitamin-b12', 'FOLT': 'vitamin-b9-or-total-folates', 'PANTO': 'vitamin-b5-or-pantothenic-acid', 'VITC': 'vitamin-c'}
THING = re.compile(r'(?:pcs|clove|slice|tablespoon|teaspoon|decilitre|fillet|floret|stalk|leaf|ring|cube)\b')

def add_norway(db):
    """Norwegian table: foods, nutrients, and what a piece or a spoon weighs."""
    src = 'norwegian-food-table'; foods = json.loads(gzip.decompress((SOURCES/src/'foods.json.gz').read_bytes()))['foods']; by = {'no:' + f['foodId']: f for f in foods}
    for code, f in by.items():
        db.execute('INSERT INTO nutrition_food VALUES (?,?,?,?)', (code, f['foodName'].strip(), None, src))
        for c, n in ((f['calories'], 'energy-regulation-eu-no-1169-2011-kcal'), (f['energy'], 'energy-regulation-eu-no-1169-2011-kj'), *((c, NORWAY.get(c['nutrientId'])) for c in f['constituents'])):
            if n and c.get('quantity') is not None: db.execute('INSERT INTO nutrition_value VALUES (?,?,?,NULL)', (code, n, c['quantity']))
    add_nutrition_links(db, src, 'no:')
    for i, code in db.execute("SELECT ingredient_id, code FROM nutrition_link WHERE code LIKE 'no:%' AND match = 'same' ORDER BY ingredient_id, state = 'raw' DESC, state = 'as-sold' DESC, state").fetchall():
        for p in by[code]['portions']:
            if p['unit'] == 'g' and p['quantity'] > 0 and THING.match(p['portionName']): db.execute('INSERT OR IGNORE INTO portion VALUES (?,?,?,?)', (i, p['portionName'].replace('pcs', 'piece'), p['quantity'], code))

def add_cofid(db):
    """British table: three sheets. N = there is some but nobody knows how much: left out."""
    import openpyxl
    book = openpyxl.load_workbook(SOURCES/'cofid/cofid-2021.xlsx', read_only=True); seen = set()
    for sheet in ('1.3 Proximates', '1.4 Inorganics', '1.5 Vitamins'):
        rows = list(book[sheet].iter_rows(values_only=True)); cols = {n: COFID[c] for n, c in enumerate(rows[1]) if c in COFID}
        here = set()
        for r in rows[3:]:
            if not r[0]: continue
            code = 'uk:' + r[0]
            if code in here: code += '-2'          # 13-669 is used for two foods
            here.add(code)
            if code not in seen: seen.add(code); db.execute('INSERT INTO nutrition_food VALUES (?,?,?,?)', (code, r[1].strip(), r[3], 'cofid'))
            for n, nutrient in cols.items():
                v = str(r[n] if r[n] is not None else 'N').strip()
                if v in ('N', ''): continue
                db.execute('INSERT INTO nutrition_value VALUES (?,?,?,?)', (code, nutrient, 0 if v == 'Tr' else max(0, float(v)), 'trace' if v == 'Tr' else None))
    add_nutrition_links(db, 'cofid', 'uk:')

ALLERGEN = {'gluten': 'gluten', 'crustaceans': 'crustacean', 'eggs': 'egg', 'fish': 'fish', 'peanuts': 'peanut', 'soybeans': 'soy', 'milk': 'milk', 'nuts': 'nut', 'celery': 'celery', 'mustard': 'mustard', 'sesame-seeds': 'sesame',
            'sulphur-dioxide-and-sulphites': 'sulphite', 'lupin': 'lupin', 'molluscs': 'mollusc'}
def read_taxonomy():
    """Open Food Facts: one block per ingredient, "< en: parent" above its names, "name:en: value" below. Properties go down to the children."""
    entry, by_name = {}, {}
    for block in re.split(r'\n\s*\n', gzip.decompress((SOURCES/'open-food-facts/ingredients.txt.gz').read_bytes()).decode('utf-8')):
        e = {'parents': []}
        for line in block.split('\n'):
            if line.startswith('<'): e['parents'].append(line[1:].split(':', 1)[1].strip())
            elif m := re.match(r'([a-z_0-9]+(?::[a-z]+)?): *(.*)', line): e.setdefault(m[1], m[2].strip())
        if 'en' not in e: continue
        e['names'] = [x.strip() for x in e['en'].split(',')]; entry[e['names'][0]] = e
        for x in e['names']: by_name.setdefault(x.lower(), e)
    def up(e, what, seen=()):
        """The value of this ingredient, or else of its nearest parent."""
        if e.get(what): return e[what]
        for p in e['parents']:
            q = by_name.get(p.lower())
            if q and p not in seen and (v := up(q, what, (*seen, p))): return v
    return entry, up

def add_open_food_facts(db, alias):
    """A second opinion on our draft: the allergen, and vegan or vegetarian. Never used to call something free from."""
    entry, up = read_taxonomy(); src = 'open-food-facts'; ours = {}
    for e in entry.values():
        for x in e['names'][:3]:
            i = alias.get((key(x), 'en'))
            if i: ours.setdefault(i, e); break
    draft = {(i, a) for i, a in db.execute('SELECT ingredient_id, allergen FROM allergen')}; parents = collections.defaultdict(list); new = []
    for a, b in db.execute("SELECT from_id, to_id FROM relation WHERE type = 'kind_of'"): parents[a].append(b)
    def has(i, a): return (i, a) in draft or any(has(p, a) for p in parents[i])
    for i, e in ours.items():
        for a in re.findall(r'en:([a-z-]+)', up(e, 'allergens:en') or ''):
            a = ALLERGEN.get(a)
            if not a: continue
            if (i, a) in draft: db.execute('UPDATE allergen SET source_id = ? WHERE ingredient_id = ? AND allergen = ?', (src, i, a))
            else:
                known = has(i, a)
                if not known: new.append(f'{i}: {a}')
                db.execute('INSERT INTO allergen VALUES (?,?,?,?)', (i, a, 'contains' if known else 'may_contain', src))       # only they say so: read the label
        for d in ('vegan', 'vegetarian'):
            v = up(e, d + ':en')
            if v in ('yes', 'no', 'maybe'): db.execute('INSERT INTO diet VALUES (?,?,?,?)', (i, d, v, src))
    print(f'Open Food Facts knows {len(ours)} of our ingredients; allergens that only they name (now "read the label"): {", ".join(new) or "none"}')

def add_identity(db):
    """Wikidata: what it is, its Latin name, and whether our Dutch name is right."""
    items = json.loads((SOURCES/'wikidata/items.json').read_text(encoding='utf-8'))
    dutch = collections.defaultdict(set)
    for n, i in db.execute("SELECT name, ingredient_id FROM alias WHERE lang = 'nl'"): dutch[i].add(n)
    for r in csv.DictReader(l for l in (ROOT/'data/links/wikidata.csv').open(encoding='utf-8') if not l.startswith('#')):
        if not r['item']: continue
        x = items[r['item']]; nl = [n for n in (x['nl'], x['article_nl'], *x['also_nl']) if n]
        same = None if not nl else 'confirmed' if {key(re.sub(r' \(.*', '', n)) for n in nl} & dutch[r['ingredient']] else 'differs'
        db.execute('INSERT INTO identity VALUES (?,?,?,?,?,?,?,?,?)', (r['ingredient'], r['item'], x['en'], x['description'], x['latin'] if (x['latin'] or 'a')[0].isupper() else None, x['article_en'], x['article_nl'], same, 'wikidata'))

def add_mixes(db, alias):
    """From our recipes (with amounts) and from the Wikipedia articles in catalogue/mixes (names only)."""
    n = 0
    for rid, title, file in db.execute("SELECT id, title, file FROM recipe WHERE category IN ('Spice mix recipes', 'Marinade recipes')").fetchall():
        lines = db.execute("SELECT ingredient_id, text FROM recipe_line JOIN recipe_line_ingredient USING (recipe_id, pos) WHERE recipe_id = ? AND match = 'sure'", (rid,)).fetchall()
        items = list(dict.fromkeys(i for i, _ in lines)); share = mixes.shares(lines); all_known = len({t for _, t in lines}) == db.execute('SELECT count(*) FROM recipe_line WHERE recipe_id = ?', (rid,)).fetchone()[0]
        if len(items) < 2: continue
        db.execute("INSERT INTO mix VALUES (?,?,'recipe',?,'wikibooks')", (rid, title, 'catalogue/' + file)); n += 1
        db.executemany('INSERT INTO mix_ingredient VALUES (?,?,?)', [(rid, i, round(share[i], 4) if all_known and i in share else None) for i in items])
    names, group = {a: i for (a, l), i in alias.items() if l == 'en'}, dict(db.execute('SELECT id, grp FROM ingredient'))
    for f in sorted((ROOT/'catalogue/mixes').glob('*.md')):
        if f.stem == 'README': continue
        text = f.read_text(encoding='utf-8'); items = mixes.named_in(text, names, group)
        if len(items) < 2: continue
        db.execute("INSERT INTO mix VALUES (?,?,'article',?,'wikipedia-food')", ('w/' + f.stem, re.search(r'^# (.+)$', text, re.M)[1], f'catalogue/mixes/{f.name}')); n += 1
        db.executemany('INSERT INTO mix_ingredient VALUES (?,?,NULL)', [('w/' + f.stem, i) for i in items])
    print(f'{n} mixes')

def main():
    cards = load_sources(); ing, alias, rel, allerg = load_list(); methods = Methods()
    DB.unlink(missing_ok=True); db = sqlite3.connect(DB); db.executescript(SCHEMA.read_text())
    db.executemany('INSERT INTO source VALUES (?,?,?,?,?,?,?,?)', [(c['id'], c['name'], c['makers'], c['url'], c['licence'], c['kind'], c['gives'].strip(), c['limits'].strip()) for c in cards])
    db.executemany('INSERT INTO ingredient(id,name_en,name_nl,grp,storage) VALUES (?,?,?,?,?)', ing)
    db.executemany('INSERT INTO alias VALUES (?,?,?)', [(n, l, i) for (n, l), i in alias.items()])
    db.executemany('INSERT INTO relation VALUES (?,?,?)', rel)
    db.executemany('INSERT INTO allergen(ingredient_id, allergen, level) VALUES (?,?,?)', allerg)
    M = Matcher(alias); stat = collections.Counter(); miss = collections.Counter(); use = collections.Counter(); pair = collections.Counter(); n = 0; ids = set()
    for r in map(json.loads, RECIPES.open(encoding='utf-8')):
        rid = re.sub(r'^recipes/|\.md$', '', r['file'])
        if rid in ids: sys.exit(f'recipe {rid} appears twice')
        ids.add(rid)
        db.execute('INSERT INTO recipe VALUES (?,?,?,?,?,?,?,?,?)', (rid, r['title'], r['file'], r.get('category'), r.get('servings'), r.get('time'), r.get('quality'), 'wikibooks', r['source']))
        db.executemany('INSERT INTO recipe_cuisine VALUES (?,?)', [(rid, c) for c in dict.fromkeys(r.get('cuisines', []))])
        steps = (ROOT/'catalogue'/r['file']).read_text(encoding='utf-8')
        db.executemany('INSERT INTO recipe_method VALUES (?,?)', [(rid, x) for x in methods.in_recipe(steps)])
        sure = set()
        for pos, text in enumerate(ingredient_lines(r.get('ingredients', []))):
            hits, how = M.line(text); stat[how] += 1
            if how != 'sure': miss[key(text)] += 1
            db.execute('INSERT INTO recipe_line VALUES (?,?,?,?)', (rid, pos, text, how))
            db.executemany('INSERT INTO recipe_line_ingredient VALUES (?,?,?)', [(rid, pos, h) for h in hits])
            if how == 'sure': sure |= set(hits)
        n += 1; use.update(sure)
        s = sorted(sure); pair.update((a, b) for i, a in enumerate(s) for b in s[i + 1:])
    # normalised pointwise mutual information: 0 = chance, 1 = always together. Needs 3 recipes, else it is noise.
    for (a, b), c in pair.items():
        if c < 3: continue
        v = math.log(c * n / (use[a] * use[b])) / -math.log(c / n)
        db.execute('INSERT INTO pairing VALUES (?,?,?,?,?)', (a, b, 'wikibooks', round(v, 4), c))
    d = SOURCES/'flavorgraph'; node = {}
    for r in csv.DictReader((d/'nodes_191120.csv').open(encoding='utf-8')):
        if r['node_type'] == 'ingredient':
            h, how = M.line(r['name'].replace('_', ' '))
            if how == 'sure' and len(h) == 1: node[r['node_id']] = h[0]
    best = {}
    for e in csv.DictReader((d/'edges_191120.csv').open(encoding='utf-8')):
        a, b = node.get(e['id_1']), node.get(e['id_2'])
        if e['edge_type'] == 'ingr-ingr' and a and b and a != b:
            k = (min(a, b), max(a, b)); best[k] = max(best.get(k, 0), float(e['score']))
    db.executemany("INSERT INTO pairing VALUES (?,?,'flavorgraph',?,NULL)", [(a, b, round(v, 4)) for (a, b), v in best.items()])
    print(f'FlavorGraph: {len(node)} of its names map to {len(set(node.values()))} ingredients, {len(best)} links')
    add_taste(db); add_nutrition(db); add_norway(db); add_cofid(db); add_open_food_facts(db, alias); add_identity(db); add_mixes(db, alias)
    db.commit(); bad = db.execute('PRAGMA foreign_key_check').fetchall()
    if bad: sys.exit(f'broken links: {bad[:5]}')
    tot = sum(stat.values())
    print(f'{len(ing)} ingredients, {len(alias)} names, {len(rel)} relations; {n} recipes, {tot} lines: ' + ', '.join(f'{k} {v} ({v/tot:.1%})' for k, v in stat.most_common()))
    if '--missing' in sys.argv: print(' | '.join(f'{k} {v}' for k, v in miss.most_common(250)))
    db.execute('VACUUM'); db.close()

if __name__ == '__main__': main()
