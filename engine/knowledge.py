"""Read data/knowledge.db. The rest of the engine asks its questions here and never writes SQL itself."""
import collections, sqlite3
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

DB = Path(__file__).resolve().parent.parent/'data/knowledge.db'
STRONG_LINK = 0.28       # the strongest third of the FlavorGraph links
STATES = ('raw', 'as-sold', 'dried', 'tinned', 'cooked', 'smoked')          # which one to show first
TABLES = ('ciqual', 'norwegian-food-table', 'cofid')                        # one profile comes from one table, never mixed. The French one has the most nutrients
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
class Nutrition:
    """The nutrition of an ingredient per 100 g. A nutrient that is not in `values` is not known."""
    food: str           # the food in the table
    code: str
    state: str
    note: str           # same food, close, or the name of the family it was borrowed from
    values: dict        # nutrient id -> (name, amount, unit, None | 'trace' | 'below')
    source: str         # which table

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
        if not Path(path).exists(): raise SystemExit('data/knowledge.db is missing. Run: python3 tools/build_knowledge.py')
        self.db = sqlite3.connect(f'file:{path}?mode=ro', uri=True, check_same_thread=False)        # read only, so threads cannot spoil it

    @cached_property
    def names(self): return dict(self.db.execute('SELECT id, name_en FROM ingredient'))
    @cached_property
    def dutch(self): return dict(self.db.execute('SELECT id, name_nl FROM ingredient'))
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
        """cuisine -> its recipes, for cuisines with enough of them"""
        out = collections.defaultdict(set)
        for r, c in self.db.execute('SELECT recipe_id, cuisine FROM recipe_cuisine'):
            if r in self.recipes: out[c].add(r)
        return {c: r for c, r in out.items() if len(r) >= MIN_CUISINE}
    @cached_property
    def recipe_methods(self):
        out = collections.defaultdict(set)
        for r, m in self.db.execute('SELECT recipe_id, method FROM recipe_method'): out[r].add(m)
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
    def recipe_info(self):
        head = ('id', 'title', 'file', 'category', 'servings', 'time', 'quality', 'url')
        return {r[0]: dict(zip(head, r)) for r in self.db.execute('SELECT id, title, file, category, servings, time, quality, source_url FROM recipe')}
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
    def allergens(self, ingredient):
        """[(allergen, level)], also those of the family: an allergen never disappears"""
        return list(dict.fromkeys(r for i in self.family(ingredient) for r in self.db.execute('SELECT allergen, level FROM allergen WHERE ingredient_id = ? ORDER BY allergen', (i,))))

    def related(self, a, b):
        """One is a kind of the other, or made from it, or they share a parent (cheddar, gouda)."""
        ra, rb = self._related.get(a, set()), self._related.get(b, set())
        return b in ra or bool(ra & rb)

    def pair(self, a, b, without=None):
        """`without`: a recipe that may not count as proof for itself."""
        ra, rb = self.used_in.get(a, set()), self.used_in.get(b, set())
        both = ra & rb - {without}
        return Pair(len(both), len(ra) * len(rb) / len(self.recipes), self._flavorgraph.get((min(a, b), max(a, b))), {a, b} <= self._in_flavorgraph)

    def tastes(self, ingredient):
        q = '''SELECT sense, score, state, name_en, code FROM taste_link JOIN taste_food USING (code) JOIN taste_score USING (code)
               WHERE ingredient_id = ? ORDER BY sense, score DESC'''
        return [Taste(*r) for r in self.db.execute(q, (ingredient,))]

    def portions(self, ingredient):
        """[(piece, 160.0, food)]: what one of it weighs, by the Norwegian table. Empty = not known."""
        return self.db.execute('SELECT unit, grams, name_en FROM portion JOIN nutrition_food USING (code) WHERE ingredient_id = ? ORDER BY portion.rowid', (ingredient,)).fetchall()

    @cached_property
    def sources(self): return {i: (n, l) for i, n, l in self.db.execute('SELECT id, name, licence FROM source')}
    def identity(self, ingredient):
        r = self.db.execute('SELECT wikidata, label, description, latin, article_en, article_nl, dutch_name FROM identity WHERE ingredient_id = ?', (ingredient,)).fetchone()
        return Identity(*r) if r else None
    def diet(self, ingredient): return dict(self.db.execute('SELECT diet, answer FROM diet WHERE ingredient_id = ?', (ingredient,)))
    def confirmed(self, ingredient):
        """Allergens that a source says too, not only our draft."""
        return {a for i in self.family(ingredient) for a, in self.db.execute('SELECT allergen FROM allergen WHERE ingredient_id = ? AND source_id IS NOT NULL', (i,))}

    def nutrition(self, ingredient, state=None):
        """The profile in this state. Without a state: raw, else as it is sold. Nothing of its own: that of its family, and it says so. None = not known."""
        for i in self.family(ingredient):
            got = [r for r in self.db.execute('SELECT state, code, match, source_id, name_en FROM nutrition_link JOIN nutrition_food USING (code) WHERE ingredient_id = ?', (i,)) if state in (None, r[0])]
            if not got: continue
            s, code, match, source, food = min(got, key=lambda r: (r[2] == 'close', STATES.index(r[0]), TABLES.index(r[3]), r[1]))
            note = f'borrowed from {self.names[i]}' if i != ingredient else 'the closest food in the table' if match == 'close' else 'same food'
            values = {n: (name, a, unit, q) for n, name, a, unit, q in self.db.execute('SELECT id, name, amount, unit, note FROM nutrition_value JOIN nutrient ON nutrient = id WHERE code = ? ORDER BY pos', (code,))}
            return Nutrition(food, code, s, note, values, source)
