"""The filter in Learn: what is chosen, its address, and what must always stand with a number."""
import re
import unittest
from html import unescape

from app.logic.find import Finder
from app.logic.foods import Foods, FoodWish
from app.logic.kitchen import Kitchen
from app.web import create
from fastapi.testclient import TestClient


class FindAFood(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kitchen = Kitchen(':memory:')
        app = create(cls.kitchen)
        cls.web, cls.k = TestClient(app, base_url='http://localhost', headers={'origin': 'http://localhost'}), app.state.k
        cls.foods = Foods(Finder(cls.k))

    def setUp(self):
        self.kitchen.set('allergies', ['peanut'])
        self.kitchen.set('diet', '')

    def get(self, query=''):
        r = self.web.get('/learn/find' + query)
        self.assertEqual(r.status_code, 200, query)
        return unescape(r.text)

    here = staticmethod(lambda page: re.search(r'data-here="([^"]*)"', page)[1])
    hits = staticmethod(lambda page: re.findall(r'<li class="hit" data-key="([^"]+)"', page))
    total = staticmethod(lambda page: int(re.search(r'Show ([\d,]+) food', page)[1].replace(',', '')))

    def test_most_iron_in_two_taps(self):
        self.assertIn('href="/learn/find"', self.web.get('/learn').text)
        first = self.get()
        url = re.search(r'<a class="chip" href="/learn/find(\?[^"]*)" data-soft>Iron</a>', first)[1]
        page = self.get(url)
        self.assertIn('Which food has the most iron?', page)
        want = self.foods.find(wish=FoodWish(allergies=('peanut',)), sort='iron', limit=50)
        self.assertEqual((self.hits(page), self.total(page)), ([h.id for h in want.hits], want.total))

    def test_a_number_never_stands_alone(self):
        page = self.get('?sort=iron')
        self.assertIn('you eat little of', page)
        self.assertIn('in 100 g', page)
        self.assertRegex(page, r'Of [\d,]+ we do not know the iron')
        self.assertIn('no proof', page)
        self.assertNotIn('free from', page)
        self.assertNotRegex(page, r'(raw|dried|cooked)</a>, \1\.')

    def test_a_normal_portion_gives_another_order(self):
        a, b = (self.hits(self.get('?sort=iron' + x)) for x in ('', '&per=portion'))
        self.assertNotEqual(a[:5], b[:5])
        self.assertIn('in a normal portion', self.get('?sort=iron&per=portion'))

    def test_the_address_holds_only_what_differs_from_me(self):
        self.assertEqual(self.here(self.get('?f=1&sort=name&allergy=peanut&diet=&per=100+g&iron=&iron-is=least&season=&home=')), '/learn/find')
        page = self.get('?f=1&sort=iron&iron=2,5&iron-is=least&salt=1&salt-is=most&season=winter&home=yes&allergy=milk&diet=vegan&group=vegetable&state=cooked&numbers=known&maybe=season&per=portion')
        here = self.here(page)
        for x in ('sort=iron', 'iron=least-2.5', 'salt=most-1', 'season=winter', 'home=yes', 'also=milk', 'allow=peanut', 'diet=vegan', 'group=vegetable', 'state=cooked', 'numbers=known', 'maybe=season', 'per=portion'):
            self.assertIn(x, here)
        self.assertEqual(self.here(self.get(here.removeprefix('/learn/find'))), here)
        self.assertIn('Peanut not left out now', page)

    def test_a_new_allergy_counts_in_an_old_link(self):
        before = self.total(self.get('?sort=iron'))
        self.kitchen.set('allergies', ['peanut', 'milk'])
        self.assertLess(self.total(self.get('?sort=iron')), before)

    def test_not_known_is_said_and_can_be_shown(self):
        page = self.get('?season=winter')
        self.assertRegex(page, r'Of [\d,]+ foods we do not know the season')
        self.assertIn(f'We know the season of only {len(self.k.seasons)} foods', page)
        self.assertLess(self.total(page), self.total(self.get('?season=winter&maybe=season')))

    def test_strange_words_do_no_harm(self):
        for q in ('?sort=nonsense', '?iron=abc', '?iron=least-1e9', '?group=x&season=y&per=z&state=q', '?q=%3Cscript%3E', '?page=99999', '?page=0', '?iron=-5', '?iron=most-0'):
            page = self.web.get('/learn/find' + q)
            self.assertEqual(page.status_code, 200, q)
            self.assertNotIn('<script>', page.text)
        self.assertEqual(self.web.get('/learn/find?page=abc').status_code, 404)

    def test_the_nutrient_pages_lead_to_it(self):
        self.assertIn('/learn/find?sort=iron', self.web.get('/learn/nutrients/iron').text)
        self.assertIn('/learn/find?group=vegetable', self.web.get('/learn?kind=ingredients&group=vegetable').text)
        for n in set(re.findall(r'/learn/nutrients/([\w-]+)', self.web.get('/learn?kind=nutrients').text)):
            for url in re.findall(r'href="/learn/find(\?sort=[^"]+)"', self.web.get(f'/learn/nutrients/{n}').text):
                self.assertIn('Which food has the most', self.get(url))

    def test_wild_plants_get_the_warning(self):
        self.assertIn('completely sure', self.get('?group=wild+plant'))
        self.assertNotIn('completely sure', self.get('?group=fruit'))

    def test_more(self):
        self.assertEqual((len(self.hits(self.get())), len(self.hits(self.get('?page=2')))), (50, 100))


if __name__ == '__main__':
    unittest.main()
