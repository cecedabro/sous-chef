"""One amount for a day on every page: EFSA, and the EU food label only where EFSA has no fixed amount."""
import re
import unittest
from html import unescape

from app.logic import goals
from app.logic.kitchen import Kitchen
from app.web import create
from fastapi.testclient import TestClient


class OneAmount(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kitchen = Kitchen(':memory:')
        cls.web = TestClient(create(cls.kitchen), base_url='http://localhost', headers={'origin': 'http://localhost'})

    def setUp(self):
        self.kitchen.set('reference', 'label')

    def get(self, url):
        r = self.web.get(url)
        self.assertEqual(r.status_code, 200, url)
        return unescape(r.text)

    def test_every_nutrient_page_says_its_amount_and_whose_it_is(self):
        pages = set(re.findall(r'/learn/nutrients/([\w-]+)', self.get('/learn?kind=nutrients')))
        self.assertGreater(len(pages), 20)
        for n in pages:
            page, day = self.get(f'/learn/nutrients/{n}'), goals.daily({})[n]
            self.assertIn(day.who, page, n)
            self.assertEqual(float(re.search(r'<b>([\d,.]+) ', page)[1].replace(',', '')), day.amount, n)

    def test_iron_is_the_same_everywhere(self):
        for said, amount in (('label', '16'), ('men', '11'), ('women', '16')):
            self.kitchen.set('reference', said)
            self.assertIn(f'<b>{amount} mg</b>', self.get('/learn/nutrients/iron'), said)
            self.assertIn(f'An adult needs {amount} mg a day', self.get('/learn/find'), said)
            self.assertIn(f'{amount} mg a day', self.get('/learn?kind=nutrients'), said)

    def test_the_page_of_a_food_names_both_sources(self):
        page = self.get('/learn/ingredients/spinach')
        for words in ('EFSA: the highest for women and men', 'the EU food label'):
            self.assertIn(words, page)

    def test_me_and_the_week_do_not_offer_the_label(self):
        me = self.get('/me')
        self.assertIn('EFSA, the highest for women and men', me)
        self.assertNotIn('Compare my week with', me)
        self.web.post('/me', data={'reference': 'men'})
        self.assertEqual(self.kitchen.about(), {'sex': 'men'})


if __name__ == '__main__':
    unittest.main()
