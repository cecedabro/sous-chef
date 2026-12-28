"""What the third round of readers found (docs/reviews/2026-12-27-round-3.md). One test for every bug, so it cannot come back."""
import collections
import datetime as dt
import tempfile
import unittest
from unittest import mock

from fastapi.testclient import TestClient

from app.logic import goals
from app.logic.find import Finder
from engine.recipe_text import in_digits, minutes
from app.logic.kitchen import Kitchen
from app.logic.tonight import MAIN, Tonight, a_dish, time_of
from app.web import create
from engine.knowledge import Knowledge
from engine import amounts
from engine.scale import scale, scale_step
from engine.units import metric

K = Knowledge()
F = Finder(K)
OF = collections.defaultdict(list)
for name, some in K.cuisines.items():
    for r in some:
        OF[r].append(name)
T = Tonight(K, F, OF)
SHELF = ['onion', 'garlic', 'salt', 'black-pepper', 'olive-oil', 'butter', 'flour', 'sugar', 'egg', 'milk', 'rice', 'pasta', 'tomato', 'lemon']


def kitchen(food, dates=None, **settings):
    k = Kitchen(':memory:')
    for f in food:
        k.put(f, 'have', 'fridge', None, None)
    for f, days in (dates or {}).items():
        k.put(f, 'have', 'fridge', (k.today() + dt.timedelta(days=days)).isoformat(), 'use_by')
    for name, value in settings.items():
        k.set(name, value)
    return k


class Dinner(unittest.TestCase):
    def test_the_main_thing_is_at_home(self):
        k = kitchen([*SHELF, 'chicken-breast', 'broccoli'])
        home = F.home(k.stock())
        picks = T.picks(k, [], [])
        self.assertTrue(picks)
        for p in picks:
            some, every = T.mains(p['id'])
            self.assertTrue(every, p['title'])                            # there is chicken, so it is about the chicken
            self.assertTrue(all(F.at_home(o, home) or F.maybe(o, k.stock()) for o in some), p['title'])

    def test_the_main_thing_is_at_home_on_every_day(self):
        """The ideas change with the date: this failed on 28 December 2026 and passed the day before"""
        k = kitchen([*SHELF, 'chicken-breast', 'broccoli'])
        for i in range(20):
            with mock.patch.object(Kitchen, 'today', lambda self, day=dt.date(2026, 12, 9) + dt.timedelta(days=i): day):
                for p in T.picks(k, [], []):
                    self.assertTrue(T.mains(p['id'])[1], (i, p['title']))

    def test_what_goes_first_comes_first(self):
        k = kitchen(SHELF, {'spinach': 1, 'salmon': 0})
        first = T.picks(k, [], {'spinach', 'salmon'})[0]
        self.assertIn('salmon, today is its last day', first['because'])
        self.assertLessEqual(first['minutes'], 75)

    def test_no_meat(self):
        for p in T.picks(kitchen([*SHELF, 'chicken-breast', 'chickpea', 'eggplant'], no_meat=True), [], []):
            self.assertFalse({K.group[o] for l in F.lines[p['id']] for o in l.options} & {'meat', 'fish'}, p['title'])

    def test_lesson_is_about_its_step(self):
        steps = [('', 'Fry the onions.'), ('', 'Brown the beef in the pan.')]
        from app.logic.tonight import lesson_for
        self.assertEqual(lesson_for(K, steps, ['beef', 'onion'])[0], 1)

    def test_an_indian_dish(self): self.assertEqual(a_dish('indian'), 'an Indian dish')


class Time(unittest.TestCase):
    def test_in_words(self):
        for text, m in (('cook, covered, for one hour', 60), ('for half an hour', 30), ('an hour and a half', 90), ('two hours', 120), ('simmer 20 minutes', 20)):
            self.assertEqual(minutes(text), m, text)

    def test_not_a_time(self): self.assertEqual(in_digits('one onion'), 'one onion')
    def test_before_the_end_is_no_timer(self): self.assertIsNone(minutes('15 minutes before the end, add it'))
    def test_until_tender_takes_time(self): self.assertGreaterEqual(time_of(None, [('', 'Boil the chicken until tender.'), ('', 'Add the rice and cook.')], 4)[0], 40)


