"""Round 6: a newcomer with a phone, and somebody who read the code. What they found, so it stays repaired."""
import json
import re
import unittest

from app.logic import goals
from engine.recipe_text import times
from app.logic.kitchen import Kitchen
from app.web import create
from engine import amounts
from engine.knowledge import Knowledge
from engine.scale import scale
from engine.words import Words
from fastapi.testclient import TestClient
from pipeline.cards import ROOT

K = Knowledge()


def app(*food):
    kitchen = Kitchen(':memory:')
    for i in food:
        kitchen.put(i)
    made = create(kitchen)
    return kitchen, made.state.finder, TestClient(made, base_url='http://localhost', headers={'origin': 'http://localhost'})


def text(page):
    return re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', page.text.split('<main')[-1]))


class Search(unittest.TestCase):
    def test_without_meat_is_without_meat(self):
        _, finder, _ = app()
        for q in ('pasta zonder vlees', 'geen vlees', 'pasta without meat'):
            _, out, _, _ = finder.without(q)
            left = [r for r in finder.info if finder.meal[r] == 'dinner' and not finder.has_any(r, out)]
            self.assertTrue(left)
            self.assertFalse([r for r in left for l in finder.lines[r] for o in l.options if K.group[o] == 'meat'], q)

    def test_without_onion_with_chicken(self):
        _, finder, _ = app()
        self.assertEqual(finder.without('zonder ui kip')[1], ['onion'])
        self.assertEqual(finder.read(finder.without('zonder ui kip')[0])[0], ['chicken'])
        self.assertEqual(finder.without('zonder ui en knoflook')[1], ['onion', 'garlic'])
        self.assertEqual(finder.without('soep zonder cherrytomaatjes')[1], ['cherry-tomato'])

    def test_a_cuisine_is_a_word_too(self):
        web = app()[2]
        self.assertIn('data-here="/cook?cuisine=indian"', web.get('/cook?q=indiaas').text)
        self.assertIn('Showing &#34;broccoli&#34; for &#34;brocoli&#34;', web.get('/cook?q=brocoli').text)

    def test_words(self):
        find = Words(K).find
        self.assertNotEqual(find('restjes'), 'roe-deer')
        for said, meant in (('worstjes', 'sausage'), ('blik tomaten', 'canned-tomato'), ('kipdij', 'chicken-thigh'), ('trostomaten', 'tomato')):
            self.assertEqual(find(said), meant)

    def test_sweet_is_not_dinner(self):
        _, finder, _ = app()
        meal = {finder.info[r]['title']: m for r, m in finder.meal.items()}
        self.assertEqual({m for t, m in meal.items() if 'Candied Egg Yolk' in t}, {'sweet'})
        self.assertFalse([t for t, m in meal.items() if m == 'dinner' and re.search(r'\b(Fudge|Kulfi|Jalebi|Custard)\b', t)])


class Stove(unittest.TestCase):
    def test_a_tin_keeps_its_size(self):
        self.assertEqual(scale('1 can (6 oz / 150 g) tomato paste', 2), '2 can (6 oz / 150 g each) tomato paste')
        self.assertEqual(scale('1 cup (240 g) butter', 2), '2 cup (480 g) butter')
        self.assertEqual(scale('30 gram oude kaas en 30 gram Parmezaanse kaas', 2), '60 gram oude kaas en 60 gram Parmezaanse kaas')

    def test_timers(self):
        self.assertEqual(times('fry for two to three minutes'), [2])
        self.assertEqual(times('Grill 4 minutes per side, then rest for 7 minutes'), [7])
        self.assertEqual(times('roast 1 hour 20 minutes per kilo'), [])
        self.assertEqual(times('wait a quarter of an hour'), [15])

    def test_undo_puts_everything_back(self):
        kitchen, finder, web = app('chicken')
        r = 'p/potato-chickpea-curry'
        web.post('/plan', data={'recipe': r, 'factor': 2})
        self.assertEqual(len(kitchen.plan()), 1)
        web.post('/cooked', data={'recipe': r, 'eaten': 1, 'servings': 4})
        self.assertEqual(len(kitchen.plan()), 0)
        kitchen.undo(kitchen.meals()[0]['batch'])
        self.assertEqual((len(kitchen.meals()), len(kitchen.plan())), (0, 1))

    def test_a_can_weighs_what_our_recipes_say(self):
        self.assertAlmostEqual(amounts.grams(K, 'canned-tomato', '2 cans of tomatoes').grams, 800, delta=40)
        self.assertIsNone(amounts.grams(K, 'beer', '1 can of beer'))       # two recipes that do not agree


