"""Write data/knowledge.db from the text files and datasets in this repo. Every table is explained in data/schema.sql.

The database is thrown away and made again each time, so nothing can be in it that is not in a file you can read.
"""
import collections, csv, gzip, json, math, re, sqlite3
import yaml
from engine import mixes
from engine.matching import Matcher, ingredient_lines, key, load_list
from engine.methods import Methods
from . import botanicals, cards, check_links, footprint, guides, link, season, tables
from .cards import LINKS, ROOT, SOURCES

SCHEMA, DB = ROOT/'data/schema.sql', ROOT/'data/knowledge.db'
RECIPES = ROOT/'catalogue/recipes/index.jsonl'
SENSES = ('sweet', 'sour', 'bitter', 'umami', 'salt', 'fat')


def add_taste(db):
    """The Dutch taste database: all foods, and the link to our ingredients."""
    src = 'dutch-taste-database'
    for r in csv.DictReader((SOURCES/src/'database.csv').open(encoding='utf-8-sig')):
        db.execute('INSERT INTO taste_food VALUES (?,?,?,?,?,?,?)', (r['Food_code'], r['Product_description_EN'], r['Product_description_NL'], r['Product_brand'], r['Food_group_EN'], r['Preparation_method'], src))
        db.executemany('INSERT INTO taste_score VALUES (?,?,?,?,?)', [(r['Food_code'], s, float(r['m_'+s]), float(r['sd_'+s]) if r['sd_'+s] else None, int(r['no_'+s]) if r['no_'+s] else None) for s in SENSES if r['m_'+s] != ''])
    rows = csv.DictReader(l for l in (ROOT/f'data/links/{src}.csv').open(encoding='utf-8') if not l.startswith('#'))
    db.executemany('INSERT INTO taste_link VALUES (?,?,?)', [(r['ingredient'], r['state'], r['food_code']) for r in rows])


def add_nutrition(db, foods, alias, group, log):
    """All food tables, and the links to our ingredients: by hand first, then by name."""
    db.executemany('INSERT INTO nutrient VALUES (?,?,?,?,?,?)', [(i, n['en'], n['nl'], n['unit'], n['group'], pos) for pos, (i, n) in enumerate(tables.nutrients().items())])
    for t, some in foods.items():
        db.executemany('INSERT INTO nutrition_food VALUES (?,?,?,?,?)', [(f.code, f.name, f.group, t, f.url) for f in some])
        db.executemany('INSERT INTO nutrition_value VALUES (?,?,?,?)', [(f.code, n, v, note) for f in some for n, (v, note) in f.values.items()])
        db.executemany("INSERT INTO nutrition_link VALUES (?,?,?,?,'hand')", link.by_hand(t))
    auto, dropped = link.by_name(foods, alias, group)
    link.write(auto)
    for links in auto.values():
        db.executemany("INSERT INTO nutrition_link VALUES (?,?,?,'same','name')", [(i, state, code) for i, state, code, _ in links])
    log['links by name'] = {t: len(x) for t, x in auto.items()}
    log['links thrown away'] = dropped


def add_portions(db, foods):
    """What one piece or a decilitre weighs. European tables first; the American one fills the holes."""
    by, order = {f.code: f for some in foods.values() for f in some}, {t: n for n, t in enumerate(foods)}
    wrong = {(r['ingredient'], r['unit'], r['grams']) for r in link.read(LINKS/'never-weights.csv')}
    links = db.execute("SELECT ingredient_id, state, code, source_id, how FROM nutrition_link JOIN nutrition_food USING (code) WHERE match = 'same'").fetchall()
    for i, state, code, source, how in sorted(links, key=lambda r: (r[0], order[r[3]], r[1] != 'raw', r[1] != 'as-sold', r[1], r[4], r[2])):
        if state in ('raw', 'as-sold', 'dried'):
            db.executemany('INSERT OR IGNORE INTO portion VALUES (?,?,?,?)', [(i, unit, g, code) for unit, g in by[code].weighs.items() if not {(i, unit, ''), (i, unit, f'{g:g}')} & wrong])


