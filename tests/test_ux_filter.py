"""The filter on Cook and the box in the kitchen: what is chosen, its address, and what Me keeps."""
import re
import unittest
from html import unescape

from app.logic.kitchen import Kitchen
from app.web import create
from fastapi.testclient import TestClient


class Filter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.k = Kitchen(':memory:')
        cls.web = TestClient(create(cls.k), base_url='http://localhost', headers={'origin': 'http://localhost'})

    def setUp(self):
        for i in ('salmon', 'leek', 'potato', 'butter', 'rice', 'egg', 'onion', 'lemon'):
            self.k.put(i)
        for key, value in (('allergies', ['peanut']), ('dislikes', ['olive']), ('diet', ''), ('tools', {}), ('picks', {}), ('look', {})):
            self.k.set(key, value)

    def get(self, **query):
        r = self.web.get('/cook', params=query)
        self.assertEqual(r.status_code, 200)
        return r.text

    @staticmethod
    def here(page):
        return unescape(re.search(r'data-here="([^"]*)"', page)[1])

    @staticmethod
    def total(page):
        return int(re.search(r'Show ([\d,]+) dish', page)[1].replace(',', ''))

    def test_the_address_holds_only_what_differs_from_me(self):
        self.assertEqual(self.here(self.get(f=1, allergy='peanut', without='olive', diet='', meal='dinner')), '/cook')
        self.assertEqual(self.here(self.get(f=1, allergy=['peanut', 'milk'], without='olive', minutes='30')), '/cook?minutes=30&also=milk')

    def test_an_old_address_never_hides_a_new_allergy(self):
        old = self.here(self.get(f=1, allergy='peanut', without='olive', minutes='30'))
        self.k.set('allergies', ['peanut', 'milk'])
        self.assertIn('No peanut +2', self.web.get(old).text)

    def test_an_allergy_that_is_off_is_never_silent(self):
        page = self.get(allow='peanut')
        self.assertIn('Peanut not left out now', page)
        self.assertEqual(self.k.get('allergies'), ['peanut'])

    def test_each_filter_leaves_dishes_out(self):
        every = self.total(self.get())
        for one in (dict(minutes=30), dict(home='few'), dict(cuisine='Europe'), dict(effort='easy'), dict(diet='vegetarian'), dict(also='milk'), dict(no='tomato'), dict(lack='oven')):
            self.assertTrue(0 < self.total(self.get(**one)) < every, one)

    def test_a_whole_region_says_more_than_its_cuisines(self):
        self.assertEqual(self.here(self.get(f=1, allergy='peanut', without='olive', cuisine=['greek', 'Europe', 'thai'])), '/cook?cuisine=Europe&cuisine=thai')

    def test_words_become_a_filter(self):
        self.assertEqual(self.here(self.get(q='vegan curry')), '/cook?q=curry&diet=vegan')

    def test_strange_values_do_no_harm(self):
        for one in (dict(minutes='²'), dict(minutes='9' * 30), dict(cuisine='atlantis'), dict(diet='x'), dict(effort='x'), dict(also='x'), dict(no='x'), dict(lack='x'), dict(open='x'), dict(edit='x', open='new'), dict(home='x'), dict(meal='x')):
            self.get(**one)

    def test_a_word_we_do_not_know_is_said(self):
        page = self.get(add='tomaat, glorp')
        self.assertIn('I do not know: glorp', page)
        self.assertEqual(self.here(page), '/cook?no=tomato')

    def test_a_quick_pick_never_holds_allergies(self):
        form = {'f': 1, 'minutes': '30', 'effort': 'easy', 'lack': 'oven', 'pick-name': 'Monday', 'pick-keep': ['minutes', 'allergies', 'tools'], 'pick-art': 'rice', 'pick-do': 'keep'}
        self.web.post('/cook/pick', data=form)
        self.assertEqual(self.k.picks(), {'Monday': {'choices': {'minutes': 30}, 'picture': 'rice'}})
        self.assertIn('Monday', self.get())
        self.assertIn('already', self.web.post('/cook/pick', data=form).text)
        self.web.post('/cook/pick', data={'pick-old': 'Monday', 'pick-name': 'Tuesday', 'pick-keep': 'minutes', 'pick-art': 'egg', 'pick-do': 'keep'})
        self.assertEqual(list(self.k.picks()), ['Tuesday'])
        self.web.post('/cook/pick', data={'pick-old': 'Tuesday', 'pick-do': 'drop'})
        self.assertEqual(self.k.picks(), {})

    def test_my_standard(self):
        self.web.post('/cook/standard', data={'diet': 'vegetarian', 'keep': 'diet'})
        self.assertEqual(self.k.diet(), 'vegetarian')
        self.web.post('/cook/standard', data={'yes': 'olive', 'no': 'tomato', 'keep': 'without'})
        self.assertEqual(self.k.dislikes(), ['tomato'])
        self.web.post('/cook/standard', data={'lack': 'wok', 'keep': 'tools'})
        self.assertIs(self.k.tools()['wok'], False)
        self.assertIs(self.k.tools()['oven'], True)
        self.assertEqual(self.here(self.get()), '/cook')
        self.assertEqual(self.web.post('/cook/standard', data={'keep': 'allergies'}).status_code, 400)

    def test_the_box_in_the_kitchen(self):
        self.web.post('/look', data={'show': ['days', 'x'], 'sort': 'name'})
        page = self.web.get('/').text
        self.assertIn('data-hide="amount added used"', page)
        fridge = re.findall(r'data-key="([^"]+)" data-open', page[page.index('data-place="fridge"'):page.index('data-place="freezer"')])
        self.assertEqual(fridge, sorted(fridge))


if __name__ == '__main__':
    unittest.main()
