"""Read data/knowledge.db. The rest of the engine asks its questions here and never writes SQL itself."""
import collections, itertools, json, sqlite3, threading
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path

from .effort import Work
from .portion import Counted, Weighed
from .tools import Need

DB = Path(__file__).resolve().parent.parent/'data/knowledge.db'
STRONG_LINK = 0.28       # the strongest third of the FlavorGraph links
STATES = ('raw', 'as-sold', 'dried', 'tinned', 'cooked', 'smoked')          # which one to show first
TABLES = ('ciqual', 'norwegian-food-table', 'german-food-table', 'cofid', 'swiss-food-table', 'swedish-food-table', 'usda-sr-legacy')      # one profile comes from one table, never mixed. The French one has the most nutrients, the American one is the last resort
MIN_CUISINE = 25        # a cuisine with fewer recipes says too little

@dataclass(frozen=True)
class Taste:
    """One score from the tasting panel, 0 to 100."""
    sense: str
    score: float
    state: str
    food: str           # the food as the panel tasted it
    code: str           # its number in the dataset

@dataclass(frozen=True)
class Pair:
    """How two ingredients occur together, per source. None = not found there."""
    recipes: int        # our recipes that have both
    expected: float     # how many we would expect by chance
    flavorgraph: float | None       # strength in FlavorGraph; it only lists pairs that stand out
    in_flavorgraph: bool = True     # does FlavorGraph know both ingredients at all?

    @property
    def status(self):
        """common: clearly together. seen: found at least once. new: not found, though it could have been. unknown: too little data."""
        if (self.recipes >= 3 and self.recipes > self.expected) or (self.flavorgraph or 0) >= STRONG_LINK: return 'common'
        if self.recipes or self.flavorgraph is not None: return 'seen'
        return 'new' if self.in_flavorgraph or self.expected >= 1 else 'unknown'

@dataclass(frozen=True)
class Filled:
    """Where a number comes from that the table of the profile does not have"""
    source: str         # which table
    food: str           # the food in that table
    code: str
    url: str | None
    match: str          # same or close

@dataclass(frozen=True)
class Nutrition:
    """The nutrition of an ingredient per 100 g. A nutrient that is not in `values` is not known."""
    food: str           # the food in the table
    code: str
    state: str
    note: str           # same food, close, or the name of the family it was borrowed from
    values: dict        # nutrient id -> (name, amount, unit, None | 'trace' | 'below')
    source: str         # which table
    filled: dict = field(default_factory=dict)          # nutrient -> Filled: these numbers come from another table. Always say so

@dataclass(frozen=True)
class Identity:
    """What it is, according to Wikidata."""
    wikidata: str
    label: str
    description: str | None
    latin: str | None
    article_en: str | None
    article_nl: str | None
    dutch_name: str | None      # is our Dutch name the same: confirmed, differs, or not known

@dataclass(frozen=True)
class Mix:
    id: str
    title: str
    kind: str           # recipe or article
    file: str
    items: dict         # ingredient -> share, or None when the source gives no amounts we can compare

