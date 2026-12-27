"""Effort, the filters that work together, your settings, and the numbers for the map."""
import datetime as dt
import sqlite3
import tempfile
import unittest
from pathlib import Path

from app.logic.filters import Filters, Wish
from app.logic.find import Finder
from app.logic.kitchen import Kitchen
from app.logic.tonight import Tonight
from engine import tools
from engine.answer import NO, UNKNOWN, YES
from engine.cuisines import world_map
from engine.effort import Work, effort
from engine.knowledge import Knowledge

K = Knowledge()
F = Filters(Finder(K))
HOME = {i: None for i in ('onion', 'garlic', 'tomato', 'egg', 'butter', 'flour', 'milk', 'olive-oil', 'rice', 'chicken', 'potato', 'carrot', 'spaghetti', 'cheddar')}


class Effort(unittest.TestCase):
    def test_three_levels(self):
        self.assertEqual(effort(Work(4, 5, None), {'mix', 'cut'}, 20).level, 'easy')
        self.assertEqual(effort(Work(9, 12, None), set('abcdef'), 45).level, 'some work')
        self.assertEqual(effort(Work(15, 30, None), set('abcdefgh'), 240).level, 'project')

    def test_the_reason(self):
        self.assertEqual(effort(Work(4, 5, None), {'mix', 'cut'}, 80).because, ('4 steps', '2 techniques: cut, mix', '1 h 20 min, says the recipe'))

    def test_time_not_known_is_said_and_not_guessed(self):
        e = effort(Work(4, 5, None), {'mix'}, None)
        self.assertEqual((e.time_known, e.because[-1]), (False, 'time not known'))

    def test_one_long_step_counts(self):
        quick, slow = effort(Work(8, 9, 10), {'boil'}, None), effort(Work(8, 9, 180), {'boil'}, None)
        self.assertEqual((quick.level, slow.level), ('easy', 'some work'))
        self.assertIn('one step alone takes 3 h', slow.because[-1])

    def test_long_steps_are_more_steps(self):
        self.assertIn('long ones', effort(Work(3, 24, None), {'mix'}, 30).because[0])

    def test_no_steps_is_not_known(self):
        self.assertIsNone(effort(None, {'mix'}, 30))


class Together(unittest.TestCase):
    def test_all_filters_hold_for_every_dish(self):
        wish = Wish(cuisine='italian', home='more', minutes=90, effort=('easy', 'some work'), diet='no meat', tools={t: True for t in tools.TOOLS})
        found = F.find(HOME, wish)
        self.assertTrue(found.hits)
        for h in found.hits:
            self.assertEqual({a.says for a in F.answers(h, wish).values()}, {YES}, h.id)
            self.assertIn(h.id, K.every_cuisine['italian'])
            self.assertLessEqual(F.finder.minutes[h.id], 90)
            self.assertLessEqual(len(h.missing) + len(h.unsure), 8)

    def test_it_says_what_it_hides(self):
        everything = F.find(HOME, Wish(), meal='dinner')
        some = F.find(HOME, Wish(minutes=30), meal='dinner')
        gone = some.hidden['minutes']
        self.assertEqual(len(some.hits) + gone.no + gone.unknown, len(everything.hits))
        self.assertEqual(some.unknown, gone.unknown)
        self.assertGreater(gone.unknown, 100)
        self.assertEqual(list(some.hidden), ['minutes'])

    def test_a_filter_counts_only_what_it_hides_alone(self):
        both = F.find(HOME, Wish(minutes=30, cuisine='italian'), meal='dinner')
        self.assertEqual(both.hidden['minutes'].unknown, sum(F.answers(h, Wish(minutes=30))['minutes'].says == UNKNOWN for h in F.find(HOME, Wish(cuisine='italian'), meal='dinner').hits))

    def test_a_longer_step_than_your_time_is_a_no(self):
        r = next(r for r, w in K.recipe_work.items() if (w.longest or 0) > 100 and not F.finder.minutes[r])
        self.assertEqual(F.in_time(type('Hit', (), {'id': r}), Wish(minutes=60)).says, NO)

    def test_meat_and_no_meat_never_overlap(self):
        for r in list(F.finder.info)[::60]:
            self.assertFalse(F.finder.suits(r, 'meat').says == F.finder.suits(r, 'no meat').says == YES, r)

    def test_a_filter_that_does_not_exist(self):
        for wrong in (dict(home='none'), dict(diet='keto'), dict(effort=('hard',)), dict(tools={'spaceship': True})):
            self.assertRaises(ValueError, Wish, **wrong)


