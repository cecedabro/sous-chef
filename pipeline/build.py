"""Write data/knowledge.db from the text files and datasets in this repo. Every table is explained in data/schema.sql.

The database is thrown away and made again each time, so nothing can be in it that is not in a file you can read.
"""
import collections, csv, json, re, sqlite3
import yaml
from engine import mixes
from engine.matching import Matcher, key, load_list
from . import botanicals, cards, check_links, dutchcookbook, edible, fill, footprint, guides, link, openfoodfacts, outliers, portions, recipes, review, season, tables, world
from .cards import LINKS, ROOT, SOURCES

SCHEMA, DB = ROOT/'data/schema.sql', ROOT/'data/knowledge.db'
SENSES = ('sweet', 'sour', 'bitter', 'umami', 'salt', 'fat')


DULL = re.compile(r'(?i)(?:edible |flowering )?(?:(?:notho)?species|genus|genera|variety|family|cultivar|group|type) of (?:edible |flowering |the )?(?:plants?|fung(?:us|i)|vines?|fruit trees?|vegetables?|herbs?)(?: in the \w+ family| in the family \w+)?|fruit|spice|vegetable|herb|food|plant|food ingredient')      # that says nothing


def for_readers(description):
    """'spice; for the species, use Q158468' -> 'spice'. That part is a note between the people of Wikidata."""
    text = re.sub(r'[\s;,.(]*(?:\b(?:but )?for (?:the|its|this|a|egg)\b[^;.()]*?,? ?)?\b(?:please )?(?:use|see)\b[^()]*\bQ\d+.*$', '', description or '').strip()
    return None if not text or DULL.fullmatch(text) else text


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
    right = review.checked()
    for t, some in foods.items():
        db.executemany('INSERT INTO nutrition_food VALUES (?,?,?,?,?)', [(f.code, f.name, f.group, t, f.url) for f in some])
        db.executemany('INSERT INTO nutrition_value VALUES (?,?,?,?)', [(f.code, n, v, note) for f in some for n, (v, note) in f.values.items()])
        db.executemany('INSERT INTO nutrition_link VALUES (?,?,?,?,?)', [(i, state, code, match, 'checked' if (t, i, state, code.removeprefix(tables.PREFIX[t])) in right else 'hand') for i, state, code, match in link.by_hand(t)])
    auto, dropped = link.by_name(foods, alias, group)
    link.write(auto)
    for links in auto.values():
        db.executemany("INSERT INTO nutrition_link VALUES (?,?,?,'same','name')", [(i, state, code) for i, state, code, _ in links])
    db.executemany('INSERT OR IGNORE INTO outlier VALUES (?,?,?,?,?,?,?)', outliers.read(db))
    log['links by name'] = {t: len(x) for t, x in auto.items()}
    log['links thrown away'] = dropped


SPOONS = ('decilitre', 'tablespoon', 'teaspoon')                    # these may come from the closest food; what one piece weighs may not


def add_portions(db, foods):
    """What one piece or a decilitre weighs. European tables first; the American one fills the holes."""
    by, order = {f.code: f for some in foods.values() for f in some}, {t: n for n, t in enumerate(foods)}
    wrong = {(r['ingredient'], r['unit'], r['grams']) for r in link.read(LINKS/'never-weights.csv')}
    links = db.execute('SELECT ingredient_id, state, code, source_id, how, match FROM nutrition_link JOIN nutrition_food USING (code)').fetchall()

    def first(link):
        """The best link of an ingredient comes first, and the first weight stays"""
        i, state, code, source, how, match = link
        return i, match != 'same', order[source], state != 'raw', state != 'as-sold', state, how == 'name', code

    def fits(i, unit, grams, state, match):
        if (i, unit, '') in wrong or (i, unit, f'{grams:g}') in wrong:
            return False
        if unit.startswith('can') != (state == 'tinned'):            # only tinned food has a weight per tin, and nothing else has one
            return False
        return match == 'same' or unit in SPOONS

    for i, state, code, _, _, match in sorted(links, key=first):
        if state in ('raw', 'as-sold', 'dried', 'tinned'):
            for unit, grams in by[code].weighs.items():
                if fits(i, unit, grams, state, match):
                    db.execute('INSERT OR IGNORE INTO portion VALUES (?,?,?,?)', (i, unit, grams, code))


def add_edible(db, foods):
    links = {}
    for code, i in db.execute("SELECT code, ingredient_id FROM nutrition_link WHERE state IN ('raw', 'as-sold') AND match = 'same' ORDER BY code, ingredient_id"):
        links.setdefault(code, []).append(i)
    db.executemany('INSERT INTO edible VALUES (?,?,?,?,?)', edible.read(foods['cofid'], links))


def add_world(db, alias):
    cuisines, named = world.read(alias)
    db.executemany('INSERT INTO cuisine VALUES (?,?,?,?)', cuisines)
    db.executemany('INSERT INTO cuisine_word VALUES (?,?,?,?)', named)
    used = {c for c, in db.execute('SELECT cuisine FROM recipe_cuisine UNION SELECT id FROM cuisine')}
    db.executemany('INSERT INTO cuisine_place VALUES (?,?,?,?,?,?)', world.places(used))


def add_footprints(db, alias):
    dutch, french = list(footprint.rivm()), list(footprint.agribalyse())
    db.executemany('INSERT INTO footprint_food VALUES (?,?,?,?,?,?,?,?)', [(f.code, f.name, f.name_nl, f.co2, f.land, f.water, f.stage, f.source) for f in dutch + french])
    ciqual = db.execute("SELECT ingredient_id, state, code, match FROM nutrition_link JOIN nutrition_food USING (code) WHERE source_id = 'ciqual' ORDER BY ingredient_id, state <> 'raw', state <> 'as-sold', code").fetchall()
    db.executemany('INSERT INTO footprint_link VALUES (?,?,?)', footprint.link(dutch, french, ciqual, alias))


