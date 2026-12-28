"""Our own recipes: the text and the exact steps say the same, inside the limits of the sources, and they are the first answer."""
import re
import unittest
from html import unescape
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from app.logic.kitchen import Kitchen
from app.web import create
from engine import recipe
from engine.homemade import Homemade
from engine.matching import Matcher, key
from engine.methods import Methods

ROOT = Path(__file__).resolve().parent.parent
DOUGH = 'own/neapolitan-pizza-dough'


class Own(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.kitchen = Kitchen(':memory:')
        cls.app = create(cls.kitchen)
        cls.web, cls.k = TestClient(cls.app, base_url='http://localhost', headers={'origin': 'http://localhost'}), cls.app.state.k
        cls.exact = recipe.load('neapolitan-pizza-dough', cls.k.names, Methods())
        cls.grams = {i: sum(u.grams for _, u in cls.exact.uses_of(i)) for i in cls.exact.ingredients}

    def dishes(self, q):
        return list(dict.fromkeys(re.findall(r'href="/recipe/([^"?]+)', self.web.get('/cook', params={'q': q}).text)))

    def test_only_flour_water_salt_and_yeast(self):
        self.assertEqual(set(self.exact.ingredients), {'tipo-00-flour', 'water', 'salt', 'fresh-yeast'})
        named = {o for r, _, _, _, options in self.k.recipe_lines() if r == DOUGH for o in options}
        self.assertEqual(named, set(self.exact.ingredients))

    def test_inside_the_rules_of_naples(self):
        """AVPN 2024, 2.1.2: for 1 litre of water. Balls of 200 to 280 g, 12 to 24 hours in all"""
        per_litre = {i: g * 1000 / self.grams['water'] for i, g in self.grams.items()}
        for i, low, high in (('tipo-00-flour', 1600, 1800), ('salt', 40, 60), ('fresh-yeast', .1, 3)):
            self.assertTrue(low <= per_litre[i] <= high, (i, per_litre[i]))
        self.assertAlmostEqual(sum(self.grams.values()) / 4, 250, delta=2)
        rest = [s for s in self.exact.steps.values() if s.method == 'rest']
        self.assertGreaterEqual(sum(s.minutes for s in rest), 12 * 60)
        self.assertLessEqual(sum(s.minutes_to or s.minutes for s in rest), 24 * 60)

    def test_text_and_steps_have_the_same_weights(self):
        text = (ROOT/f'catalogue/{DOUGH}.md').read_text(encoding='utf-8')
        for i, g in self.grams.items():
            self.assertRegex(text, rf'(?m)^- {g:g} g ', i)

    def test_every_step_says_where_it_comes_from(self):
        for f in (ROOT/'knowledge/recipes').glob('*.yaml'):
            d = yaml.safe_load(f.read_text(encoding='utf-8'))
            if d['source'].startswith('own/'):
                for s in d['steps']:
                    self.assertTrue('ours' in s['from'] or any(x in s['from'] for x in d['sources']), f"{f.name}, {s['id']}")

    def test_first_answer(self):
        for q in ('pizza dough', 'pizzadeeg', 'Napoli pizza dough', 'napolitaans pizzadeeg'):
            self.assertEqual(self.dishes(q)[0], DOUGH, q)
        self.assertNotEqual(self.dishes('pizza dough salami')[:1], [DOUGH])                    # that is a question about a dish
        self.assertNotIn(DOUGH, self.dishes('pizza dough without gluten'))
        self.assertIn('/recipe/' + DOUGH, self.web.get('/recipe/t/tomato-pizza').text)
        self.assertEqual(self.web.get('/recipe/b/basic-pizza-crust').status_code, 200)         # the others stay

    def test_our_own_kind_of_it_does_not_go_first(self):
        """Our chicken stock is one of the stocks: a recipe for stock itself goes before it"""
        class Stocks:
            names = dutch = {'stock': 'stock', 'chicken-stock': 'chicken stock'}
            group = dict.fromkeys(names, 'stock and soup')
            aliases = {('stock', 'en'): 'stock', ('chicken stock', 'en'): 'chicken-stock'}
            family = staticmethod(lambda i: [i, 'stock'] if i == 'chicken-stock' else [i])
            recipe_info = staticmethod(lambda: {r: dict(title=title, language='en', quality='A') for r, title in (('own/chicken-stock', 'Chicken Stock'), ('c/chicken-stock', 'Chicken Stock'), ('s/stock', 'Stock'))})
            recipe_lines = staticmethod(lambda: [])
        ways = lambda i: [w.recipe for w in Homemade(Stocks).ways(i)]
        self.assertEqual(ways('stock'), ['s/stock', 'own/chicken-stock', 'c/chicken-stock'])
        self.assertEqual(ways('chicken-stock'), ['own/chicken-stock', 'c/chicken-stock'])

    def test_never_with_a_gluten_allergy(self):
        self.kitchen.set('allergies', ['gluten'])
        try:
            self.assertNotIn(DOUGH, self.dishes('pizza dough'))
        finally:
            self.kitchen.set('allergies', [])

    def test_the_page(self):
        page = unescape(self.web.get('/recipe/' + DOUGH).text)
        self.assertIn('Our own recipe', page)
        self.assertNotIn('Wikibooks', page)
        self.assertIn('our advice', page)
        self.assertEqual(self.web.get(f'/read/catalogue/{DOUGH}.md').status_code, 200)
        self.assertIn('/exact/neapolitan-pizza-dough', page)
        self.assertEqual(self.web.get('/exact/neapolitan-pizza-dough?ready=19:00').status_code, 200)

    def test_00_flour_is_not_plain_flour(self):
        m = Matcher(self.k.aliases)
        for line in ('500 g 00 flour', '500 g type 00 flour', 'tipo 00 flour'):
            self.assertEqual(m.line(line)[0], ['tipo-00-flour'], line)
        self.assertEqual(self.k.aliases[key('00-bloem'), 'nl'], 'tipo-00-flour')
        for line in ('500 g flour', '1.00 flour', '100 flour'):
            self.assertEqual(m.line(line)[0], ['flour'], line)
        self.assertIn(('gluten', 'contains'), self.k.allergens('tipo-00-flour'))


if __name__ == '__main__':
    unittest.main()
