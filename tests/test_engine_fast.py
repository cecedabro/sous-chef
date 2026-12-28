"""Fast pages, saved recipes, and how far you were. Speed is counted in work, not in seconds: a busy computer must not make this fail."""
import datetime as dt
import sqlite3
import tempfile
import unittest
from pathlib import Path

from starlette.testclient import TestClient

from app.logic.find import Finder
from app.logic.kitchen import SCHEMA, Kitchen
from app.web import create

FOOD = 'butter egg milk onion garlic potato rice pasta flour cheese canned-tomato chicken-breast salmon carrot leek lemon cumin soy-sauce'.split()


class Fast(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kitchen = Kitchen(':memory:')
        for i in FOOD:
            cls.kitchen.put(i, place='fridge')
        cls.app = create(cls.kitchen)
        cls.page = TestClient(cls.app, base_url='http://localhost')

    def work(self, path):
        """-> (how many recipes were compared with the kitchen, how many questions the knowledge database got)"""
        finder, asked, compared, real = self.app.state.finder, [], [], Finder.compare
        finder.compare = lambda recipe, near: compared.append(recipe) or real(finder, recipe, near)
        self.app.state.k.db.set_trace_callback(asked.append)
        try:
            self.assertEqual(self.page.get(path).status_code, 200)
        finally:
            del finder.compare
            self.app.state.k.db.set_trace_callback(None)
        return len(compared), len(asked)

    def test_the_same_kitchen_is_not_compared_twice(self):
        for path in ('/', '/cook'):
            self.page.get(path)
            compared, asked = self.work(path)
            self.assertEqual(compared, 0, path)
            self.assertLess(asked, 300, path)                               # it was 9,500

    def test_something_new_is_compared_once(self):
        self.app.state.context.filters.warm()                               # as python -m app does at the start
        self.page.get('/')
        self.kitchen.put('broccoli', place='fridge')
        compared, _ = self.work('/')
        self.assertGreater(compared, 100)                                   # the new food does count
        self.assertLessEqual(compared, len(self.app.state.finder.info))     # Kitchen looked at everything twice
        self.assertEqual(self.work('/cook')[0], 0)                          # and Cook uses what Kitchen found

    def test_it_never_shows_an_old_answer(self):
        finder, stock = self.app.state.finder, {i: 1 for i in FOOD}
        before = finder.find(stock, limit=None)
        self.assertEqual(finder.find(stock, limit=None), before)
        less = {i: 1 for i in FOOD if i != 'salmon'}
        self.assertNotEqual(finder.find(less, limit=None), before)
        soon = finder.find(stock, soon={'salmon'}, limit=None)
        self.assertTrue(any(h.soon for h in soon))
        self.assertFalse(any(h.soon for h in finder.find(stock, limit=None)))
        self.assertEqual({h.id: h.have for h in Finder(finder.k).find(less, limit=None)}, {h.id: h.have for h in finder.find(less, limit=None)})

    def test_an_allergy_counts_at_once(self):
        finder, kitchen = self.app.state.finder, Kitchen(':memory:')
        self.assertFalse(finder.avoid(kitchen)('salmon'))
        kitchen.set('allergies', ['fish'])
        self.assertTrue(finder.avoid(kitchen)('salmon'))
        kitchen.set('vulnerable', True)
        self.assertTrue(finder.avoid(kitchen)('red-wine'))


class Clock(Kitchen):
    """A kitchen where we decide what time it is"""
    time = dt.datetime(2026, 12, 28, 18, 0)
    def now(self): return self.time
    def today(self): return self.time.date()


class Busy(unittest.TestCase):
    def setUp(self): self.k = Clock(':memory:')
    def later(self, **more): self.k.time += dt.timedelta(**more)
    def tick(self, n, **more): return self.k.tick('f/fish-pie', 'Fish Pie', 9, n, **more)

    def test_saved(self):
        self.k.save_recipe('f/fish-pie', 'Fish Pie'); self.later(minutes=1); self.k.save_recipe('p/pizza-dough', 'Pizza Dough'); self.later(minutes=1); self.k.save_recipe('f/fish-pie', 'Fish Pie')
        self.assertEqual([x['title'] for x in self.k.saved()], ['Pizza Dough', 'Fish Pie'])
        self.k.unsave_recipe('p/pizza-dough'); self.k.unsave_recipe('never/saved')
        self.assertEqual(self.k.saved(), [{'recipe': 'f/fish-pie', 'title': 'Fish Pie', 'at': '2026-12-28T18:00:00'}])

    def test_step_by_step(self):
        self.assertIsNone(self.k.progress('f/fish-pie'))
        self.tick(1, factor=2); self.later(minutes=5); self.tick(3)
        got = self.tick(2)
        self.assertEqual(got, {'recipe': 'f/fish-pie', 'title': 'Fish Pie', 'done': [1, 2, 3], 'steps': 9, 'next': 4, 'factor': 2.0, 'started': '2026-12-28T18:00:00', 'at': '2026-12-28T18:05:00'})
        self.assertEqual(self.tick(1, on=False)['next'], 1)
        self.assertEqual(self.tick(None, factor=.5)['done'], [2, 3])
        for wrong in (dict(step=0), dict(step=10), dict(factor=0)):
            with self.assertRaises(ValueError):
                self.k.tick('f/fish-pie', 'Fish Pie', 9, **wrong)

    def test_two_at_once_and_all_done(self):
        self.tick(1); self.later(minutes=1)
        self.assertIsNone(self.k.tick('s/sauce', 'Sauce', 1, 1)['next'])
        self.assertEqual([x['title'] for x in self.k.going()], ['Sauce', 'Fish Pie'])
        self.k.stop('s/sauce')
        self.assertEqual([x['title'] for x in self.k.going()], ['Fish Pie'])

    def test_quiet_by_itself(self):
        self.tick(5); self.later(hours=23)
        self.assertEqual(self.k.going()[0]['done'], [5])
        self.later(hours=2)
        self.assertEqual((self.k.going(), self.k.progress('f/fish-pie')), ([], None))
        self.assertEqual(self.tick(1)['done'], [1])                         # a new start

    def test_logging_finishes_it_and_undo_brings_it_back(self):
        self.tick(1)
        batch, _ = self.k.cooked('f/fish-pie', 'Fish Pie', [], [], 1, 4, leftovers=True)
        self.assertEqual(len(self.k.going()), 1)                            # eating leftovers is not cooking
        batch, _ = self.k.cooked('f/fish-pie', 'Fish Pie', [], [])
        self.assertEqual(self.k.going(), [])
        self.k.undo(batch)
        self.assertEqual(self.k.going()[0]['done'], [1])
        self.k.finish('f/fish-pie')
        self.assertEqual(self.k.going(), [])

    def test_a_kitchen_from_before(self):
        """The database of 0.8.1 has no saved recipes and no steps. Everything in it stays"""
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'kitchen.db'
            old = sqlite3.connect(path)
            old.executescript('\n'.join(x for x in SCHEMA.split(';') if 'EXISTS saved' not in x and 'EXISTS cooking' not in x and x.strip()).replace('\nCREATE', ';\nCREATE') + ';')
            old.execute("INSERT INTO event (at, batch, ingredient, level, place) VALUES ('2026-12-27T10:00:00', 1, 'salmon', 'have', 'fridge')")
            old.execute("INSERT INTO setting VALUES ('allergies', '[\"nut\"]')")
            old.commit(); old.close()
            for _ in range(2):                                              # opening it again changes nothing
                k = Kitchen(path)
                self.assertEqual((list(k.stock()), k.get('allergies')), (['salmon'], ['nut']))
                k.save_recipe('f/fish-pie', 'Fish Pie'); k.tick('f/fish-pie', 'Fish Pie', 9, 1)
                self.assertEqual((len(k.saved()), k.progress('f/fish-pie')['next']), (1, 2))
                k.db.db.close()


if __name__ == '__main__':
    unittest.main()