def add_footprints(db, alias):
    dutch, french = list(footprint.rivm()), list(footprint.agribalyse())
    db.executemany('INSERT INTO footprint_food VALUES (?,?,?,?,?,?,?,?)', [(f.code, f.name, f.name_nl, f.co2, f.land, f.water, f.stage, f.source) for f in dutch + french])
    ciqual = db.execute("SELECT ingredient_id, state, code, match FROM nutrition_link JOIN nutrition_food USING (code) WHERE source_id = 'ciqual' ORDER BY ingredient_id, state <> 'raw', state <> 'as-sold', code").fetchall()
    db.executemany('INSERT INTO footprint_link VALUES (?,?,?)', footprint.link(dutch, french, ciqual, alias))


def add_guides(db, alias):
    found = guides.read(alias)
    db.executemany("INSERT INTO guide VALUES (?,?,?,?,?,?,'wikibooks')", [(g.ingredient, g.topic, g.text, g.file, g.url, g.revision) for g in found])
    db.executemany("INSERT INTO substitute VALUES (?,?,?,'wikibooks',?)", [(a, b, text, g.url) for a, b, text, g in guides.swaps(found, Matcher(alias))])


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

def add_open_food_facts(db, alias, log):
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
    strict_diet(db)
    log['open food facts'] = (f'Open Food Facts knows {len(ours)} of our ingredients; allergens that only they name (now "read the label"): {", ".join(new) or "none"}')

FROM_ANIMALS = {'fish', 'crustacean', 'mollusc'}
NOT_VEGETARIAN = {'parmesan': 'made with rennet from calves, always (the rules of the protected name)'}


def strict_diet(db):
    """The strictest answer wins: with milk, egg, fish, crab or mussel in it nothing is vegan, and with the last three nothing is vegetarian."""
    level = {'yes': 2, 'maybe': 1, 'no': 0}
    have = {(i, d): v for i, d, v in db.execute('SELECT ingredient_id, diet, answer FROM diet')}
    cap = {(i, 'vegetarian'): 'no' for i in NOT_VEGETARIAN}
    for i, a, how in db.execute('SELECT ingredient_id, allergen, level FROM allergen').fetchall():
        for d, bad in (('vegan', FROM_ANIMALS | {'milk', 'egg'}), ('vegetarian', FROM_ANIMALS)):
            if a in bad and cap.get((i, d)) != 'no':
                cap[i, d] = 'no' if how == 'contains' else 'maybe'
    for (i, d), most in cap.items():
        if (i, d) not in have:
            db.execute("INSERT INTO diet VALUES (?,?,?,'our own draft')", (i, d, most))
        elif level[most] < level[have[i, d]]:
            db.execute("UPDATE diet SET answer = ?, source_id = 'our own draft' WHERE ingredient_id = ? AND diet = ?", (most, i, d))


def add_identity(db):
    """Wikidata: what it is, its Latin name, and whether our Dutch name is right."""
    items = json.loads((SOURCES/'wikidata/items.json').read_text(encoding='utf-8'))
    dutch = collections.defaultdict(set)
    for n, i in db.execute("SELECT name, ingredient_id FROM alias WHERE lang = 'nl'"): dutch[i].add(n)
    for r in csv.DictReader(l for l in (ROOT/'data/links/wikidata.csv').open(encoding='utf-8') if not l.startswith('#')):
        if not r['item']: continue
        if r['item'] not in items: raise SystemExit(f"{r['ingredient']}: {r['item']} is not downloaded yet. Run: python3 -m pipeline fetch wikidata")
        x = items[r['item']]; nl = [n for n in (x['nl'], x['article_nl'], *x['also_nl']) if n]
        same = None if not nl else 'confirmed' if {key(re.sub(r' \(.*', '', n)) for n in nl} & dutch[r['ingredient']] else 'differs'
        db.execute('INSERT INTO identity VALUES (?,?,?,?,?,?,?,?,?)', (r['ingredient'], r['item'], x['en'], x['description'], x['latin'] if (x['latin'] or 'a')[0].isupper() else None, x['article_en'], x['article_nl'], same, 'wikidata'))

