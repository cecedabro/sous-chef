"""The recipe page: the numbers with where they come from, saving, and going on where you were."""
import re
import unittest
from html import unescape

from app.logic.filters import Filters
from app.logic.find import Finder
from app.logic.kitchen import Kitchen
from app.web import create
from fastapi.testclient import TestClient


class Recipe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kitchen = Kitchen(':memory:')
        cls.app = create(cls.kitchen)
        cls.web = TestClient(cls.app, base_url='http://localhost', headers={'origin': 'http://localhost'})
        cls.k = cls.app.state.k
        per = lambda what: next(r for r, s in cls.k.recipe_servings.items() if s.per == what and (what != 'dish' or not s.weighed.grams))      # a dish whose weight we do not know
        cls.person, cls.dish, cls.none = per('serving'), per('dish'), per('')

    def page(self, r, query=''):
        got = self.web.get(f'/recipe/{r}{query}')
        self.assertEqual(got.status_code, 200)
        return unescape(got.text)

    @staticmethod
    def energy(page):
        return float(re.search(r'data-key="energy-kcal".*?<b>(?:[≥≈] )?([\d,.]+) kcal', page, re.S)[1].replace(',', ''))

    def test_the_page_shows_the_numbers_of_the_engine(self):
        """100 g when we know what the dish weighs, else one serving or the whole dish"""
        filters = Filters(Finder(self.k))
        for what, get in (('serving', lambda r: filters.serving(r, self.kitchen.about()).parts), ('dish', filters.whole_dish)):
            for r in [r for r, s in self.k.recipe_servings.items() if s.per == what][::120]:
                hundred, page = filters.per_100(r), self.page(r)
                want = (hundred.parts if hundred.known else get(r))['energy-kcal'].amount
                self.assertIn('Nutrition ' + ('per 100 g' if hundred.known else {'serving': 'for one person', 'dish': 'of the whole dish'}[what]) + ', an estimate', page, r)
                if want is not None:
                    self.assertAlmostEqual(self.energy(page), want, delta=max(1, want * .01), msg=r)

    def test_100_g_says_what_it_is_and_never_a_share_of_a_day(self):
        filters = Filters(Finder(self.k))
        r = next(r for r, s in self.k.recipe_servings.items() if s.per == 'serving' and filters.per_100(r).known)
        for query in ('', '?value=iron', '?value=protein'):
            page = self.page(r, query)
            self.assertIn(filters.per_100(r).says, page)
            for words in ('of a day', 'share of a day', '% of a week'):
                self.assertNotIn(words, page)
        self.assertIn('Iron, in 100 g', self.page(r, '?value=iron'))
        page = self.page(r, '?per=portion&value=iron')
        self.assertIn('Iron, for one person', page)
        self.assertIn('of a day', page)

    def test_at_least_only_where_it_is_true(self):
        """What is missing in 100 g has a weight too, so the real number can be lower. Of one serving it can only be higher"""
        filters = Filters(Finder(self.k))
        r = next(r for r, s in self.k.recipe_servings.items() if s.per == 'serving' and (p := filters.per_100(r)).known and p.parts['energy-kcal'].amount and p.parts['energy-kcal'].missing)
        page = self.page(r, '?value=energy-kcal')
        self.assertIn('≈ ', page)
        self.assertNotIn('≥ ', page)
        self.assertNotIn('At least', page)
        self.assertIn('≥ ', self.page(r, '?per=portion'))

    def test_a_portion_that_cannot_be_says_so(self):
        filters = Filters(Finder(self.k))
        r, doubt = next((r, d) for r, s in self.k.recipe_servings.items() if s.per == 'serving' and filters.per_100(r).known for d in [filters.serving(r, {}).doubt] if d)
        self.assertNotIn(doubt, self.page(r))
        self.assertIn(doubt, self.page(r, '?per=portion'))

    def test_the_card_says_of_what_the_numbers_are(self):
        self.assertIn(' per 100 g</p>', unescape(self.web.get('/cook?q=potato').text))
        only = unescape(self.web.get('/cook?f=1&protein=20&protein-is=least').text)
        self.assertIn(' in one serving</p>', only)
        self.assertNotIn(' per 100 g</p>', only)

    def test_numbers_always_stand_with_the_disclaimer(self):
        for r in (self.person, self.dish):
            self.assertIn('Not measured, and not medical advice', self.page(r))
        self.assertIn('No numbers: ' + self.k.recipe_servings[self.none].why, self.page(self.none))

    def test_more_people_is_the_same_for_one_person_and_more_for_the_dish(self):
        self.assertEqual(self.energy(self.page(self.person, '?x=1')), self.energy(self.page(self.person, '?x=2')))
        self.assertAlmostEqual(self.energy(self.page(self.dish, '?x=2')) / self.energy(self.page(self.dish, '?x=1')), 2, delta=.05)

    def test_a_whole_dish_never_stands_next_to_a_day(self):
        for query in ('', '?value=iron', '?value=protein'):
            page = self.page(self.dish, query)
            self.assertIn('of the whole dish', page)
            self.assertNotIn('of a day', page)
            self.assertNotIn('share of a day', page)

    def test_a_normal_portion(self):
        filters = Filters(Finder(self.k))
        r, p = next((r, p) for r in self.k.recipe_servings for p in [filters.normal_portion(r)] if p)
        for x in ('?x=1', '?x=3'):                                          # more of the dish is not a bigger bowl
            page = self.page(r, x)
            part = page[page.index('class="portion"'):][:1200]
            self.assertIn(f'For {p.words}, {p.grams} g', part)
            self.assertIn(p.says, part)
            self.assertIn(p.url, part)
            self.assertAlmostEqual(float(re.search(r'([\d,.]+) kcal', part)[1].replace(',', '')), p.parts['energy-kcal'].amount, delta=5)
        self.assertNotIn('class="portion"', self.page(self.person))

    def test_a_state_is_said_once(self):
        filters = Filters(Finder(self.k))
        r, food = next((r, g.food) for r, s in self.k.recipe_servings.items() if s.per for g in filters.breakdown(r, 'protein').gives if g.share >= 1 and g.food.endswith(', raw') and g.state == 'raw')
        page = self.page(r, '?value=protein')
        self.assertIn(food, page)
        self.assertNotRegex(page, r', raw(</a>)?, raw')

    def test_a_number_shows_where_it_comes_from(self):
        self.assertNotIn('class="gives"', self.page(self.person))
        page = self.page(self.person, '?value=protein')
        part = page[page.index('class="gives"'):]
        for words in ('/learn/ingredients/', 'The recipe:', 'The table:', 'Cooking:'):
            self.assertIn(words, part)

    def test_the_parts_make_the_total(self):
        page = self.page(self.person, '?value=protein')
        shares = [int(x) for x in re.findall(r'aria-label="(\d+)% of the Protein"', page)]
        self.assertTrue(90 <= sum(shares) <= 102, shares)

    def test_an_unknown_value_just_shows_the_page(self):
        self.assertNotIn('class="gives"', self.page(self.person, '?value=nonsense'))
        self.assertNotIn('class="gives"', self.page(self.none, '?value=iron'))

    def test_save_and_take_off(self):
        self.web.post('/save', data={'recipe': self.person, 'back': '/cook'})
        self.assertIn('/recipe/' + self.person, self.web.get('/saved').text)
        self.assertIn('href="/saved"', self.web.get('/cook').text)
        self.web.post('/save', data={'recipe': self.person, 'off': '1'})
        self.assertNotIn('/recipe/' + self.person, self.web.get('/saved').text)
        self.assertEqual(self.web.post('/save', data={'recipe': 'no/such'}).status_code, 404)

    def test_go_on_where_you_were(self):
        tick = lambda step, on='1', x=2: self.web.post('/cooking/tick', data={'recipe': self.person, 'step': step, 'on': on, 'x': x})
        self.assertEqual(tick(1).json(), {'done': [1]})
        for url in ('/', '/cook'):
            self.assertIn(f'href="/recipe/{self.person}?x=2#step-2"', self.web.get(url).text)
        page = self.page(self.person)
        self.assertRegex(page, r'id="step-1" class="past"')
        self.assertIn('data-x="2.0"', page)
        self.assertEqual(tick(1, on='').json(), {'done': []})
        tick(1)
        self.web.post('/cooking/stop', data={'recipe': self.person})
        self.assertNotIn('class="go-on"', self.web.get('/').text)
        self.assertEqual((tick(0).status_code, tick(999).status_code, tick(1, x=99).status_code), (400, 400, 400))


if __name__ == '__main__':
    unittest.main()
