"""The kitchen page: his own food first, each thing with its four facts."""
import datetime as dt
import re
import unittest

from fastapi.testclient import TestClient

from app.context import ago, span
from app.logic.kitchen import Kitchen
from app.web import create


class KitchenPage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kitchen = Kitchen(':memory:')
        cls.web = TestClient(create(cls.kitchen), base_url='http://localhost', headers={'origin': 'http://localhost'})
        day = lambda n: (cls.kitchen.today() + dt.timedelta(n)).isoformat()
        for i, level, place, date in (('butter', 'low', 'fridge', None), ('salmon', 'have', 'fridge', day(1)), ('leek', 'have', 'fridge', day(5)), ('rice', 'have', 'cupboard', None),
                                      ('cumin', 'have', 'cupboard', None), ('potato', 'have', 'cupboard', None)):
            cls.kitchen.put(i, level, place, date)
        cls.kitchen.cooked('c/crispy-salmon', 'Crispy Salmon', [('salmon', 100)], [])

    def parts(self, url='/'):
        """{part: (is it hidden, [the words of each thing])}"""
        page = self.web.get(url).text
        return {name: (bool(hidden), re.findall(r'class="food"[^>]*aria-label="([^"]+)"', body))
                for name, hidden, body in re.findall(r'<section data-place="(\w+)"( hidden)?>(.*?)</section>', page, re.S)}

    def test_four_facts_and_the_most_urgent_first(self):
        fridge = self.parts()['fridge'][1]
        self.assertEqual(fridge, ['salmon, 1 day left, enough, added today, last cooked with today', 'leek, 5 days left, enough, added today, not cooked with yet',
                                  'butter, running low, added today, not cooked with yet'])

    def test_spices_have_their_own_place_and_an_empty_place_stays_away(self):
        parts = self.parts()
        self.assertEqual([len(parts[p][1]) for p in ('fridge', 'freezer', 'pantry', 'spices')], [3, 0, 2, 1])
        self.assertEqual([p for p, (hidden, _) in parts.items() if hidden], ['freezer'])

    def test_one_place(self):
        self.assertEqual([p for p, (hidden, _) in self.parts('/?in=spices').items() if not hidden], ['spices'])
        self.assertEqual([p for p, (hidden, _) in self.parts('/?in=freezer').items() if not hidden], ['freezer'])
        self.assertEqual(self.parts('/?in=garage'), self.parts())

    def test_a_change_brings_you_back_to_the_same_place(self):
        self.assertTrue('name="back" value="/?in=pantry"' in self.web.get('/?in=pantry').text)
        to = self.web.post('/stock', data={'ingredient': 'rice', 'level': 'have', 'back': '/?in=pantry'}, follow_redirects=False).headers['location']
        self.assertTrue(to.startswith('/?in=pantry&said='), to)

    def test_his_food_comes_before_the_ideas(self):
        page = self.web.get('/').text
        self.assertLess(page.index('data-place="spices"'), page.index('class="tonight"'))

    def test_eating_leftovers_is_not_cooking_with_it(self):
        kitchen = Kitchen(':memory:')
        web = TestClient(create(kitchen), base_url='http://localhost', headers={'origin': 'http://localhost'})
        yesterday = kitchen.today() - dt.timedelta(1)
        kitchen.put('salmon')
        kitchen.db.execute("UPDATE event SET at = ?", (f'{yesterday - dt.timedelta(1)}T10:00:00',))
        web.post('/cooked', data={'recipe': 'c/crispy-salmon', 'eaten': 1, 'servings': 4, 'left': 1, 'day': yesterday.isoformat()})
        self.assertEqual(kitchen.dates()['salmon'].used, yesterday)
        web.post('/leftover', data={'meal': kitchen.get('leftovers')[0]['meal'], 'eaten': 1})
        self.assertEqual(len(kitchen.meals()), 2)
        self.assertEqual(kitchen.dates()['salmon'].used, yesterday)

    def test_words_for_days(self):
        self.assertEqual([span(n) for n in (1, 2, 20, 21, 33, 60, 61, 150, 364, 365, 800)], ['1 day', '2 days', '20 days', '3 weeks', '4 weeks', '8 weeks', '2 months', '5 months', '12 months', '1 year', '2 years'])
        self.assertEqual([ago(n) for n in (0, 1, 9)], ['today', 'yesterday', '9 days ago'])


class Amounts(unittest.TestCase):
    """Three bars: 3, 2, 1 or 0 of them filled, and always a word for who does not see them"""
    def setUp(self):
        self.k = Kitchen(':memory:')
        self.web = TestClient(create(self.k), base_url='http://localhost', headers={'origin': 'http://localhost'})
        self.k.put('salmon', place='fridge')

    def test_every_level_can_be_chosen_and_is_said(self):
        for level, word, button in (('medium', 'medium left', 'Medium'), ('low', 'running low', 'Low'), ('have', 'enough', 'Enough')):
            self.assertEqual(self.web.post('/stock', data={'ingredient': 'salmon', 'level': level}).status_code, 200)
            page = self.web.get('/').text
            self.assertRegex(page, rf'data-open="d-salmon" aria-label="[^"]*{word}')
            self.assertIn(f'<span class="amount {level}"', page)
            self.assertRegex(page, rf'value="{level}" class="main">(?s:.)*?{button}</button>')

    def test_medium_is_at_home_in_a_recipe(self):
        for level, word in (('medium', 'have'), ('low', 'low')):
            self.web.post('/stock', data={'ingredient': 'salmon', 'level': level})
            self.assertIn(f'<small class="{word}">{word}</small>', self.web.get('/recipe/c/crispy-salmon').text)

    def test_the_pill_is_in_one_tab(self):
        for url in ('/', '/cook', '/learn'):
            tabs = self.web.get(url).text.split('<nav class="tabs"')[1].split('</nav>')[0]
            self.assertEqual((tabs.count('<i></i>'), tabs.count('class="on"')), (5, 1), url)


if __name__ == '__main__':
    unittest.main()
