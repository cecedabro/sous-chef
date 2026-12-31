"""The number of dishes behind every choice of the filter on Cook: the same as when you make that choice"""
import dataclasses
import unittest

from app.logic.filters import COUNTED, DIETS, DISHES, HOME, LEVELS, Filters, Wish
from app.logic.find import Finder
from engine import tools
from engine.knowledge import Knowledge

K = Knowledge()
F = Filters(Finder(K))
STOCK = ('salmon', 'lemon', 'butter', 'olive-oil', 'salt')
MINUTES = (15, 30, 60, 120)
MEALS = sorted(set(F.finder.meal.values()))
NO_OVEN = {t: t != 'oven' for t in tools.TOOLS}
CASES = (
    (Wish(), {}),
    (Wish(minutes=60), dict(meal='dinner')),
    (Wish(minutes=30, cuisine=('greek', 'italian'), effort=('easy',)), dict(meal='dinner')),
    (Wish(diet='vegetarian', allergies=('milk',), without=('olive',), maybe=('diet', 'cuisine', 'minutes')), dict(meal='sweet')),
    (Wish(home='few', tools=NO_OVEN, effort=('easy', 'some work'), maybe=('home', 'effort', 'tools')), dict(meal='dinner', most_missing=6)),
    (Wish(per_100={'protein': (8, None), 'iron': (1, None)}, of_day={'iron': 15}, you={'sex': 'men'}, maybe=('per_100', 'home')), dict(text='soup')),
    (Wish(per_serving={'energy-kcal': (None, 700)}, cuisine=('Europe',), home='more'), dict(want=('leek',), minutes=90)))


def one(group, value, wish):
    """The wish that somebody has after this choice"""
    if group == 'tools':
        return dataclasses.replace(wish, tools={**(wish.tools or dict.fromkeys(tools.TOOLS, True)), value: False})
    return dataclasses.replace(wish, **{group: (value,) if group in ('cuisine', 'effort') else value})


class Counts(unittest.TestCase):
    def test_the_same_as_count(self):
        for wish, search in CASES:
            got = F.counts(STOCK, wish, steps=MINUTES, **search)
            self.assertEqual(set(got), set(COUNTED))
            off = {'dish': '', 'cuisine': (), 'effort': (), 'diet': '', 'home': '', 'minutes': 0, 'tools': {}}
            for group, some in got.items():
                for value, n in some.items():
                    if group == 'meal':
                        want = F.count(STOCK, [wish], **{**search, 'meal': value})[0]
                    else:
                        want = F.count(STOCK, [one(group, value, wish) if value else dataclasses.replace(wish, **{group: off[group]})], **search)[0]
                    self.assertEqual(n, want, (wish, search, group, value))

    def test_every_choice_is_there(self):
        got = F.counts(STOCK, Wish(), steps=MINUTES)
        for group, some in dict(dish=DISHES, diet=DIETS, home=HOME, effort=LEVELS, tools=tools.TOOLS, minutes=MINUTES, meal=MEALS).items():
            self.assertEqual(set(got[group]), {'', *some}, group)
        self.assertLessEqual({'greek', 'Europe', 'Southern Europe'}, set(got['cuisine']))
        self.assertGreater(got['cuisine']['Europe'].shown, got['cuisine']['greek'].shown)

    def test_only_what_you_ask(self):
        self.assertEqual(list(F.counts(STOCK, Wish(), only=('diet',))), ['diet'])
        self.assertRaises(ValueError, F.counts, STOCK, Wish(), only=('allergies',))
        self.assertRaises(ValueError, F.counts, STOCK, Wish(cuisine=('atlantis',)))

    def test_another_kitchen(self):
        wish = Wish(home='all')
        for stock in ((), STOCK, tuple(K.names)):
            self.assertEqual(F.counts(stock, wish, only=('diet',), meal='dinner')['diet'][''], F.count(stock, [wish], meal='dinner')[0])


class Vitamins(unittest.TestCase):
    def test_at_least_so_many_mg(self):
        """Iron in 100 g of a dish, as a filter"""
        some = [r for r, c in K.recipe_servings.items() if c.in_100('iron') and c.in_100('iron')[0] and not c.in_100('iron')[1]][:30]
        for r in some:
            x = round(K.recipe_servings[r].in_100('iron')[0], 2)
            hit = type('Hit', (), {'id': r})
            self.assertEqual([F.answers(hit, Wish(per_100={'iron': y}))['per_100'].says for y in ((x, None), (x + .01, None))], ['yes', 'no'], r)
        self.assertRaises(ValueError, Wish, per_100={'gold': (1, None)})


if __name__ == '__main__':
    unittest.main()
