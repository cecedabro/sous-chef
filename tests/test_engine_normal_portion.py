"""One bowl of the soup, and lines that weigh a lot but that we do not understand"""
import unittest

from app.logic.filters import DENSEST, Filters
from app.logic.find import Finder
from engine.knowledge import Knowledge
from engine.portion import Line, count, dish_weight, plain, weigh

K = Knowledge()
F = Filters(Finder(K))
WHOLE = [r for r, c in K.recipe_servings.items() if c.whole]


def dish(lines, *steps):
    return weigh(K, 'x', [Line(text, i is not None, (i,) if i else ()) for i, text in lines], [('', s) for s in steps])[0]


class Doubtful(unittest.TestCase):
    def test_a_big_part_stops_the_numbers(self):
        c = count(K, '4', weigh(K, 'x', [Line('1 package (17 oz (482 g)) prepared beef tips with gravy', False, ('gravy',)), Line('200 g noodles', True, ('noodle',)), Line('200 g cream', True, ('cream',))], [])[0])
        self.assertEqual(c.why, 'we do not understand this line, and it weighs too much to leave out: "1 package (17 oz (482 g)) prepared beef tips with gravy"')
        self.assertEqual(c.amounts, {})
        self.assertFalse(K.recipe_servings['2/20-minute-beef-stroganoff'].per)

    def test_a_small_part_or_a_vegetable_is_named(self):
        for line in (Line('100 g prepared beef tips with gravy', False, ('gravy',)), Line('600 g special kale leaves', False, ('kale',))):
            c = count(K, '4', weigh(K, 'x', [line, Line('600 g noodles', True, ('noodle',)), Line('400 g cream', True, ('cream',))], [])[0])
            self.assertEqual(c.amounts['protein'][1], (plain(line.text),))

    def test_a_short_name(self):
        self.assertEqual(plain('1 package (17 oz (482 g)) prepared beef tips with gravy'), 'package prepared beef tips with gravy')
        self.assertEqual(plain('500 g special thing'), 'special thing')


class Weight(unittest.TestCase):
    def test_the_water_counts(self):
        carrots = [('carrot', '500 g carrots'), ('water', '1 litre water')]
        self.assertAlmostEqual(dish_weight(K, dish(carrots, 'Simmer the carrots in the water.')).grams, 1500)
        self.assertIsNone(dish_weight(K, dish([carrots[0], ('water', 'water')], 'Simmer the carrots in the water.')).grams)
        self.assertIsNone(dish_weight(K, dish([('potato', '500 g potatoes'), carrots[1]], 'Boil the potatoes in the water. Drain.')).grams)

    def test_pasta_takes_up_water(self):
        self.assertGreater(dish_weight(K, dish([('spaghetti', '500 g spaghetti')], 'Cook the spaghetti.')).grams, 900)
        self.assertIsNone(dish_weight(K, dish([('spaghetti', '500 g spaghetti')])).grams)               # how it is cooked, we do not know
        self.assertEqual(dish_weight(K, dish([('spaghetti', '500 g spaghetti'), ('stock', '2 litres stock')], 'Simmer the spaghetti in the stock.')).grams > 2000, True)
        self.assertIsNone(dish_weight(K, dish([('barley', '500 g barley')], 'Simmer the barley.')).grams)   # no table has it dry and cooked

    def test_meat_gets_lighter_in_the_pan(self):
        self.assertAlmostEqual(dish_weight(K, dish([('beef', '500 g boneless beef')], 'Fry the beef.')).grams, 500 * K.cooking_weight['beef', 'fry'])

    def test_a_food_without_a_weight(self):
        self.assertIsNone(dish_weight(K, dish([('carrot', '500 g carrots'), ('beef', 'some beef')])).grams)
        self.assertEqual(dish_weight(K, dish([('carrot', '500 g carrots'), ('salt', 'salt')])).grams, 500)


class Portion(unittest.TestCase):
    def test_all_of_them(self):
        some = {r: p for r in WHOLE if (p := F.normal_portion(r))}
        self.assertGreater(len(some), 150)
        for r, p in some.items():
            kind = F.portion_of[F.finder.info[r]['category']][0]
            self.assertTrue(p.words and p.says and p.grams <= p.dish, r)
            self.assertLessEqual(p.parts['energy-kcal'].amount / p.grams * 100, DENSEST.get(kind, 900) + .01, r)
            whole, one = K.recipe_servings[r].whole['protein'], p.parts['protein']
            self.assertAlmostEqual(one.amount, whole[0] * p.grams / p.dish, delta=.01 * one.amount + .01, msg=r)
            self.assertEqual((one.missing, one.goal, one.percent), (whole[1], None, None))

    def test_never_when_the_recipe_says_it(self):
        for r in [r for r, c in K.recipe_servings.items() if c.amounts][:40]:
            self.assertIsNone(F.normal_portion(r))


if __name__ == '__main__':
    unittest.main()
