"""What is personal: stock, meals, ratings, allergies. Everything is in private/kitchen.db, never in git. SOUS_CHEF_PRIVATE names another folder.

Stock is a list of events. The newest one per ingredient says what you have, so everything can be undone.
"""
import datetime as dt, json, os, re, sqlite3, threading
from dataclasses import dataclass
from pathlib import Path

from engine.tools import TOOLS

PRIVATE = Path(os.environ.get('SOUS_CHEF_PRIVATE') or Path(__file__).resolve().parent.parent.parent/'private')
DB = PRIVATE/'kitchen.db'
LEVELS = ('have', 'medium', 'low', 'gone')       # from full to nothing. Cooking with it takes one step
PLACES = ('fridge', 'cupboard', 'freezer')
DIETS = ('no meat', 'vegetarian', 'vegan')      # no meat: fish is fine
PER_SERVING = {'energy-kcal': 5000, 'protein': 500, 'carbohydrate': 500, 'fat': 500, 'fibre': 200}      # what you can set a standard for, and the highest number that makes sense: kcal, and grams
PER_100 = {'energy-kcal': 900, 'protein': 100, 'carbohydrate': 100, 'fat': 100, 'fibre': 100}                 # the same for 100 g. Pure fat has 900 kcal
SCHEMA = '''
CREATE TABLE IF NOT EXISTS event (id INTEGER PRIMARY KEY, at TEXT NOT NULL, batch INTEGER NOT NULL, ingredient TEXT NOT NULL,
  level TEXT NOT NULL CHECK (level IN ('have','medium','low','gone')), place TEXT NOT NULL CHECK (place IN ('fridge','cupboard','freezer')),
  date TEXT, date_kind TEXT CHECK (date_kind IN ('use_by','best_before')), undone INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS meal (id INTEGER PRIMARY KEY, day TEXT NOT NULL, recipe TEXT NOT NULL, title TEXT NOT NULL, eaten REAL NOT NULL, servings REAL, rating INTEGER, note TEXT, batch INTEGER, leftovers INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS meal_item (meal INTEGER NOT NULL REFERENCES meal(id) ON DELETE CASCADE, ingredient TEXT NOT NULL, grams REAL, state TEXT);
CREATE TABLE IF NOT EXISTS learned (lesson TEXT PRIMARY KEY, day TEXT NOT NULL, recipe TEXT NOT NULL, title TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS idea (id INTEGER PRIMARY KEY, at TEXT NOT NULL, question TEXT NOT NULL, data TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS shopping (id INTEGER PRIMARY KEY, at TEXT NOT NULL, ingredient TEXT, text TEXT NOT NULL, recipe TEXT, amount TEXT NOT NULL DEFAULT '', bought INTEGER);
CREATE TABLE IF NOT EXISTS plan (id INTEGER PRIMARY KEY, recipe TEXT NOT NULL, factor REAL NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS saved (recipe TEXT PRIMARY KEY, title TEXT NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS cooking (recipe TEXT PRIMARY KEY, title TEXT NOT NULL, steps INTEGER NOT NULL, done TEXT NOT NULL DEFAULT '[]', factor REAL NOT NULL DEFAULT 1, started TEXT NOT NULL, at TEXT NOT NULL, finished TEXT, batch INTEGER);
CREATE TABLE IF NOT EXISTS setting (key TEXT PRIMARY KEY, value TEXT NOT NULL);'''

QUIET = dt.timedelta(hours=24)                                                  # no tap for so long: you are not cooking it any more. A dough may rise for a night

@dataclass(frozen=True)
class Item:
    ingredient: str
    level: str
    place: str
    date: str | None
    date_kind: str | None
    def days(self, today): return (dt.date.fromisoformat(self.date) - today).days if self.date and self.place != 'freezer' else None

@dataclass(frozen=True)
class Dates:
    added: dt.date                                  # the day this came into the kitchen, or was bought again
    used: dt.date | None                            # the last day you cooked with it since then. None = not yet

class Rows(list):
    """What a question gave back, already read, so nobody else can disturb it"""
    lastrowid = None
    def fetchall(self): return self
    def fetchone(self): return self[0] if self else None