def add_season(db, alias, log):
    found, unknown = season.read(alias)
    db.executemany("INSERT INTO season VALUES (?,?,?,'eu-season-calendar')", found)
    log['season words we could not link'] = unknown


def add_botanicals(db):
    """Substances of possible concern, by the Latin name of the plant"""
    known = botanicals.read()
    for i, latin in db.execute('SELECT ingredient_id, latin FROM identity WHERE latin IS NOT NULL').fetchall():
        name = botanicals.species(latin)
        for part, substances in sorted(known.get(name, {}).items()):
            db.execute("INSERT INTO botanical VALUES (?,?,?,?,'efsa-botanicals')", (i, latin, part, '; '.join(sorted(substances, key=str.lower))))


def add_mixes(db, alias, log):
    """From our recipes (with amounts) and from the Wikipedia articles in catalogue/mixes (names only)."""
    n = 0
    for rid, title, file in db.execute("SELECT id, title, file FROM recipe WHERE category IN ('Spice mix recipes', 'Marinade recipes')").fetchall():
        lines = db.execute("SELECT ingredient_id, text FROM recipe_line JOIN recipe_line_ingredient USING (recipe_id, pos) WHERE recipe_id = ? AND match = 'sure'", (rid,)).fetchall()
        items = list(dict.fromkeys(i for i, _ in lines)); share = mixes.shares(lines); all_known = len({t for _, t in lines}) == db.execute('SELECT count(*) FROM recipe_line WHERE recipe_id = ?', (rid,)).fetchone()[0]
        if len(items) < 2: continue
        db.execute("INSERT INTO mix VALUES (?,?,'recipe',?,'wikibooks')", (rid, title, 'catalogue/' + file)); n += 1
        db.executemany('INSERT INTO mix_ingredient VALUES (?,?,?)', [(rid, i, round(share[i], 4) if all_known and i in share else None) for i in items])
    never = {(r['mix'], r['ingredient']) for r in link.read(LINKS/'never-mixes.csv')}
    names, group = {a: i for (a, l), i in alias.items() if l == 'en'}, dict(db.execute('SELECT id, grp FROM ingredient'))
    for f in sorted((ROOT/'catalogue/mixes').glob('*.md')):
        if f.stem == 'README': continue
        text = f.read_text(encoding='utf-8'); items = [i for i in mixes.named_in(text, names, group) if ('w/' + f.stem, i) not in never]
        if len(items) < 2 or ('w/' + f.stem, '') in never: continue
        db.execute("INSERT INTO mix VALUES (?,?,'article',?,'wikipedia-food')", ('w/' + f.stem, re.search(r'^# (.+)$', text, re.M)[1], f'catalogue/mixes/{f.name}')); n += 1
        db.executemany('INSERT INTO mix_ingredient VALUES (?,?,NULL)', [('w/' + f.stem, i) for i in items])
    log['mixes'] = n

def add_external_ids(db):
    """The numbers of the same thing elsewhere. The list of databases is knowledge/other-databases.yaml."""
    schemes = yaml.safe_load((ROOT/'knowledge/other-databases.yaml').read_text(encoding='utf-8'))
    items = json.loads((SOURCES/'wikidata/items.json').read_text(encoding='utf-8'))
    for i, item in db.execute('SELECT ingredient_id, wikidata FROM identity').fetchall():
        for p, value in items[item].get('ids', {}).items():
            db.execute("INSERT INTO external_id VALUES (?,?,?,?,?,'wikidata')", (i, p, schemes[p]['name'], value, schemes[p]['url'].replace('$1', value)))


