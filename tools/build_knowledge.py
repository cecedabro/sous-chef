#!/usr/bin/env python3
"""Build data/knowledge.db from the text files and datasets in this repo. Usage: python3 tools/build_knowledge.py [--missing]

Every dataset has a card in data/sources/<id>/source.yaml. Its files are checked first and never changed.
"""
import collections, csv, hashlib, json, math, re, sqlite3, sys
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
    links = csv.DictReader(l for l in (ROOT/'data/links/ciqual.csv').open(encoding='utf-8') if not l.startswith('#'))
    db.executemany('INSERT INTO nutrition_link VALUES (?,?,?,?)', [(r['ingredient'], r['state'], r['food_code'], r['match']) for r in links])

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
    db.executemany('INSERT INTO allergen VALUES (?,?,?)', allerg)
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
    add_taste(db); add_nutrition(db); add_mixes(db, alias)
    db.commit(); bad = db.execute('PRAGMA foreign_key_check').fetchall()
    if bad: sys.exit(f'broken links: {bad[:5]}')
    tot = sum(stat.values())
    print(f'{len(ing)} ingredients, {len(alias)} names, {len(rel)} relations; {n} recipes, {tot} lines: ' + ', '.join(f'{k} {v} ({v/tot:.1%})' for k, v in stat.most_common()))
    if '--missing' in sys.argv: print(' | '.join(f'{k} {v}' for k, v in miss.most_common(250)))
    db.execute('VACUUM'); db.close()

if __name__ == '__main__': main()
