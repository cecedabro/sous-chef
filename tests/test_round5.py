"""Round 5: learning, at the stove, and numbers that cannot be right. What the reviewers found, so it stays repaired."""
import re
import unittest

from engine.recipe_text import times
from app.logic.kitchen import Kitchen
from app.web import create
from engine import amounts, questions
from engine.knowledge import Knowledge
from engine.scale import scale, scale_step
from engine.words import pieces
from fastapi.testclient import TestClient
from pipeline import tables

K = Knowledge()


def app():
    kitchen = Kitchen(':memory:')
    made = create(kitchen)
    return kitchen, made.state.finder, TestClient(made, base_url='http://localhost', headers={'origin': 'http://localhost'})


class Learning(unittest.TestCase):
    def test_pairs_a_cook_knows(self):
        for a, b in (('cinnamon', 'cloves'), ('cinnamon', 'apple'), ('basil', 'mozzarella'), ('basil', 'olive oil'), ('leek', 'potato'), ('salmon', 'dill'), ('apple', 'raisin'), ('cumin', 'coriander seed'), ('lamb', 'cumin')):
            self.assertIn(b, [f.text for f in questions.goes_with(K, a, 25)], a)

    def test_more_proof_is_more_sure(self):
        few, many = [questions.evidence(type('P', (), dict(recipes=n))(), uses, uses, 4000) for n, uses in ((3, 50), (60, 200))]
        self.assertGreater(many, few)

    def test_mixes(self):
        garam = next(m for m in K.mixes.values() if m.title == 'Homemade Garam Masala')
        self.assertTrue({'cardamom', 'black-cardamom', 'rose-petal'} <= set(garam.items))
        self.assertNotIn('rose-wine', garam.items)
        self.assertIn('bonito-flakes', next(m for m in K.mixes.values() if m.title == 'Dashi').items)

    def test_pages(self):
        _, _, web = app()
        self.assertIn('places emphasis on', web.get('/learn/cuisines/thai').text)                       # the introduction, not only the source
        self.assertIn('cinnamon', web.get('/learn?q=cinamon').text)
        self.assertIn('/learn/methods/simmer', web.get('/learn?q=stoven').text)
        for page in ('/learn/taste', '/learn?kind=lessons', '/learn?kind=mixes', '/learn/mixes/w-dashi', '/learn/ingredients/garam-masala'):
            self.assertEqual(web.get(page).status_code, 200, page)


