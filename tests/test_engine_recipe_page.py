"""What the recipe page asks: the bars for a day and a week, make it yourself, and the pans that matter."""
import unittest

from app.logic import goals
from app.logic.find import Finder
from engine import tools
from engine.homemade import ANOTHER_THING, MADE, Homemade
from engine.knowledge import Knowledge

K = Knowledge()
F = Finder(K)
H = F.homemade


class Bars(unittest.TestCase):
    def test_a_day_and_a_week(self):
        for r, c in list(K.recipe_servings.items())[::30]:
            bars = goals.shares(c, K.nutrients, {'sex': 'women', 'age': 40})
            self.assertEqual(bool(bars), not c.why, r)
            for b in bars:
                self.assertAlmostEqual(b.percent_day / 7, b.percent_week, delta=.6)
                self.assertEqual(b.complete, not b.missing)
                self.assertTrue(b.because and b.url.startswith('https://'))
            if bars:
                day = {b.id: b.day for b in bars}
                self.assertEqual((day['iron'], day['protein'], day['fibre']), (16, 50, 25))
                self.assertEqual({b.id for b in bars if b.limit}, {'fat', 'fat-saturated', 'salt'} & set(day))
                self.assertTrue(bars[0].first and not {'vitamin-d', 'selenium', 'vitamin-b1'} & set(day))


class MakeItYourself(unittest.TestCase):
    def test_good_ones(self):
        for i, recipe, sure in (('pizza-dough', 'own/neapolitan-pizza-dough', 'nearly'), ('hummus', 'nl/hummus', 'same'), ('ghee', 'g/ghee-iii', 'same'), ('mayonnaise', 'm/mayonnaise-vegan', 'nearly'), ('stock', 'c/chicken-stock', 'a kind')):
            self.assertIn((recipe, sure), [(w.recipe, w.sure) for w in H.ways(i)])
        self.assertEqual(H.ways('mayonnaise')[0].sure, 'same')

    def test_wrong_ones(self):
        """A dish that has the name of what is in it, and a kind that is something else"""
        for i in ('chili-pepper', 'kohlrabi', 'potato', 'quinoa', 'coffee', 'cheese', 'beef-steak', 'raw-meat', 'root-beer', 'masa-harina', 'spaghetti'):
            self.assertEqual(H.ways(i), [], i)

    def test_a_recipe_never_needs_what_it_makes(self):
        for i, some in H.own.items():
            for w in some:
                self.assertFalse(any(i in K.family(o) for o in H.uses[w.recipe]), w)

    def test_no_circles(self):
        """Broth from a cube, and the cube from broth: on the page of one there is no way to the other"""
        class Two:
            names = dutch = {'broth': 'broth', 'cube': 'cube'}
            group = {'broth': 'stock and soup', 'cube': 'stock and soup'}
            aliases = {('broth', 'en'): 'broth', ('cube', 'en'): 'cube'}
            family = staticmethod(lambda i: [i])
            recipe_info = staticmethod(lambda: {r: dict(title=r.capitalize(), language='en', quality='A') for r in ('broth', 'cube', 'soup')})
            recipe_lines = staticmethod(lambda: [('broth', 1, '', True, ('cube',)), ('cube', 1, '', True, ('broth',)), ('soup', 1, '', True, ('broth',))])
        h = Homemade(Two)
        self.assertEqual([len(h.ways(i, on=r)) for i, r in (('cube', 'broth'), ('broth', 'cube'), ('broth', 'soup'))], [0, 0, 1])

    def test_the_lists_by_hand_exist(self):
        self.assertLessEqual({i for i, _ in ANOTHER_THING} | MADE, set(K.names))
        self.assertLessEqual({r for _, r in ANOTHER_THING}, set(F.info))


class Vessels(unittest.TestCase):
    def of(self, *steps, language='en'):
        return {n.tool: n.need for n in tools.vessels_of('# Dish\n\n## Procedure\n\n' + '\n'.join(f'1. {s}' for s in steps), language)}

    def test_only_what_matters(self):
        self.assertEqual(self.of('Fry the onion in a pan.', 'Put it in a pot, then in a bowl.', 'Add the pot roast.'), {})
        self.assertEqual(self.of('Boil the pasta in a large pot.', 'Spread it on a baking sheet lined with baking sheet paper.'), {'large-pot': 'needed', 'baking-tray': 'needed'})
        self.assertEqual(self.of('Verwarm een grote pan met water.', 'Leg ze op een bakplaat.', language='nl'), {'large-pot': 'needed', 'baking-tray': 'needed'})

    def test_or(self):
        self.assertEqual(self.of('Use a baking sheet or a roasting pan.'), {'baking-tray': 'one of', 'roasting-pan': 'one of'})
        self.assertEqual(self.of('Put it in a baking dish or casserole dish.'), {'baking-dish': 'needed'})
        self.assertEqual(self.of('Heat a wok or cast-iron skillet.'), {'cast-iron-pan': 'optional'})

    def test_with_the_sentence(self):
        some = [n for needs in K.recipe_vessels.values() for n in needs]
        self.assertGreater(len(some), 1000)
        self.assertTrue(all(n.sentence and n.tool in tools.VESSELS for n in some))
        self.assertEqual(set(K.recipe_vessels), set(K.recipe_tools))


if __name__ == '__main__':
    unittest.main()
