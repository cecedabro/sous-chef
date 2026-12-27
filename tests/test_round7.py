"""Round 7: a week in a Dutch kitchen, and the data next to its sources. What they found, so it stays repaired."""
import re
import unittest

from app.logic import goals
from app.logic.kitchen import Kitchen
from app.web import create
from engine import amounts
from engine.encyclopedia import Encyclopedia
from engine.knowledge import Knowledge
from engine.recipe_text import servings
from engine.scale import scale
from fastapi.testclient import TestClient

K = Knowledge()


def app(*food, **settings):
    kitchen = Kitchen(':memory:')
    for i in food:
        kitchen.put(i)
    for name, value in settings.items():
        kitchen.set(name, value)
    made = create(kitchen)
    return kitchen, made.state.finder, TestClient(made, base_url='http://localhost', headers={'origin': 'http://localhost'})


def recipes_on(page):
    return set(re.findall(r'href="/recipe/([^"?]+)"', page.text))


class Without(unittest.TestCase):
    def left(self, q):
        _, finder, _ = app()
        out = finder.without(q)[1]
        return finder, [r for r in finder.info if finder.meal[r] == 'dinner' and not finder.has_any(r, out)]

    def test_no_pork(self):
        finder, left = self.left('stamppot zonder varkensvlees')
        self.assertFalse([l.text for r in left for l in finder.lines[r] if re.search(r'(?i)\brookworst|\bbacon\b|\blard\b|italian sausage', l.text)])

    def test_no_garlic_powder_either(self):
        finder, left = self.left('zonder knoflook')
        self.assertFalse([r for r in left for l in finder.lines[r] if 'garlic-powder' in l.options])
        self.assertFalse(finder.comes_from('coconut-milk', 'milk'))
        self.assertFalse(finder.comes_from('sweet-potato', 'potato'))

    def test_the_dish_after_it(self):
        _, finder, _ = app()
        text, out, _, unknown = finder.without('zonder kip soep')
        self.assertEqual((text.strip(), out, unknown), ('soep', ['chicken'], []))
        text, _, allergens, _ = finder.without('zonder melk pannenkoeken')
        self.assertEqual((text.strip(), allergens), ('pannenkoeken', ['milk']))


class Numbers(unittest.TestCase):
    def test_a_table_that_stands_alone(self):
        for i, n in (('potato', 'selenium'), ('guacamole', 'vitamin-c'), ('cod', 'selenium'), ('chicken', 'iron')):
            self.assertTrue(n not in K.nutrition(i).values or n in K.nutrition(i).filled, i)               # empty, or from another table that says so
        self.assertIn('vitamin-c', K.nutrition('potato').values)

    def test_meat_without_the_bone(self):
        class Line:
            options, text = ('chicken',), '1.5 kg chicken, jointed'
        self.assertLess(goals.on_the_plate(K, Line, amounts.Weight(1500, '')), 1100)
        Line.text = '1.5 kg boneless chicken'
        self.assertEqual(goals.on_the_plate(K, Line, amounts.Weight(1500, '')), 1500)
        Line.options, Line.text = ('walnut',), '100 g walnuts'
        self.assertEqual(goals.on_the_plate(K, Line, amounts.Weight(100, '')), 100)

    def test_a_breast_is_no_whole_bird(self):
        self.assertIsNone(amounts.grams(K, 'chicken', '2 large chicken or turkey breasts'))

    def test_dutch_cans(self):
        got = amounts.grams(K, 'tomato-paste', '1 blikje tomatenpuree')
        self.assertTrue(got is None or got.grams < 100, got)
        self.assertGreater(amounts.grams(K, 'tomato-paste', '1 can tomato paste').grams, 150)

    def test_reading(self):
        self.assertEqual(servings('Serves 4–6'), 4)
        self.assertEqual(scale('2 grote koppen rijst met 4 grote koppen water', .5), '1 grote koppen rijst met 2 grote koppen water')


class Safe(unittest.TestCase):
    def test_learn_keeps_to_what_you_must_not_have(self):
        _, finder, web = app(allergies=['peanut', 'fish', 'crustacean'])
        for x in ('thai', 'burmese', 'japanese', 'vietnamese'):
            for r in recipes_on(web.get(f'/learn/cuisines/{x}')):
                self.assertFalse(finder.allergens(r, ['peanut', 'fish', 'crustacean']), r)

    def test_a_marinade_is_not_for_a_jar(self):
        web = app()[2]
        self.assertNotIn('small jar', web.get('/learn/mixes/s-sesame-ginger-marinade').text)

    def test_allergens_that_were_missing(self):
        for i, a in (('perry', 'sulphite'), ('sriracha', 'fish'), ('wafer', 'milk'), ('chili-oil', 'sesame'), ('prune', 'sulphite'), ('bread', 'sesame')):
            self.assertIn(a, [x for x, _ in K.allergens(i)], i)


class Learning(unittest.TestCase):
    def test_plurals(self):
        web = app()[2]
        for q, i in (('sperziebonen', 'green-bean'), ('linzen', 'lentil'), ('aardappelen', 'potato'), ('uien', 'onion'), ('mosselen', 'mussel'), ('kikkererwten', 'chickpea')):
            first = re.search(r'/learn/ingredients/([\w-]+)', web.get('/learn', params={'q': q}).text.split('<main')[-1])
            self.assertEqual(first and first[1], i, q)

    def test_forbidden_is_not_known_for(self):
        book = Encyclopedia(K, None, None)
        self.assertNotIn('pork', [i for i, _, _ in book.known_for('saudi-arabian')])
        self.assertIn('/learn/cuisines/georgian', app()[2].get('/learn?q=georgisch').text)


if __name__ == '__main__':
    unittest.main()