class Honest(unittest.TestCase):
    def test_nutrient_pages(self):
        web = app('spinach', 'lentil')[2]
        for n in goals.advice(Kitchen(':memory:')):
            self.assertEqual(web.get(f'/learn/nutrients/{n}').status_code, 200, n)
        self.assertEqual(web.get('/learn/nutrients/energy-kcal').status_code, 404)
        for q in ('ijzer', 'omega 3', 'vezels', 'calcium'):
            self.assertIn('/learn/nutrients/', web.get('/learn', params={'q': q}).text, q)
        self.assertNotIn('lemongrass', goals.rich_in(K, 'iron', 20))

    def test_every_cuisine_has_a_page(self):
        web = app()[2]
        for x in {*K.world, *K.cuisines}:
            self.assertEqual(web.get(f'/learn/cuisines/{x}').status_code, 200, x)

    def test_georgia_is_known_for_walnuts(self):
        self.assertIn('walnut', text(app()[2].get('/learn/cuisines/georgian')))

    def test_a_choice_is_not_a_pair(self):
        self.assertLess(K.pair('butter', 'margarine').recipes, 20)

    def test_the_label_says_who_chose_it(self):
        how = {x['how'] for x in K.rows("SELECT how FROM claim WHERE what LIKE 'nutrition,%'")}
        self.assertFalse([x for x in how if 'hand' in x], how)
        self.assertTrue(any('not checked by a person' in x for x in how))

    def test_flavorgraph_names_its_own_row(self):
        self.assertFalse(K.rows("SELECT * FROM pairing WHERE source_id = 'flavorgraph' AND record IS NULL"))

    def test_edible_share(self):
        away, share, *_ = K.edible('banana')
        self.assertTrue(.55 < share < .7, share)

    def test_the_index_and_the_texts_say_the_same(self):
        """Ingredient lines come from index.jsonl and steps from the text, so they may not differ"""
        flat = lambda t: re.sub(r'[^a-z0-9]+', '', re.sub(r'\]\([^)]*\)', '', t.lower()))
        for line in (ROOT/'catalogue/recipes/index.jsonl').read_text(encoding='utf-8').splitlines():
            r = json.loads(line)
            body = flat((ROOT/'catalogue'/r['file']).read_text(encoding='utf-8'))
            for x in r.get('ingredients', []):
                self.assertIn(flat(x), body, r['file'])


class Freezer(unittest.TestCase):
    def test_what_is_in_there_for_months(self):
        import datetime as dt
        kitchen, _, web = app()
        kitchen.put('salmon', place='freezer')
        kitchen.put('pea', place='freezer')
        self.assertNotIn('3 months', web.get('/').text)
        kitchen.db.execute("UPDATE event SET at = '2020-01-01T10:00:00' WHERE ingredient = 'salmon'")
        kitchen.put('salmon', 'low', 'freezer')                             # a part of it used: still the old one
        self.assertEqual(kitchen.frozen_since()['salmon'], dt.date(2020, 1, 1))
        self.assertIn('More than 3 months in the freezer', web.get('/').text)
        kitchen.put('salmon', 'gone', 'freezer')
        self.assertNotIn('salmon', kitchen.frozen_since())


if __name__ == '__main__':
    unittest.main()