def add_recipes(db, alias, log):
    """Every recipe, its lines, and which ingredient each line means. Then: what is used together more often than chance."""
    methods = Methods()
    other = collections.defaultdict(list)
    for r in link.read(LINKS/'cuisines.csv'):
        other[r['recipe']].append(r['cuisine'])
    M = Matcher(alias); stat = collections.Counter(); miss = collections.Counter(); use = collections.Counter(); pair = collections.Counter(); n = 0; ids = set()
    for r in map(json.loads, RECIPES.open(encoding='utf-8')):
        rid = re.sub(r'^recipes/|\.md$', '', r['file'])
        if rid in ids: raise SystemExit(f'recipe {rid} appears twice')
        ids.add(rid)
        db.execute('INSERT INTO recipe VALUES (?,?,?,?,?,?,?,?,?)', (rid, r['title'], r['file'], r.get('category'), r.get('servings'), r.get('time'), r.get('quality'), 'wikibooks', r['source']))
        db.executemany('INSERT INTO recipe_cuisine VALUES (?,?)', [(rid, c) for c in dict.fromkeys(other.get(rid) or r.get('cuisines', []))])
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
    log['lines'], log['missing'], log['recipes'] = stat, miss, n
    return M


def add_flavorgraph(db, M, log):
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
    log['flavorgraph'] = (f' {len(node)} of its names map to {len(set(node.values()))} ingredients, {len(best)} links')


def build(log=None):
    """-> a log of what happened, for the report"""
    log = {} if log is None else log
    sources = cards.load()
    ing, alias, rel, allergens = load_list()
    group = {i: g for i, _, _, g, _ in ing}
    foods = {t: list(read()) for t, read in tables.READERS.items() if t in sources}
    for t, some in foods.items():
        if not any(f.values for f in some):
            raise SystemExit(f'{t}: not one number came out. Are its names for the nutrients in knowledge/nutrients.yaml, under `called`?')
    recipes = [json.loads(x)['file'] for x in RECIPES.open(encoding='utf-8')]
    mistakes = check_links.check(group, foods, [re.sub(r'^recipes/|\.md$', '', r) for r in recipes], ['w/' + f.stem for f in (ROOT/'catalogue/mixes').glob('*.md')])
    if mistakes:
        raise SystemExit('Nothing is built. First repair this:\n' + '\n'.join(mistakes))
    fresh = DB.with_suffix('.new')
    fresh.unlink(missing_ok=True)
    db = sqlite3.connect(fresh)
    db.executescript(SCHEMA.read_text(encoding='utf-8'))
    db.executemany('INSERT INTO source VALUES (?,?,?,?,?,?,?,?,?,?)', [(c['id'], c['name'], c['makers'], c['url'], c['licence'], c['kind'], c['gives'].strip(), c['limits'].strip(), str(c['retrieved']), str(c['version']) if c.get('version') else None) for c in sources.values()])
    db.executemany('INSERT INTO ingredient(id,name_en,name_nl,grp,storage) VALUES (?,?,?,?,?)', ing)
    db.executemany('INSERT INTO alias VALUES (?,?,?)', [(n, l, i) for (n, l), i in alias.items()])
    db.executemany('INSERT INTO relation VALUES (?,?,?)', rel)
    db.executemany('INSERT INTO allergen(ingredient_id, allergen, level) VALUES (?,?,?)', allergens)
    matcher = add_recipes(db, alias, log)
    add_flavorgraph(db, matcher, log)
    add_taste(db)
    add_nutrition(db, foods, alias, group, log)
    add_portions(db, foods)
    add_footprints(db, alias)
    add_open_food_facts(db, alias, log)
    add_identity(db)
    add_external_ids(db)
    add_season(db, alias, log)
    add_botanicals(db)
    add_guides(db, alias)
    add_mixes(db, alias, log)
    db.commit()
    bad = db.execute('PRAGMA foreign_key_check').fetchall()
    if bad:
        raise SystemExit(f'broken links: {bad[:5]}')
    db.execute('VACUUM')
    db.close()
    fresh.replace(DB)                                        # only now: a build that fails leaves the old database alone
    log['ingredients'], log['names'], log['relations'] = len(ing), len(alias), len(rel)
    return log