class Store:
    """One database for all pages that are open at the same time: one at a time, please."""
    def __init__(self, path): self.lock, self.db = threading.RLock(), sqlite3.connect(path, check_same_thread=False)
    def execute(self, query, values=()):
        with self.lock: got = self.db.execute(query, values); out = Rows(got.fetchall()); out.lastrowid = got.lastrowid; return out
    def executemany(self, query, many):
        with self.lock: self.db.executemany(query, many)
    def __enter__(self): self.lock.acquire(); return self.db.__enter__()
    def __exit__(self, *error):
        try: return self.db.__exit__(*error)
        finally: self.lock.release()

class Kitchen:
    def __init__(self, path=DB):
        if path != ':memory:': Path(path).parent.mkdir(exist_ok=True)
        self.db = Store(path); self._renew(); self.db.execute('PRAGMA foreign_keys = ON')

    def _renew(self):
        """Make the tables, and give a kitchen from an older version the columns it does not have yet. Nothing is ever removed."""
        self.db.db.executescript(SCHEMA)
        fresh = sqlite3.connect(':memory:'); fresh.executescript(SCHEMA)
        for (table,) in fresh.execute("SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'").fetchall():
            have = {r[1] for r in self.db.execute(f'PRAGMA table_info({table})')}
            for _, name, kind, needed, default, _ in fresh.execute(f'PRAGMA table_info({table})').fetchall():
                if name not in have: self.db.db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {kind}{' NOT NULL' if needed else ''}{f' DEFAULT {default}' if default is not None else ''}")
        self.db.db.commit(); fresh.close()
        self._renew_levels()

    def _renew_levels(self):
        """Until 0.12.0 the table event did not take the level "medium", and SQLite cannot change such a rule in a table. So it is written again: all in one transaction, and the old one goes only after every row is compared. When anything is wrong nothing has changed."""
        db, rule = self.db.db, re.compile(r"level\s+IN\s*\([^)]*\)")
        said = lambda: db.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'event'").fetchone()[0]
        fine = lambda sql: "'medium'" in sql or "'low'" not in sql                 # it takes the word already, or it has no such rule
        if fine(said()): return
        db.execute('BEGIN IMMEDIATE')                                           # nobody else can write now
        try:
            old = said()
            if not fine(old):                                                   # else another one did it while we waited
                new, times = rule.subn("level IN ('have','medium','low','gone')", old)
                new, named = re.subn(r'^CREATE TABLE\s+"?event"?', 'CREATE TABLE event_new', new)
                if times != 1 or named != 1: raise RuntimeError('the table event is not as we know it, so nothing is changed')
                db.execute(new)                                                 # with every column that the old one has, also one that we do not know
                db.execute('INSERT INTO event_new SELECT * FROM event')
                rows = lambda table: db.execute(f'SELECT * FROM {table} ORDER BY id').fetchall()
                if rows('event') != rows('event_new'): raise RuntimeError('the copy of the table event is not the same, so nothing is changed')
                db.execute('DROP TABLE event')
                db.execute('ALTER TABLE event_new RENAME TO event')
            db.commit()
        except BaseException:
            db.rollback()
            raise

    def today(self): return dt.date.today()
    def now(self): return dt.datetime.now().replace(microsecond=0)
    def stock(self):
        """ingredient -> Item, without what is gone"""
        q = 'SELECT ingredient, level, place, date, date_kind FROM event WHERE id IN (SELECT max(id) FROM event WHERE undone = 0 GROUP BY ingredient) ORDER BY id'
        return {r[0]: Item(*r) for r in self.db.execute(q) if r[1] != 'gone'}
    def frozen_since(self):
        """{ingredient: the day it went into the freezer}, for what is in there now. Taking a part out does not start again."""
        since = {}
        for i, level, place, at in self.db.execute('SELECT ingredient, level, place, at FROM event WHERE undone = 0 ORDER BY id'):
            if level == 'gone' or place != 'freezer': since.pop(i, None)
            else: since.setdefault(i, dt.date.fromisoformat(at[:10]))
        return since
    def dates(self):
        """{ingredient: Dates}, for what is in the kitchen now. Another amount, place or date is not "added"; buying it from the shopping list is, also when you still had some.
        Used = a dish you logged that has it, or that you took it from. Eating leftovers is not using it."""
        bought = set(self.db.execute('SELECT bought, ingredient FROM shopping WHERE bought > 0'))
        cooked = {batch: dt.date.fromisoformat(day) for batch, day in self.db.execute('SELECT batch, day FROM meal WHERE batch IS NOT NULL AND leftovers = 0')}
        added, used = {}, {}                                                      # ingredient -> (day, batch), and -> [days]
        for i, level, at, batch in self.db.execute('SELECT ingredient, level, at, batch FROM event WHERE undone = 0 ORDER BY id'):
            if level == 'gone': added.pop(i, None)
            elif i not in added or (batch, i) in bought: added[i] = (dt.date.fromisoformat(at[:10]), batch); used[i] = []
            elif batch in cooked: used[i].append(cooked[batch])                   # you said so yourself, so also when the dish was earlier
        for i, day, batch in self.db.execute('SELECT DISTINCT ingredient, day, batch FROM meal_item JOIN meal ON meal.id = meal WHERE leftovers = 0'):
            if i in added and (day := dt.date.fromisoformat(day)) >= added[i][0] and (batch or 0) > added[i][1]: used[i].append(day)
        return {i: Dates(day, max(used[i], default=None)) for i, (day, _) in added.items()}
    def _batch(self): return max(self.db.execute('SELECT max((SELECT coalesce(max(batch), 0) FROM event), (SELECT coalesce(max(batch), 0) FROM meal))').fetchone()[0], self.get('leftovers_before', {}).get('batch', 0)) + 1
    def set_leftovers(self, some, batch=None):
        """The portions in the fridge. What was there before is kept, for undo."""
        batch = batch or self._batch()
        self.set('leftovers_before', dict(batch=batch, leftovers=self.get('leftovers', []))); self.set('leftovers', some[-10:])
        return batch
    def put(self, ingredient, level='have', place='cupboard', date=None, date_kind=None, batch=None):
        if date: date = dt.date.fromisoformat(date).isoformat()                   # 20261227 is a date too, but does not sort
        batch = batch or self._batch()
        with self.db: self.db.execute('INSERT INTO event (at, batch, ingredient, level, place, date, date_kind) VALUES (?,?,?,?,?,?,?)', (dt.datetime.now().isoformat(timespec='seconds'), batch, ingredient, level, place, date or None, (date_kind or 'best_before') if date else None))
        return batch
    def remember(self, batch, recipe, lesson=None):
        """Before a cooked dish leaves the plan: what undo must put back"""
        self.set('cooked_before', dict(batch=batch, recipe=recipe, factor=next((p['factor'] for p in self.plan() if p['recipe'] == recipe), None), lesson=lesson if lesson not in self.learned() else None))
    def undo(self, batch):
        """Takes back everything that was done at once. Also the meal that caused it, and what it did to the leftovers."""
        before = self.get('leftovers_before', {})
        if before.get('batch') == batch: self.set('leftovers', before['leftovers'])
        was = self.get('cooked_before', {})
        if was.get('batch') == batch:
            with self.db:
                self.db.execute('DELETE FROM learned WHERE lesson = ?', (was['lesson'],))
                if was['factor']: self.db.execute('DELETE FROM plan WHERE recipe = ?', (was['recipe'],)); self.db.execute('INSERT INTO plan (recipe, factor) VALUES (?,?)', (was['recipe'], was['factor']))
            self.set('cooked_before', {})
        with self.db: self.db.execute('UPDATE cooking SET finished = NULL, batch = NULL WHERE batch = ?', (batch,)); self.db.execute('UPDATE event SET undone = 1 WHERE batch = ?', (batch,)); self.db.execute('DELETE FROM meal WHERE batch = ?', (batch,)); self.db.execute('UPDATE shopping SET bought = NULL WHERE bought = ?', (batch,))

    def cooked(self, recipe, title, items, used, eaten=1, servings=None, day=None, leftovers=False):
        """items: [(ingredient, grams or None, tinned, cooked, dried or None)] of the whole dish. used: the ingredients that go one level down in the kitchen. leftovers: you ate what was left, nothing was cooked."""
        batch, stock = self._batch(), self.stock()
        with self.db:
            meal = self.db.execute('INSERT INTO meal (day, recipe, title, eaten, servings, batch, leftovers) VALUES (?,?,?,?,?,?,?)', (day or self.today().isoformat(), recipe, title, eaten, servings, batch, int(leftovers))).lastrowid
            self.db.executemany('INSERT INTO meal_item (meal, ingredient, grams, state) VALUES (?,?,?,?)', [(meal, i, g, *(state or (None,))) for i, g, *state in items])
        if not leftovers: self.finish(recipe, batch)
        for i in dict.fromkeys(used):
            x = stock.get(i)
            if x: self.put(i, LEVELS[LEVELS.index(x.level) + 1], x.place, x.date, x.date_kind, batch)
        return batch, meal
    def rate(self, meal, rating):
        with self.db: self.db.execute('UPDATE meal SET rating = ? WHERE id = ?', (max(1, min(5, rating)), meal))
    def meals(self, days=None):
        since = (self.today() - dt.timedelta(days=days - 1)).isoformat() if days else ''
        return [dict(zip(('id', 'day', 'recipe', 'title', 'eaten', 'servings', 'rating', 'batch'), r)) for r in self.db.execute('SELECT id, day, recipe, title, eaten, servings, rating, batch FROM meal WHERE day >= ? ORDER BY id DESC', (since,))]
    def learn(self, lesson, recipe, title):
        """A lesson you have cooked with. The first time counts"""
        with self.db: self.db.execute('INSERT OR IGNORE INTO learned VALUES (?,?,?,?)', (lesson, self.today().isoformat(), recipe, title))
    def learned(self):
        """{lesson: (day, recipe, title of the dish)}, the newest first"""
        return {r[0]: r[1:] for r in self.db.execute('SELECT lesson, day, recipe, title FROM learned ORDER BY day DESC, lesson')}

    def eaten(self, meal): return self.db.execute('SELECT ingredient, grams, state FROM meal_item WHERE meal = ?', (meal,)).fetchall()

    def save_recipe(self, recipe, title):
        """Saving it twice keeps the first day"""
        with self.db: self.db.execute('INSERT OR IGNORE INTO saved VALUES (?,?,?)', (recipe, title, self.now().isoformat()))
    def unsave_recipe(self, recipe):
        with self.db: self.db.execute('DELETE FROM saved WHERE recipe = ?', (recipe,))
    def saved(self):
        """[dict(recipe, title, at)], the newest first"""
        return [dict(zip(('recipe', 'title', 'at'), r)) for r in self.db.execute('SELECT recipe, title, at FROM saved ORDER BY at DESC, rowid DESC')]

    def tick(self, recipe, title, steps, step=None, on=True, factor=None):
        """One tap: this step is done, or not after all. One step at a time, so the phone and the laptop do not undo each other. -> progress. factor 2 = twice the recipe"""
        if steps < 1 or step is not None and not 1 <= step <= steps: raise ValueError(f'step {step} of {steps} cannot be right')
        if factor is not None and not 0 < factor <= 100: raise ValueError(f'{factor} times the recipe cannot be right')
        with self.db:
            was, now = self.progress(recipe), self.now().isoformat()
            done = {n for n in (was['done'] if was else ()) if n <= steps}
            if step: done = done | {step} if on else done - {step}
            self.db.execute('REPLACE INTO cooking (recipe, title, steps, done, factor, started, at) VALUES (?,?,?,?,?,?,?)',
                            (recipe, title, steps, json.dumps(sorted(done)), factor or (was['factor'] if was else 1), was['started'] if was else now, now))
        return self.progress(recipe)
    def going(self):
        """The dishes you are busy with, the last tap first: [dict(recipe, title, done, steps, next, factor, started, at)]"""
        rows = self.db.execute('SELECT recipe, title, done, steps, factor, started, at FROM cooking WHERE finished IS NULL AND at > ? ORDER BY at DESC, rowid DESC', ((self.now() - QUIET).isoformat(),))
        out = [dict(zip(('recipe', 'title', 'done', 'steps', 'factor', 'started', 'at'), r), done=json.loads(r[2])) for r in rows]
        return [{**x, 'next': next((n for n in range(1, x['steps'] + 1) if n not in x['done']), None)} for x in out]
    def progress(self, recipe):
        """How far you are with this one, or None: not started, finished, or too long ago"""
        return next((x for x in self.going() if x['recipe'] == recipe), None)
    def finish(self, recipe, batch=None):
        """batch: the meal that finished it, for undo"""
        with self.db: self.db.execute('UPDATE cooking SET finished = ?, batch = ? WHERE recipe = ? AND finished IS NULL', (self.now().isoformat(), batch, recipe))
    def stop(self, recipe):
        with self.db: self.db.execute('DELETE FROM cooking WHERE recipe = ?', (recipe,))

    def save_idea(self, question, data):
        with self.db: return self.db.execute('INSERT INTO idea (at, question, data) VALUES (?,?,?)', (dt.datetime.now().isoformat(timespec='seconds'), question, json.dumps(data))).lastrowid
    def idea(self, n):
        r = self.db.execute('SELECT data FROM idea WHERE id = ?', (n,)).fetchone(); return json.loads(r[0]) if r else None

    def correct(self, meal, eaten, servings, day):
        with self.db: self.db.execute('UPDATE meal SET eaten = ?, servings = ?, day = ? WHERE id = ?', (eaten, servings, day, meal))
    def forget(self, meal):
        with self.db: self.db.execute('DELETE FROM meal WHERE id = ?', (meal,))

    def shopping(self):
        """What is on the list: [dict(id, ingredient or None, text, recipe or None, amount)]"""
        return [dict(zip(('id', 'ingredient', 'text', 'recipe', 'amount'), r)) for r in self.db.execute('SELECT id, ingredient, text, recipe, amount FROM shopping WHERE bought IS NULL ORDER BY id')]
    def want(self, ingredient, text, recipe=None, amount=''):
        """Put something on the list. False when it was there already for the same dish."""
        same = [x for x in self.shopping() if (x['ingredient'] == ingredient if ingredient else x['text'].lower() == text.lower())]
        if any(x['recipe'] == recipe or not recipe for x in same):
            if amount and not recipe and (mine := [x['id'] for x in same if not x['recipe']]):                  # now with an amount: "2 pakken melk"
                with self.db: self.db.execute('UPDATE shopping SET amount = ? WHERE id = ?', (amount, mine[0]))
                return True
            if not (amount and not recipe): return False
        with self.db: self.db.execute('INSERT INTO shopping (at, ingredient, text, recipe, amount) VALUES (?,?,?,?,?)', (dt.datetime.now().isoformat(timespec='seconds'), ingredient, text, recipe, amount))
        return True
    def want_for(self, recipe, amounts):
        """amounts: {ingredient: (name, [every amount the recipe asks])}. It takes the place of what this dish asked before. -> the names that are new or changed"""
        had, new = {}, []
        for x in self.shopping():
            if x['recipe'] == recipe: had.setdefault(x['ingredient'], []).append(x)
        for i, (name, some) in amounts.items():
            if [x['amount'] for x in had.get(i, [])] == some: continue
            new.append(name)
            with self.db:
                self.db.executemany('DELETE FROM shopping WHERE id = ?', [(x['id'],) for x in had.get(i, [])])
                self.db.executemany('INSERT INTO shopping (at, ingredient, text, recipe, amount) VALUES (?,?,?,?,?)', [(dt.datetime.now().isoformat(timespec='seconds'), i, name, recipe, a) for a in some])
        return new
    def buy(self, some, batch=None):
        """Off the list. With a batch it comes back when you undo that batch."""
        with self.db: self.db.executemany('UPDATE shopping SET bought = ? WHERE id = ?', [(batch or 0, n) for n in some])

    def plan(self):
        """The dishes you want to make: [dict(id, recipe, factor)]. factor 2 = twice the recipe."""
        return [dict(zip(('id', 'recipe', 'factor'), r)) for r in self.db.execute('SELECT id, recipe, factor FROM plan ORDER BY id')]
    def add_plan(self, recipe, factor=1):
        with self.db: self.db.execute('DELETE FROM plan WHERE recipe = ?', (recipe,)); self.db.execute('INSERT INTO plan (recipe, factor) VALUES (?,?)', (recipe, factor))
    def drop_plan(self, recipe, shopping=False):
        """shopping: take what only this dish needs off the list too. -> how many things"""
        with self.db: self.db.execute('DELETE FROM plan WHERE recipe = ?', (recipe,))
        some = [x['id'] for x in self.shopping() if x['recipe'] == recipe] if shopping else []
        with self.db: self.db.executemany('DELETE FROM shopping WHERE id = ?', [(n,) for n in some])
        return len(some)

    def tools(self):
        """{tool: True or False}, only what you told us. A tool that is not in it was never asked, so it is not known. Nothing told at all: {}"""
        return {t: yes for t, yes in self.get('tools', {}).items() if t in TOOLS}
    def set_tools(self, some):
        """{tool: True or False}. Changes only these; the others stay as they were."""
        if wrong := set(some) - set(TOOLS): raise ValueError(f'no such tool: {", ".join(sorted(wrong))}')
        self.set('tools', {**self.get('tools', {}), **{t: bool(yes) for t, yes in some.items()}})
    def diet(self):
        """The standard diet: '' (everything) or one of DIETS"""
        return d if (d := self.get('diet', '')) in DIETS else ''
    def set_diet(self, diet):
        if diet and diet not in DIETS: raise ValueError(f'no such diet: {diet}')
        self.set('diet', diet or '')

    def dislikes(self):
        """Ingredients you never want to see, in the order you said so. No allergy: those are apart"""
        return self.get('dislikes', [])
    def dislike(self, ingredient, on=True):
        """on=False: take it off again"""
        self.set('dislikes', [i for i in self.dislikes() if i != ingredient] + [ingredient] * bool(on))
    def per_serving(self):
        """{nutrient: (at least or None, at most or None)}: your own standard for one serving. Not in it = any"""
        return {n: tuple(x) for n, x in self.get('per_serving', {}).items() if n in PER_SERVING}
    def per_100(self):
        """The same, for 100 g of a dish"""
        return {n: tuple(x) for n, x in self.get('per_100', {}).items() if n in PER_100}
    def set_per_100(self, some): self._set_standard('per_100', PER_100, some)
    def set_per_serving(self, some): self._set_standard('per_serving', PER_SERVING, some)
    def _set_standard(self, key, known, some):
        """{nutrient: (at least, at most)}. Changes only these; (None, None) takes one off."""
        for n, (least, most) in some.items():
            if n not in known: raise ValueError(f'no standard for {n}')
            if not all(x is None or 0 <= x <= known[n] for x in (least, most)) or None not in (least, most) and least > most: raise ValueError(f'{n}: from {least} to {most} cannot be right')
        self.set(key, {n: x for n, x in {**self.get(key, {}), **some}.items() if tuple(x) != (None, None)})
    def about(self):
        """{sex: 'women' or 'men', age, after_menopause}, only what you told. {} = nothing told: then the goals are the highest for an adult"""
        said = self.get('about', {})
        if 'sex' not in said and self.get('reference') in ('men', 'women'): said = {**said, 'sex': self.get('reference')}      # chosen on Me, before we asked for it here
        return {**({'sex': said['sex']} if said.get('sex') else {}), **({'age': self.today().year - said['born']} if said.get('born') else {}), **({'after_menopause': True} if said.get('after_menopause') else {})}
    def set_about(self, **some):
        """sex: 'women', 'men' or None. born: a year or None. after_menopause: True or False. Changes only what you give."""
        if wrong := set(some) - {'sex', 'born', 'after_menopause'}: raise ValueError(f'we do not ask for {", ".join(sorted(wrong))}')
        if some.get('sex') not in (None, 'women', 'men'): raise ValueError('the official amounts are for women or for men; leave it empty for the highest')
        if some.get('born') is not None and not 18 <= self.today().year - some['born'] <= 120: raise ValueError('the amounts are for adults, from 18 years: give the year you were born, or leave it empty')
        self.set('about', {**self.get('about', {}), **some})
    def picks(self):
        """Your own quick picks: {name: {choices, picture}}, the oldest first. Filters.pick opens the choices"""
        return self.get('picks', {})
    def save_pick(self, name, choices, picture=None, old=None):
        """choices: from Filters.choices. picture: an ingredient. old: the name it had, to change one; it keeps its place."""
        name, some = ' '.join(name.split()), self.picks()
        if not 0 < len(name) <= 40: raise ValueError('a name of 1 to 40 letters, please')
        taken = {n.lower(): n for n in some if n != old}
        if name.lower() in taken: raise ValueError(f'there is a quick pick {taken[name.lower()]} already')
        if old is not None and old not in some: raise ValueError(f'no quick pick {old}')
        new = dict(choices=choices, picture=picture)
        self.set('picks', {(name if n == old else n): (new if n == old else x) for n, x in some.items()} if old is not None else {**some, name: new})
    def drop_pick(self, name): self.set('picks', {n: x for n, x in self.picks().items() if n != name})

    def get(self, key, default=None):
        r = self.db.execute('SELECT value FROM setting WHERE key = ?', (key,)).fetchone(); return json.loads(r[0]) if r else default
    def set(self, key, value):
        with self.db: self.db.execute('INSERT INTO setting VALUES (?,?) ON CONFLICT (key) DO UPDATE SET value = excluded.value', (key, json.dumps(value)))