class Settings(unittest.TestCase):
    def test_tools_and_diet(self):
        s = Kitchen(':memory:')
        self.assertEqual((s.tools(), s.diet()), ({}, ''))
        s.set_tools({'oven': True, 'wok': False})
        s.set_tools({'wok': True})
        s.set_diet('vegetarian')
        self.assertEqual((s.tools(), s.diet()), ({'oven': True, 'wok': True}, 'vegetarian'))
        self.assertEqual((F.standard(s, minutes=30).diet, F.standard(s, diet='').diet), ('vegetarian', ''))
        self.assertRaises(ValueError, s.set_tools, {'spaceship': True})
        self.assertRaises(ValueError, s.set_diet, 'keto')

    def test_the_kitchen_he_already_has(self):
        """A database of version 0.6.0 keeps everything, and can hold the new settings"""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'kitchen.db'
            old = sqlite3.connect(path)
            old.executescript('''CREATE TABLE event (id INTEGER PRIMARY KEY, at TEXT NOT NULL, batch INTEGER NOT NULL, ingredient TEXT NOT NULL, level TEXT NOT NULL, place TEXT NOT NULL, date TEXT, date_kind TEXT, undone INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE setting (key TEXT PRIMARY KEY, value TEXT NOT NULL);
                INSERT INTO event VALUES (1, '2026-12-01T10:00:00', 1, 'salmon', 'have', 'fridge', NULL, NULL, 0);
                INSERT INTO setting VALUES ('no_meat', 'true'), ('allergies', '["nut"]'), ('people', '2');''')
            old.commit()
            old.close()
            s = Kitchen(path)
            s.set_tools({'oven': True})
            s.set_diet('no meat')
            again = Kitchen(path)
            self.assertEqual((again.get('no_meat'), again.get('allergies'), again.get('people'), list(again.stock())), (True, ['nut'], 2, ['salmon']))
            self.assertEqual((again.tools(), again.diet()), ({'oven': True}, 'no meat'))

    def test_tonight_listens(self):
        s = Kitchen(':memory:')
        for i in HOME:
            s.put(i)
        s.set_diet('vegetarian')
        s.set_tools({'oven': False})
        s.today = lambda: dt.date(2026, 12, 27)
        picks = Tonight(K, F.finder, F.cuisines).picks(s, [], set())
        self.assertTrue(picks)
        for p in picks:
            self.assertEqual(F.finder.suits(p['id'], 'vegetarian').says, YES)
            self.assertNotEqual(tools.enough(K.recipe_tools.get(p['id']), {'oven': False}).says, NO)


class Map(unittest.TestCase):
    def test_numbers(self):
        m = world_map(K)
        place = {p.cuisine: p for p in m.places}
        self.assertEqual((place['dutch'].countries, place['dutch'].region, place['scottish'].place), ((('NL', 'Netherlands'),), 'Western Europe', 'Scotland'))
        self.assertEqual(place['dutch'].dishes, len(K.dishes_of['dutch']))
        self.assertIn('jewish', m.no_place)
        self.assertEqual(m.countries['GB'], len(K.dishes_of['scottish'] | K.dishes_of['british']))
        self.assertEqual(m.unknown + len(set().union(*K.dishes_of.values())), m.total)
        self.assertEqual(set(K.dishes_of) | set(K.world), set(place) | set(m.no_place))


if __name__ == '__main__':
    unittest.main()