def add_guides(db, alias):
    found = guides.read(alias)
    db.executemany("INSERT INTO guide VALUES (?,?,?,?,?,?,'wikibooks')", [(g.ingredient, g.topic, g.text, g.file, g.url, g.revision) for g in found])
    db.executemany("INSERT INTO substitute VALUES (?,?,?,'wikibooks',?)", [(a, b, text, g.url) for a, b, text, g in guides.swaps(found, Matcher(alias))])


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
        db.execute('INSERT INTO identity VALUES (?,?,?,?,?,?,?,?,?,?)', (r['ingredient'], r['item'], x['en'], for_readers(x['description']), x['latin'] if (x['latin'] or 'a')[0].isupper() else None, x['article_en'], x['article_nl'], same, r['how'] or 'name', 'wikidata'))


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
    """Spice mixes and marinades: from our recipes, with the share of each when they give amounts, and from the Wikipedia articles in catalogue/mixes, names only."""
    recipes = db.execute("SELECT id, title, file FROM recipe WHERE category IN ('Spice mix recipes', 'Marinade recipes')").fetchall()
    count = 0
    for name, title, file in recipes:
        lines = db.execute("SELECT ingredient_id, text FROM recipe_line JOIN recipe_line_ingredient USING (recipe_id, pos) WHERE recipe_id = ? AND match = 'sure'", (name,)).fetchall()
        total = db.execute('SELECT count(*) FROM recipe_line WHERE recipe_id = ?', (name,)).fetchone()[0]
        share = mixes.shares(lines) if len({text for _, text in lines}) == total else {}       # one line not understood: no shares
        count += add_mix(db, name, title, 'recipe', file, 'wikibooks', {i: share.get(i) for i, _ in lines})
    never = {(r['mix'], r['ingredient']) for r in link.read(LINKS/'never-mixes.csv')}
    names, group = {a: i for (a, lang), i in alias.items() if lang == 'en'}, dict(db.execute('SELECT id, grp FROM ingredient'))
    for f in sorted((ROOT/'catalogue/mixes').glob('*.md')):
        name = 'w/' + f.stem
        if f.stem == 'README' or (name, '') in never:
            continue
        text = f.read_text(encoding='utf-8')
        items = [i for i in mixes.named_in(text, names, group) if (name, i) not in never]
        count += add_mix(db, name, re.search(r'^# (.+)$', text, re.M)[1], 'article', f'mixes/{f.name}', 'wikipedia-food', dict.fromkeys(items))
    log['mixes'] = count


def add_mix(db, name, title, kind, file, source, items):
    """items: {ingredient: share or None}. One ingredient is no mix. -> did we add it?"""
    if len(items) < 2:
        return False
    db.execute('INSERT INTO mix VALUES (?,?,?,?,?)', (name, title, kind, 'catalogue/' + file, source))
    db.executemany('INSERT INTO mix_ingredient VALUES (?,?,?)', [(name, i, None if share is None else round(share, 4)) for i, share in items.items()])
    return True


def add_external_ids(db):
    """The numbers of the same thing elsewhere. The list of databases is knowledge/other-databases.yaml."""
    schemes = yaml.safe_load((ROOT/'knowledge/other-databases.yaml').read_text(encoding='utf-8'))
    items = json.loads((SOURCES/'wikidata/items.json').read_text(encoding='utf-8'))
    for i, item in db.execute('SELECT ingredient_id, wikidata FROM identity').fetchall():
        for p, value in items[item].get('ids', {}).items():
            db.execute("INSERT INTO external_id VALUES (?,?,?,?,?,'wikidata')", (i, p, schemes[p]['name'], value, schemes[p]['url'].replace('$1', value)))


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
    dutchcookbook.convert()
    mistakes = check_links.check(group, foods, [name for name, _ in recipes.all_recipes()], ['w/' + f.stem for f in (ROOT/'catalogue/mixes').glob('*.md')])
    rules, who = (yaml.safe_load((ROOT/'safety'/f).read_text(encoding='utf-8')) for f in ('rules.yaml', 'sources.yaml'))
    mistakes += check_links.check_safety(rules, who, group, set(group.values())) + check_links.check_nutrients(foods, tables.nutrients())
    mistakes += fill.check(group, foods) + fill.check_servings({name for name, _ in recipes.all_recipes()})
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
    matcher = recipes.add_recipes(db, alias, {i: en for i, en, *_ in ing}, log)
    recipes.add_flavorgraph(db, matcher, log)
    add_taste(db)
    add_nutrition(db, foods, alias, group, log)
    add_portions(db, foods)
    fill.add(db)
    add_edible(db, foods)
    add_world(db, alias)
    add_footprints(db, alias)
    openfoodfacts.add(db, alias, log)
    add_identity(db)
    add_external_ids(db)
    add_season(db, alias, log)
    add_botanicals(db)
    add_guides(db, alias)
    add_mixes(db, alias, log)
    db.commit()
    portions.add(db, fresh)
    db.commit()
    bad = db.execute('PRAGMA foreign_key_check').fetchall()
    if bad:
        raise SystemExit(f'broken links: {bad[:5]}')
    db.execute('VACUUM')
    db.close()
    fresh.replace(DB)                                        # only now: a build that fails leaves the old database alone
    log['ingredients'], log['names'], log['relations'] = len(ing), len(alias), len(rel)
    return log
