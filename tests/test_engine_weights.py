"""The unit words of data/fill/weights.csv: "1 cup cooked chicken", "1 top sirloin steak" """
import unittest

from engine import amounts
from engine.knowledge import Knowledge

K = Knowledge()
ONE = {'chicken': {'decilitre cooked': 59.2, 'piece': 1500}, 'bacon': {'slice': 28, 'slice cooked': 8.1}, 'coconut-milk': {'can small': 165}, 'cake-mix': {'package': 524}, 'sugar': {'cube': 2, 'decilitre': 85},
       'beef-steak': {'piece top sirloin': 594, 'piece tenderloin': 177}, 'chicken-breast': {'piece': 272}, 'chicken-thigh': {'piece': 100}, 'lemon': {'piece': 80}, 'pork-chop': {'piece': 185}}


class Known:
    """The knowledge, with these weights and no others"""
    def __getattr__(self, name): return getattr(K, name)
    def portions(self, ingredient): return [(u, g, 'a food', 'usda-sr-legacy') for u, g in ONE[ingredient].items()]


def grams(ingredient, line):
    w = amounts.grams(Known(), ingredient, line)
    return w and round(w.grams)


class Words(unittest.TestCase):
    def test_what_it_reads(self):
        for i, line, g in (('chicken', '1 cup shredded cooked chicken', 140), ('chicken', '1 cup shredded chicken', None), ('bacon', '6 slices bacon', 168), ('bacon', '6 slices bacon, cooked and crumbled', 49),
                           ('bacon', '2 strips cooked bacon', 16), ('coconut-milk', '2 small cans coconut milk', 330), ('coconut-milk', '1 (small) can coconut milk', 165), ('cake-mix', '1 box yellow cake mix', 524),
                           ('sugar', '10 sugar cubes', 20), ('beef-steak', '1 top sirloin steak', 594), ('beef-steak', '4 beef tenderloin steaks', 708), ('beef-steak', '2 steaks', None),
                           ('chicken-breast', '4 boneless chicken breast halves', 544), ('chicken-breast', '2 chicken breasts', 544), ('chicken-thigh', '6 chicken thighs', 600), ('lemon', '½ ea. lemon, zested in strips and juiced', 40)):
            self.assertEqual(grams(i, line), g, line)

    def test_what_stays_unknown(self):
        for i, line in (('chicken-thigh', '2 each chicken thighs, legs, and breasts'), ('pork-chop', '3 bone-in pork chops, ¼ inch thin'), ('beef-steak', '2 cooked beef tenderloin steaks')):
            self.assertIsNone(grams(i, line), line)

    def test_a_weight_in_the_recipe_wins(self):
        self.assertEqual(grams('bacon', '6 slices (100 g) cooked bacon'), 100)


if __name__ == '__main__':
    unittest.main()
