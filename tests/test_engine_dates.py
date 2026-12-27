"""When a thing came into the kitchen, and when you last cooked with it."""
import datetime as dt
import sqlite3
import tempfile
import unittest
from pathlib import Path

from app.logic.kitchen import Dates, Kitchen

TODAY = dt.date.today()
AGO = lambda n: TODAY - dt.timedelta(days=n)


class KitchenDates(unittest.TestCase):
    def setUp(self):
        self.s = Kitchen(':memory:')

    def put(self, days_ago, *what, **more):
        """As if it was done that many days ago"""
        batch = self.s.put(*what, **more)
        self.s.db.execute('UPDATE event SET at = ? WHERE batch = ?', (f'{AGO(days_ago)}T12:00:00', batch))
        return batch

    def cook(self, days_ago, items=(), used=(), **more):
        return self.s.cooked('x', 'X', [(i, 100) for i in items], used, 1, 2, AGO(days_ago).isoformat(), **more)[0]

    def test_new_is_added_and_not_yet_used(self):
        self.put(5, 'cheddar')
        self.assertEqual(self.s.dates(), {'cheddar': Dates(AGO(5), None)})

    def test_another_amount_place_or_date_is_not_added(self):
        self.put(5, 'cheddar')
        self.put(3, 'cheddar', 'low')
        self.put(2, 'cheddar', 'have', 'freezer', AGO(-9).isoformat())
        self.assertEqual(self.s.dates()['cheddar'], Dates(AGO(5), None))

    def test_gone_and_back_starts_again(self):
        self.put(9, 'milk')
        self.cook(7, ['milk'])
        self.put(6, 'milk', 'gone')
        self.assertEqual(self.s.dates(), {})
        self.put(1, 'milk')
        self.assertEqual(self.s.dates()['milk'], Dates(AGO(1), None))

    def test_bought_again_while_you_still_had_some(self):
        self.put(9, 'milk', 'low')
        self.s.want('milk', 'Milk')
        batch = self.put(1, 'milk')
        self.s.buy([self.s.shopping()[0]['id']], batch)
        self.assertEqual(self.s.dates()['milk'].added, AGO(1))
        self.s.undo(batch)
        self.assertEqual(self.s.dates()['milk'].added, AGO(9))

    def test_the_last_dish_counts(self):
        self.put(9, 'onion')
        self.cook(6, ['onion'])
        last = self.cook(2, ['onion', 'egg'])
        self.assertEqual(self.s.dates(), {'onion': Dates(AGO(9), AGO(2))})          # an egg we never had is not in the kitchen
        self.s.undo(last)
        self.assertEqual(self.s.dates()['onion'].used, AGO(6))

    def test_taken_for_a_dish_that_names_it_otherwise(self):
        self.put(9, 'cheddar')
        self.cook(3, ['cheese'], ['cheddar'])
        self.assertEqual(self.s.dates()['cheddar'], Dates(AGO(9), AGO(3)))

    def test_a_dish_from_before_it_came_is_not_its_use(self):
        self.put(2, 'onion')
        self.cook(4, ['onion'])
        self.assertIsNone(self.s.dates()['onion'].used)

    def test_leftovers_are_not_use(self):
        self.put(9, 'onion')
        self.cook(4, ['onion'])
        self.cook(3, ['onion'], leftovers=True)
        self.assertEqual(self.s.dates()['onion'].used, AGO(4))

    def test_a_kitchen_from_an_older_version(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'kitchen.db'
            old = Kitchen(path)
            old.put('onion')
            old.cooked('x', 'X', [('onion', 100)], [])
            old.db.db.close()
            with sqlite3.connect(path) as db:
                db.execute('ALTER TABLE meal DROP COLUMN leftovers')
            db.close()
            new = Kitchen(path)
            self.assertEqual((new.dates()['onion'], len(new.meals())), (Dates(TODAY, TODAY), 1))
            new.db.db.close()


if __name__ == '__main__':
    unittest.main()