class Amounts(unittest.TestCase):
    def test_eggs_in_a_step(self): self.assertEqual(scale_step('Beat the 8 eggs for 5 minutes', .5, {'egg'}), 'Beat the 8 eggs [4] for 5 minutes')
    def test_a_curry_is_not_17_kcal(self):
        food, _, _, heavy = goals.of_recipe(K, F.page('p/potato-chickpea-curry')['lines'])
        self.assertGreater(food['energy-kcal'][1], 700)
        self.assertEqual(heavy, [])                                       # a tin of coconut milk: the size that our other recipes name


class Food(unittest.TestCase):
    """What the auditor found in the links"""
    def kcal(self, i): return K.nutrition(i).values['energy-kcal'][1]

    def test_fresh_beans_are_not_dry_ones(self): self.assertLess(self.kcal('broad-bean'), 120)
    def test_blueberries(self): self.assertNotIn('no:06.502', K.nutrition('blueberry').code)
    def test_wine_has_no_salt(self): self.assertLess(K.nutrition('red-wine').values['salt'][1], .1)
    def test_xylitol_is_no_saccharin(self): self.assertNotEqual((K.nutrition('xylitol') or K.nutrition('honey')).values['energy-kcal'][1], 0)
    def test_calories_first(self): self.assertIn('energy-kcal', K.nutrition('cumin').values)
    def test_meat_is_not_vegetarian(self):
        self.assertEqual([i for i in K.names if K.group[i] in ('meat', 'fish') and K.diet(i).get('vegetarian') != 'no'], [])


class Weights(unittest.TestCase):
    def grams(self, i, line):
        w = amounts.grams(K, i, line)
        return w and round(w.grams)

    def test_lines(self):
        for i, line, g in (('flour', '1,000 g flour', 1000), ('beef', '1 lb 4 oz beef', 567), ('egg', '2 dozen eggs', 1320), ('onion', '1 small onion', 70), ('apple', '2 apples', 250),
                           ('chickpea', '1 can chickpeas', 253), ('beef', '4 fillets (24 ounces)', 680), ('tomato', '2 (400 g) cans tomatoes', 800), ('cinnamon', '1 stick cinnamon', None)):
            self.assertEqual(self.grams(i, line), g, line)

    def test_scale(self):
        for line, twice in (('1,000 g flour', '2000 g flour'), ('1 lb 4 oz beef', '2 lb 8 oz beef'), ('1 cup plus 2 tablespoons sugar', '2 cup plus 4 tablespoons sugar'), ('1-inch piece ginger', '1-inch piece ginger')):
            self.assertEqual(scale(line, 2), twice)

    def test_a_pizza_oven(self): self.assertEqual(metric('1000°F'), '1000°F (540 °C)')


class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kitchen = Kitchen(':memory:')
        cls.web = TestClient(create(cls.kitchen), base_url='http://localhost')

    def test_raw_beef_in_pregnancy(self):
        self.kitchen.set('vulnerable', True)
        for r in ('b/beef-carpaccio-i', 'b/beef-carpaccio-ii', 's/steak-tartare'):
            self.assertIn('raw or rosé', self.web.get('/recipe/' + r).text, r)
        self.kitchen.set('vulnerable', False)

    def test_no_freezing_advice_for_fried_fish(self):
        self.assertNotIn('freeze it first', self.web.get('/recipe/a/asian-grilled-salmon').text)
        self.assertIn('freeze it first', self.web.get('/recipe/g/gravlax').text)

    def test_too_little_counted_is_not_fine(self):
        k = Kitchen(':memory:')
        for n in range(6):
            k.cooked('x', 'Dish', [('carrot', 20, None), ('beef', None, None), ('rice', None, None)], [], 1, 2, None)
        page = TestClient(create(k), base_url='http://localhost').get('/week').text
        self.assertNotIn('doing fine', page)
        self.assertIn('could count too little', page)


class DutchWords(unittest.TestCase):
    def test_what_people_type(self):
        for word, i in (('paprika', 'bell-pepper'), ('peper', 'black-pepper'), ('winterwortels', 'carrot'), ('volkoren pasta', 'pasta'), ('ketjap', 'sweet-soy-sauce'), ('laurier', 'bay-leaf'), ('diepvries doperwten', 'pea'), ('rode peper', 'red-chili-pepper')):
            self.assertEqual(F.words.find(word), i, word)


if __name__ == '__main__':
    unittest.main()