class Stove(unittest.TestCase):
    def test_without_is_not_with(self):
        _, finder, web = app()
        for q in ('kip zonder ui', 'chicken without onion'):
            text, out, _, _ = finder.without(q)
            self.assertEqual(out, ['onion'], q)
            self.assertNotIn('onion', finder.read(text)[0])
        self.assertEqual(finder.without('taart zonder ei')[2], ['egg'])
        self.assertEqual(finder.without('no bake cheesecake')[0], 'no bake cheesecake')
        self.assertEqual(finder.without('kip zonder glorp')[3], ['glorp'])
        self.assertIn('could NOT leave that out', web.get('/cook', params={'q': 'kip zonder glorp'}).text)
        shown = re.findall(r'href="/recipe/([^"?]+)', web.get('/cook', params={'q': 'kip zonder ui'}).text)
        self.assertTrue(shown)
        for r in shown:
            self.assertFalse(finder.has_any(r, ['onion']), r)

    def test_dutch_words_in_the_title(self):
        _, _, web = app()
        self.assertIn('Tomatensoep', web.get('/cook', params={'q': 'soep'}).text)

    def test_times(self):
        for text, want in {'Bake for 1 hour and 15 minutes': [75], '1 ½ hours': [90], '1 1/2 uur': [90], 'twintig minuten bakken': [20], 'een uurtje': [60], 'rest 15 minutes before serving': [15],
                           'fry 5 minutes, simmer for 1 hour': [5, 60], 'stir every 5 minutes for 30 minutes': [30], 'add it 5 minutes before the end': [], '20 minutes per 450 g': []}.items():
            self.assertEqual(times(text), want, text)

    def test_scale(self):
        for text, want in {'2–3 cups (250–375 g) flour': '4–6 cups (500–750 g) flour', '4 cups (1 litre) water': '8 cups (2 litre) water', 'Juice of 2 limes': 'Juice of 4 limes', '~3 cups milk': '~6 cups milk',
                           '2 (400 g) cans tomato': '4 (400 g) cans tomato', '1-inch piece ginger': '1-inch piece ginger'}.items():
            self.assertEqual(scale(text, 2), want)
        self.assertEqual(scale_step('Put 1 tsp filling on each wedge, add 2 cups flour.', 2), 'Put 1 tsp filling on each wedge, add 2 cups [4 cups] flour.')

    def test_the_list_keeps_both_sugars_and_follows_the_number(self):
        kitchen, _, web = app()
        sugar = lambda: [x['amount'] for x in kitchen.shopping() if x['ingredient'] == 'sugar']
        web.post('/shopping/recipe', data={'recipe': '2/20-ingredient-brownies', 'factor': 1})
        once = sugar()
        self.assertEqual(len(once), 2)
        web.post('/shopping/recipe', data={'recipe': '2/20-ingredient-brownies', 'factor': 3})
        self.assertEqual(len(sugar()), 2)
        self.assertNotEqual(sugar(), once)

    def test_a_guess_does_not_change_the_recipe(self):
        kitchen, _, web = app()
        kitchen.set('people', 2)
        self.assertIn('2 kg mosselen', web.get('/recipe/nl/zeeuwse-mosselen').text)

    def test_the_old_date_stays(self):
        kitchen, _, web = app()
        web.post('/stock', data={'name': 'kipfilet tot 31-12'})
        date = kitchen.stock()['chicken-breast'].date
        web.post('/stock', data={'name': 'kipfilet'})
        self.assertEqual(kitchen.stock()['chicken-breast'].date, date)

    def test_frozen(self):
        kitchen, _, web = app()
        web.post('/stock', data={'name': 'diepvries spinazie\nbevroren garnalen'})
        self.assertEqual({x.place for x in kitchen.stock().values()}, {'freezer'})

    def test_undo_of_a_leftover(self):
        kitchen, _, web = app()
        web.post('/cooked', data={'recipe': 'nl/zeeuwse-mosselen', 'servings': '4', 'eaten': '1', 'left': '3'})
        meal = kitchen.get('leftovers')[0]['meal']
        web.post('/leftover', data={'meal': meal, 'eaten': '1'})
        web.post('/undo', data={'batch': kitchen.meals()[0]['batch']})
        self.assertEqual(kitchen.get('leftovers')[0]['portions'], 3)
        self.assertEqual(web.post('/cooked', data={'recipe': 'nl/zeeuwse-mosselen', 'servings': '4', 'eaten': '1', 'left': '9'}).status_code, 400)

    def test_typing(self):
        self.assertEqual(pieces('1,5 liter melk, ui\nprei'), ['1,5 liter melk', 'ui', 'prei'])
        _, finder, _ = app()
        for said, want in {'kipfilet 400g': 'chicken-breast', 'melk 1L': 'milk', 'AH biologische kipfilet 400g': 'chicken-breast', 'jong belegen kaas': 'cheese', '1,5 liter melk': 'milk'}.items():
            self.assertEqual(finder.words.find(said), want, said)


class Numbers(unittest.TestCase):
    def test_norway_did_not_measure_water(self):
        self.assertFalse(any('water' in f.values for f in tables.READERS['norwegian-food-table']()))

    def test_lentils_drink(self):
        for i in ('red-lentil', 'bulgur'):
            self.assertTrue(2.5 < amounts.when_cooked(K, i) < 3, i)

    def test_no_salted_nuts_as_nuts(self):
        for i in ('peanut', 'cashew', 'pistachio', 'macadamia', 'sunflower-seed'):
            for name, in K.db.execute('SELECT name_en FROM nutrition_link JOIN nutrition_food USING (code) WHERE ingredient_id = ?', (i,)):
                self.assertNotRegex(name.lower(), r'\bsalted|with salt')


if __name__ == '__main__':
    unittest.main()