class Knowledge:
    def __init__(self, path=DB):
        if not Path(path).exists(): raise SystemExit('data/knowledge.db is missing. Run: python3 -m pipeline build')
        self._path, self._own, self._nutrition = path, threading.local(), {}

    @property
    def db(self):
        """A read-only connection for each thread: two pages at the same time must not share one"""
        if not hasattr(self._own, 'db'): self._own.db = sqlite3.connect(f'file:{self._path}?mode=ro', uri=True)
        return self._own.db

    @cached_property
    def names(self): return dict(self.db.execute('SELECT id, name_en FROM ingredient'))
    @cached_property
    def dutch(self): return dict(self.db.execute('SELECT id, name_nl FROM ingredient'))
    @cached_property
    def checked(self):
        """The ingredients of which a person checked the allergens. Only for these does "no allergen" mean no"""
        return {i for i, in self.db.execute("SELECT id FROM ingredient WHERE status = 'checked'")}
    @cached_property
    def mixes(self):
        out = {i: Mix(i, t, kind, f, {}) for i, t, kind, f in self.db.execute('SELECT id, title, kind, file FROM mix ORDER BY id')}
        for m, i, s in self.db.execute('SELECT mix_id, ingredient_id, share FROM mix_ingredient ORDER BY rowid'): out[m].items[i] = s
        return out
    @cached_property
    def group(self): return dict(self.db.execute('SELECT id, grp FROM ingredient'))
    @cached_property
    def titles(self): return dict(self.db.execute('SELECT id, title FROM recipe'))
    @cached_property
    def aliases(self): return {(n, l): i for n, l, i in self.db.execute('SELECT name, lang, ingredient_id FROM alias')}

    @cached_property
    def recipes(self):
        """recipe id -> its ingredients, only from lines we are sure about"""
        out = collections.defaultdict(set)
        for r, i in self.db.execute("SELECT recipe_id, ingredient_id FROM recipe_line_ingredient JOIN recipe_line USING (recipe_id, pos) WHERE match = 'sure'"): out[r].add(i)
        return dict(out)
    @cached_property
    def used_in(self):
        """ingredient -> the recipes that have it"""
        out = collections.defaultdict(set)
        for r, items in self.recipes.items():
            for i in items: out[i].add(r)
        return dict(out)
    @cached_property
    def basics(self):
        """In more than 1 in 5 recipes (salt, onion, butter ...). They go with everything, so they say little."""
        return {i for i, r in self.used_in.items() if len(r) > len(self.recipes) / 5} | {'water'}
    @cached_property
    def cuisines(self):
        """cuisine -> its recipes, for cuisines with enough of them to count in"""
        return {c: r for c, r in self.every_cuisine.items() if len(r) >= MIN_CUISINE}
    @cached_property
    def every_cuisine(self):
        """The same, also with only one recipe: to look around in, not to count in"""
        out = collections.defaultdict(set)
        for r, c in self.db.execute('SELECT recipe_id, cuisine FROM recipe_cuisine ORDER BY cuisine, recipe_id'):
            if r in self.recipes: out[c].add(r)
        return dict(out)
    @cached_property
    def dishes_of(self):
        """cuisine -> every recipe that names it, also the few of which we understand no line: to count for the map"""
        out = collections.defaultdict(set)
        for r, c in self.db.execute('SELECT recipe_id, cuisine FROM recipe_cuisine ORDER BY cuisine, recipe_id'): out[c].add(r)
        return dict(out)
    @cached_property
    def recipe_methods(self):
        out = collections.defaultdict(set)
        for r, m in self.db.execute('SELECT recipe_id, method FROM recipe_method'): out[r].add(m)
        return dict(out)
    @cached_property
    def recipe_work(self):
        """recipe -> Work: its steps, sentences and longest step. Not in it: we cannot read the steps"""
        return {r: Work(*rest) for r, *rest in self.db.execute('SELECT recipe_id, steps, sentences, longest FROM recipe_work')}
    @cached_property
    def recipe_tools(self):
        """recipe -> (Need, ...). An empty one names no special tool. Not in it: not known"""
        out = {r: [] for r in self.recipe_work}
        for r, *rest in self.db.execute('SELECT recipe_id, tool, need, one_of, how, place, sentence FROM recipe_tool ORDER BY rowid'): out[r].append(Need(*rest))
        return {r: tuple(some) for r, some in out.items()}
    @cached_property
    def recipe_vessels(self):
        """recipe -> (Need, ...): the pans and trays that matter, names in tools.VESSELS. An empty one names none. Not in it: not known"""
        out = {r: [] for r in self.recipe_work}
        for r, vessel, need, one_of, place, sentence in self.db.execute('SELECT recipe_id, vessel, need, one_of, place, sentence FROM recipe_vessel ORDER BY rowid'): out[r].append(Need(vessel, need, one_of, 'named', place, sentence))
        return {r: tuple(some) for r, some in out.items()}
    @cached_property
    def recipe_servings(self):
        """recipe -> Counted: what is in one serving, or why we do not know"""
        numbers, read = collections.defaultdict(dict), {}                          # read: the same few lists stand there many times
        for r, n, amount, missing in self.db.execute('SELECT recipe_id, nutrient, amount, missing FROM recipe_nutrition'):
            if missing not in read: read[missing] = tuple(json.loads(missing))
            numbers[r][n] = (amount, read[missing])
        return {r: Counted(people, why or '', lines, tuple(json.loads(out)), *((numbers.get(r, {}), {}) if people else ({}, numbers.get(r, {}))), pieces, piece or '', Weighed(grams, unweighed, no_grams or ''))
                for r, people, pieces, piece, why, lines, out, grams, unweighed, no_grams in self.db.execute('SELECT recipe_id, servings, pieces, piece, why, lines, left_out, grams, unweighed, no_grams FROM recipe_serving')}
    @cached_property
    def places(self):
        """cuisine -> [(country code, country, place, region, continent)]"""
        out = collections.defaultdict(list)
        for c, *rest in self.db.execute('SELECT cuisine, country, country_name, place, region, continent FROM cuisine_place ORDER BY rowid'): out[c].append(tuple(rest))
        return dict(out)
    @cached_property
    def _flavorgraph(self): return {(a, b): s for a, b, s in self.db.execute("SELECT a_id, b_id, score FROM pairing WHERE source_id = 'flavorgraph'")}
    @cached_property
    def _in_flavorgraph(self): return {i for p in self._flavorgraph for i in p}
    @cached_property
    def _related(self):
        """ingredient -> everything one step away from it"""
        out = collections.defaultdict(set)
        for a, b in self.db.execute('SELECT from_id, to_id FROM relation'): out[a].add(b); out[b].add(a)
        return dict(out)

    @cached_property
    def _parents(self):
        out = collections.defaultdict(list)
        for a, b in self.db.execute("SELECT from_id, to_id FROM relation WHERE type = 'kind_of' ORDER BY rowid"): out[a].append(b)
        return out

    def recipe_lines(self):
        """(recipe, position, original text, sure?, ingredients). Several ingredients = or."""
        got = collections.defaultdict(list)
        for r, p, i in self.db.execute('SELECT recipe_id, pos, ingredient_id FROM recipe_line_ingredient ORDER BY rowid'): got[r, p].append(i)
        return [(r, p, text, match == 'sure', tuple(got[r, p])) for r, p, text, match in self.db.execute('SELECT recipe_id, pos, text, match FROM recipe_line ORDER BY recipe_id, pos')]
    @cached_property
    def recipe_words(self):
        """recipe -> the allergens (and 'meat') that its words point to, steps too"""
        out = collections.defaultdict(set)
        for recipe, what in self.db.execute('SELECT recipe_id, points_to FROM recipe_word'): out[recipe].add(what)
        return out

    def recipe_info(self):
        head = ('id', 'title', 'file', 'category', 'servings', 'time', 'quality', 'url', 'language')
        return {r[0]: dict(zip(head, r)) for r in self.db.execute('SELECT id, title, file, category, servings, time, quality, source_url, language FROM recipe')}
    @cached_property
    def storage(self): return dict(self.db.execute('SELECT id, storage FROM ingredient'))

    @cached_property
    def made_from(self):
        """lemon juice -> [lemon]. A hint to show, never an automatic match."""
        out = collections.defaultdict(list)
        for a, b in self.db.execute("SELECT from_id, to_id FROM relation WHERE type = 'made_from' ORDER BY rowid"): out[a].append(b)
        return dict(out)

    def family(self, ingredient):
        """salmon -> [salmon, fish]"""
        line = [ingredient]
        for i in line: line += [p for p in self._parents.get(i, []) if p not in line]
        return line
    def kinds_of(self, ingredient):
        """fish -> [salmon, cod, …]: what is directly a kind of it, most used first"""
        return sorted((c for c, parents in self._parents.items() if ingredient in parents), key=lambda c: (-len(self.used_in.get(c, ())), c))

    def allergens(self, ingredient):
        """[(allergen, level)], also those of the family: an allergen never disappears"""
        return list(dict.fromkeys(r for i in self.family(ingredient) for r in self.db.execute('SELECT allergen, level FROM allergen WHERE ingredient_id = ? ORDER BY allergen', (i,))))

    def related(self, a, b):
        """One is a kind of the other, or made from it, or they share a parent (cheddar, gouda)."""
        ra, rb = self._related.get(a, set()), self._related.get(b, set())
        return b in ra or bool(ra & rb)

    def plain_lines(self):
        """[(text, ingredient)]: the lines of all recipes that name one ingredient, and that we are sure about"""
        return self.db.execute("""SELECT text, min(ingredient_id) FROM recipe_line JOIN recipe_line_ingredient USING (recipe_id, pos)
                                  WHERE match = 'sure' GROUP BY recipe_id, pos HAVING count(*) = 1 ORDER BY recipe_id, pos""").fetchall()

    @cached_property
    def _choices(self):
        """(a, b) -> the recipes where one line says "a or b". There they are never in the pan together."""
        lines, out = collections.defaultdict(list), collections.defaultdict(set)
        for r, pos, i in self.db.execute('SELECT recipe_id, pos, ingredient_id FROM recipe_line_ingredient'):
            lines[r, pos].append(i)
        for (r, _), some in lines.items():
            for a, b in itertools.combinations(sorted(some), 2):
                out[a, b].add(r)
        return dict(out)

    def pair(self, a, b, without=None):
        """`without`: a recipe that may not count as proof for itself."""
        ra, rb = self.used_in.get(a, set()), self.used_in.get(b, set())
        both = (ra & rb) - self._choices.get((min(a, b), max(a, b)), set()) - {without}
        return Pair(len(both), len(ra) * len(rb) / len(self.recipes), self._flavorgraph.get((min(a, b), max(a, b))), {a, b} <= self._in_flavorgraph)

    def tastes(self, ingredient):
        q = '''SELECT sense, score, state, name_en, code FROM taste_link JOIN taste_food USING (code) JOIN taste_score USING (code)
               WHERE ingredient_id = ? ORDER BY sense, score DESC'''
        return [Taste(*r) for r in self.db.execute(q, (ingredient,))]

    def portions(self, ingredient):
        """[(piece, 160.0, food, table)]: what one of it weighs. Nothing of its own: that of its family (a red onion as an onion).
        Not a piece of meat or fish: a wing is no whole chicken. Empty = not known."""
        out, seen = [], set()
        for i in self.family(ingredient):
            for unit, g, food, source in self.db.execute('SELECT unit, grams, name_en, source_id FROM portion JOIN nutrition_food USING (code) WHERE ingredient_id = ? ORDER BY portion.rowid', (i,)):
                if i != ingredient and self.group[i] in ('meat', 'fish') and unit not in ('decilitre', 'tablespoon', 'teaspoon', 'slice'): continue
                if unit not in seen:
                    seen.add(unit); out.append((unit, g, food, source))
        return out

    @cached_property
    def world(self):
        """cuisine -> (title, file, url) of its article. Many more than `cuisines`, which are the ones we have recipes of."""
        return {c: (title, file, url) for c, title, file, url in self.db.execute('SELECT id, title, file, url FROM cuisine ORDER BY id')}

    @cached_property
    def cuisine_words(self):
        """cuisine -> [(ingredient, how often its article names it, in how many of all articles)]"""
        out = collections.defaultdict(list)
        for c, i, times, articles in self.db.execute('SELECT cuisine_id, ingredient_id, times, articles FROM cuisine_word ORDER BY cuisine_id, ingredient_id'):
            out[c].append((i, times, articles))
        return dict(out)

    @cached_property
    def stays(self):
        """(kind of food, method, 'away', 'kept' or '', nutrient) -> (share that is left after cooking, table, line in it)"""
        return {tuple(r[:4]): r[4:] for r in self.db.execute('SELECT kind, method, liquid, nutrient, share, source_id, line FROM cooking_left')}
    @cached_property
    def cooking_weight(self): return {(kind, method): w for kind, method, w in self.db.execute('SELECT kind, method, weight FROM cooking_weight')}
    @cached_property
    def cooking_kind(self): return dict(self.db.execute('SELECT ingredient_id, kind FROM cooking_kind'))

    def edible(self, ingredient):
        """(what goes away, share that is left, food with it, food without it), or None"""
        q = 'SELECT away, share, a.name_en, b.name_en FROM edible JOIN nutrition_food a ON a.code = code_with JOIN nutrition_food b ON b.code = code_without WHERE ingredient_id = ?'
        return self.db.execute(q, (ingredient,)).fetchone()

    @cached_property
    def seasons(self):
        """ingredient -> {spring, summer ...}, in the climate of the Netherlands. Not in here = not known, not "out of season"."""
        out = collections.defaultdict(set)
        for i, s in self.db.execute('SELECT ingredient_id, season FROM season'): out[i].add(s)
        return dict(out)

    def botanical(self, ingredient):
        """[(part of the plant, substances)] that EFSA has on its list. No verdict about safety."""
        return self.db.execute('SELECT part, substances FROM botanical WHERE ingredient_id = ? ORDER BY part', (ingredient,)).fetchall()

    def rows(self, query, *values):
        """The rows as dicts, for the pages that show where something comes from"""
        got = self.db.execute(query, values)
        names = [c[0] for c in got.description]
        return [dict(zip(names, r)) for r in got]

    def guides(self, ingredient):
        """{topic: (text, page)}: what the open cookbook says about choosing, keeping, season and use"""
        return {t: (text, url) for t, text, url in self.db.execute('SELECT topic, text, url FROM guide WHERE ingredient_id = ?', (ingredient,))}

    def swaps(self, ingredient):
        """[(what can replace it, the sentence that says so, page)]"""
        return self.db.execute('SELECT to_id, effect, url FROM substitute WHERE from_id = ? ORDER BY rowid', (ingredient,)).fetchall()

    def replaces(self, ingredient):
        """What it can stand in for"""
        return self.db.execute('SELECT from_id, effect, url FROM substitute WHERE to_id = ? ORDER BY rowid', (ingredient,)).fetchall()

    def footprints(self, ingredient):
        """What a kilo costs the planet. Never for comparing one food with another, see the card of the source."""
        return self.rows('SELECT f.* FROM footprint_link JOIN footprint_food f USING (code) WHERE ingredient_id = ? ORDER BY stage DESC', ingredient)

    def elsewhere(self, ingredient):
        """[(database, number, page)]: the same thing in other databases"""
        return self.db.execute('SELECT name, value, url FROM external_id WHERE ingredient_id = ? ORDER BY name', (ingredient,)).fetchall()

    def claims(self, ingredient):
        """Everything we say about it, with who says it and where to look it up"""
        return self.rows('SELECT what, says, source_id AS source, record, url, how FROM claim WHERE ingredient_id = ? ORDER BY source_id, what', ingredient)

    def tables_say(self, ingredient, nutrients):
        """The same nutrients in every table that has this food: [(state, food, source, url, how, {nutrient: amount})]. They never agree exactly, and that is worth seeing."""
        out = []
        for state, food, source, code, url, how in self.db.execute("SELECT state, name_en, source_id, code, url, how FROM nutrition_link JOIN nutrition_food USING (code) WHERE ingredient_id = ?", (ingredient,)):
            marks = ','.join('?' * len(nutrients))
            values = dict(self.db.execute(f'SELECT nutrient, amount FROM nutrition_value WHERE code = ? AND nutrient IN ({marks})', (code, *nutrients)))
            out.append((state, food, source, url, how, values))
        return sorted(out, key=lambda r: (STATES.index(r[0]), TABLES.index(r[2]), r[1]))

    @cached_property
    def nutrients(self):
        """{nutrient: (English, Dutch, unit, group)}"""
        return {i: (en, nl, unit, group) for i, en, nl, unit, group in self.db.execute('SELECT id, name, name_nl, unit, grp FROM nutrient ORDER BY pos')}

    @cached_property
    def cards(self):
        """The source cards: who made it, what it gives, what its limits are"""
        return {r['id']: r for r in self.rows('SELECT * FROM source ORDER BY id')}

    def counts(self):
        """How much of everything we have, for the page about the data"""
        one = lambda q: self.db.execute(q).fetchone()[0]
        return {'ingredients': one('SELECT count(*) FROM ingredient'), 'names in English and Dutch': one('SELECT count(*) FROM alias'), 'recipes': one('SELECT count(*) FROM recipe'),
                'foods in nutrition tables': one('SELECT count(*) FROM nutrition_food'), 'nutrition values': one('SELECT count(*) FROM nutrition_value'),
                'claims with a source': one("SELECT count(*) FROM claim WHERE source_id <> 'our own draft'")}

    def claims_by_source(self):
        return dict(self.db.execute('SELECT source_id, count(*) FROM claim GROUP BY source_id'))

    @cached_property
    def sources(self):
        """{source: (name, licence)}"""
        return {i: (n, l) for i, n, l in self.db.execute('SELECT id, name, licence FROM source')}

    def identity(self, ingredient):
        r = self.db.execute('SELECT wikidata, label, description, latin, article_en, article_nl, dutch_name FROM identity WHERE ingredient_id = ?', (ingredient,)).fetchone()
        return Identity(*r) if r else None
    @cached_property
    def _diets(self):
        out = collections.defaultdict(dict)
        for i, diet, answer in self.db.execute('SELECT ingredient_id, diet, answer FROM diet'): out[i][diet] = answer
        return dict(out)
    def diet(self, ingredient): return self._diets.get(ingredient, {})
    def diet_sources(self, ingredient): return self.db.execute('SELECT diet, answer, source_id FROM diet WHERE ingredient_id = ? ORDER BY diet', (ingredient,)).fetchall()
    def confirmed(self, ingredient):
        """Allergens that a source says too, not only our draft."""
        return {a for i in self.family(ingredient) for a, in self.db.execute('SELECT allergen FROM allergen WHERE ingredient_id = ? AND source_id IS NOT NULL', (i,))}

    def water(self, ingredient):
        """{table: {state: grams of water in 100 g}} of every food that is this ingredient. Nothing of its own: that of its family."""
        q = "SELECT source_id, state, avg(amount) FROM nutrition_link JOIN nutrition_food USING (code) JOIN nutrition_value USING (code) WHERE ingredient_id = ? AND nutrient = 'water' GROUP BY source_id, state"
        for i in self.family(ingredient):
            out = {}
            for table, state, amount in self.db.execute(q, (i,)):
                out.setdefault(table, {})[state] = amount
            if out:
                return out
        return {}

    @cached_property
    def _outliers(self):
        """(ingredient, code) -> the nutrients where this table stands alone, see pipeline/outliers.py"""
        out = collections.defaultdict(list)
        for i, code, n in self.db.execute('SELECT ingredient_id, code, nutrient FROM outlier'): out[i, code].append(n)
        return dict(out)

    @cached_property
    def _fills(self):
        """(ingredient, state) -> [(nutrient, (name, amount, unit, note), Filled)]"""
        out = collections.defaultdict(list)
        for i, state, n, name, amount, unit, note, *rest in self.db.execute('''SELECT ingredient_id, state, nutrient, nutrient.name, amount, unit, note, source_id, name_en, code, url, match
            FROM nutrition_fill JOIN nutrition_value USING (code, nutrient) JOIN nutrition_food USING (code) JOIN nutrient ON nutrient.id = nutrient'''): out[i, state].append((n, (name, amount, unit, note), Filled(*rest)))
        return dict(out)

    @cached_property
    def _food_pages(self): return dict(self.db.execute('SELECT code, url FROM nutrition_food'))
    def food_url(self, code):
        """The page of one food in its table, or None"""
        return self._food_pages.get(code)

    def nutrition(self, ingredient, state=None):
        """The profile in this state. Without a state: raw, else as it is sold; one with calories before one without. Nothing of its own: that of its family, and it says so. None = not known."""
        if (ingredient, state) not in self._nutrition: self._nutrition[ingredient, state] = self._find_nutrition(ingredient, state)
        return self._nutrition[ingredient, state]
    def _find_nutrition(self, ingredient, state):
        for i in self.family(ingredient):
            got = [r for r in self.db.execute("SELECT state, code, match, source_id, name_en, EXISTS (SELECT 1 FROM nutrition_value v WHERE v.code = nutrition_link.code AND nutrient = 'energy-kcal') FROM nutrition_link JOIN nutrition_food USING (code) WHERE ingredient_id = ?", (i,)) if state in (None, r[0])]
            if not got: continue
            s, code, match, source, food, _ = min(got, key=lambda r: (r[0] not in ('raw', 'as-sold'), not r[5], r[2] == 'close', STATES.index(r[0]), TABLES.index(r[3]), r[1]))
            note = f'borrowed from {self.names[i]}' if i != ingredient else 'the closest food in the table' if match == 'close' else 'same food'
            values = {n: (name, a, unit, q) for n, name, a, unit, q in self.db.execute('SELECT id, name, amount, unit, note FROM nutrition_value JOIN nutrient ON nutrient = id WHERE code = ? ORDER BY pos', (code,))}
            for n in self._outliers.get((i, code), ()): values.pop(n, None)               # not to be believed, so not known
            filled = {}
            for n, value, where in self._fills.get((i, s), ()):                           # only an empty place: a number that is there always wins
                if n not in values: values[n], filled[n] = value, where
            return Nutrition(food, code, s, note, {n: values[n] for n in self.nutrients if n in values}, source, filled)
