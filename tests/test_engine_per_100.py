"""Numbers for 100 g of a dish, and a portion that cannot be a normal plate"""
import unittest

from app.logic.filters import Filters, Wish
from app.logic.find import Finder
from app.logic.kitchen import Kitchen
from engine.answer import NO, UNKNOWN, YES
from engine.knowledge import Knowledge
from engine.portion import MAY_MISS, Counted, Line, Weighed, count, dish_weight, weigh

K = Knowledge()
F = Filters(Finder(K))
S = K.recipe_servings
PICKERT = 'p/pickert-german-potato-dumpling'
KNOWN = [r for r, c in S.items() if c.per and c.weighed.grams]


def weighed(lines, *steps):
    steps = [('', s) for s in steps]
    some, frying = weigh(K, 'x', [Line(text, i is not None, (i,) if i else ()) for i, text in lines], steps)
    return dish_weight(K, some, frying, steps)


def hit(r):
    return type('Hit', (), {'id': r})


class Per100(unittest.TestCase):
    def test_the_dish_that_started_it(self):
        p, s = F.per_100(PICKERT), F.serving(PICKERT)
        self.assertTrue(150 < p.parts['energy-kcal'].amount < 200 and p.known)
        self.assertIn('more than half of what an adult needs in a day', s.doubt)
        self.assertAlmostEqual(p.parts['energy-kcal'].amount * p.grams / 100, s.parts['energy-kcal'].amount * s.servings, delta=5)

    def test_all_of_them(self):
        self.assertGreater(len(KNOWN), 1200)
        self.assertGreater(sum(bool(S[r].whole) for r in KNOWN), 600)              # also when the recipe names no servings
        for r in KNOWN:
            c = S[r]
            kcal, _, least = c.in_100('energy-kcal')
            self.assertTrue(0 <= least <= kcal <= 900, r)
            self.assertLessEqual(c.weighed.unweighed, MAY_MISS * c.weighed.grams, r)
            for n in ('protein', 'fat', 'carbohydrate'):
                self.assertLessEqual(c.in_100(n)[0] or 0, 100, (r, n))

    def test_the_share_belongs_to_the_100_g(self):
        for r in KNOWN[::40]:
            p = F.per_100(r, {'sex': 'women'})
            self.assertEqual(p.may_miss, round(S[r].weighed.unweighed))
            for n, x in p.parts.items():
                if x.percent is None:
                    self.assertTrue(x.goal is None or x.amount is None, (r, n))
                else:
                    self.assertAlmostEqual(x.percent, 100 * x.amount / x.goal, delta=.51, msg=(r, n))
        p = F.per_100(PICKERT)
        self.assertEqual(p.parts['energy-kcal'].percent, round(p.parts['energy-kcal'].amount / 20))      # of 2,000 kcal
        self.assertTrue(p.parts['protein'].percent and p.parts['iron'].percent)
        self.assertNotEqual(F.per_100(PICKERT, {'sex': 'women', 'age': 30}).parts['iron'].goal, F.per_100(PICKERT, {'sex': 'men', 'age': 30}).parts['iron'].goal)

    def test_why_not(self):
        for r, c in S.items():
            p = F.per_100(r)
            self.assertEqual(p.known, bool(c.per and c.weighed.grams), r)
            if not p.known:
                self.assertTrue(p.because[0] and not p.parts, r)

    def test_who_gives_how_much(self):
        for r in KNOWN[::60]:
            b, one = F.breakdown(r, 'protein', '100 g'), F.breakdown(r, 'protein')
            self.assertEqual(b.per, '100 g')
            self.assertAlmostEqual(sum(g.amount for g in b.gives), b.total or 0, places=6, msg=r)
            self.assertEqual([g.share for g in b.gives], [g.share for g in one.gives])


class Weight(unittest.TestCase):
    CARROTS = ('carrot', '500 g carrots')

    def test_oil_to_fry_in_is_not_in_it(self):
        alone, fry = weighed([self.CARROTS], 'Heat the oil. Fry the carrots.').grams, 'Heat the oil. Fry the carrots.'
        self.assertEqual(weighed([self.CARROTS, ('vegetable-oil', 'Oil for frying')], fry).grams, alone)
        self.assertEqual(weighed([self.CARROTS, ('vegetable-oil', '2 cups oil for frying')]).grams, 500)

    def test_a_little_oil_can_be_missing(self):
        w = weighed([self.CARROTS, ('olive-oil', 'Olive oil')])
        self.assertEqual((w.grams, w.unweighed), (500, 25))

    def test_too_much_is_missing(self):
        for i, text in (('beef', 'some beef'), (None, '3 shrubnuts'), (None, '1 can shrubnuts'), (None, '2 cups shrub sauce'), ('stock', 'Stock'), ('water', 'Water as needed'), (None, 'shrubnuts')):
            w = weighed([self.CARROTS, (i, text)])
            self.assertTrue(w.grams is None and w.why, text)
        self.assertEqual(weighed([self.CARROTS, (None, '2 tbsp shrub sauce')]).grams, 500)
        self.assertEqual(weighed([self.CARROTS, (None, '80 g shrub sauce')]).unweighed, 80)

    def test_what_is_not_eaten(self):
        beef = [('beef', '500 g boneless beef'), ('vinegar', '100 ml vinegar')]
        for step in ('Discard the marinade.', 'Remove the beef from the marinade and pat dry.', 'Put the beef in the brine.', 'Haal het vlees uit de marinade.', 'Strain and discard the solids.'):
            self.assertIn('not eaten', weighed(beef, step).why, step)
        for step in ('Remove the beef from the marinade, and reserve the marinade for the sauce.', 'Add the marinade and simmer.'):
            self.assertTrue(weighed(beef, step).grams, step)


class Doubt(unittest.TestCase):
    def one(self, kcal, grams, people=4):
        return Counted(people, '', 3, (), {'energy-kcal': (kcal, ())}, weighed=Weighed(grams * people if grams else None))

    def test_the_limits(self):
        self.assertEqual([bool(self.one(*x).doubt) for x in ((1000, 500), (1001, 500), (1001, None), (400, 1000), (400, 1001), (None, None))], [False, True, True, False, True, False])
        self.assertEqual(Counted(None, 'x', 3, (), {}, {'energy-kcal': (5000, ())}, weighed=Weighed(3000)).doubt, '')

    def test_how_many(self):
        some = [r for r, c in S.items() if c.doubt]
        self.assertTrue(20 < len(some) < 80, len(some))

    def test_a_crowd_keeps_its_numbers(self):
        c = count(K, '2', weigh(K, 'x', [Line('2 kg flour', True, ('flour',)), Line('500 g butter', True, ('butter',))], [])[0])
        self.assertTrue(c.amounts and c.doubt and not c.why)


class Filter(unittest.TestCase):
    def says(self, c, **wish):
        S['test'] = c
        try:
            return F.answers(hit('test'), Wish(**wish))
        finally:
            del S['test']

    def test_a_missing_food(self):
        """10 g in 1 kg, and up to 200 g more that we did not weigh: 1 g in 100 g, at the least 0.8"""
        c = Counted(None, 'x', 3, (), {}, {'protein': (10, ('egg',)), 'fat': (10, ())}, weighed=Weighed(1000, 200))
        says = lambda **x: self.says(c, per_100=x)['per_100'].says
        self.assertEqual([says(protein=x) for x in ((.8, None), (.9, None), (None, .7), (None, 5))], [YES, UNKNOWN, NO, UNKNOWN])
        self.assertEqual([says(fat=x) for x in ((1, None), (1.1, None), (None, 1), (None, .9))], [YES, NO, YES, NO])

    def test_not_weighed(self):
        a = self.says(Counted(None, 'x', 3, (), {}, {'protein': (10, ())}, weighed=Weighed(None, 0, 'too much')), per_100={'protein': (1, None)})['per_100']
        self.assertEqual((a.says, a.because), (UNKNOWN, ('too much',)))

    def test_a_wrong_portion_is_no_yes_and_no_no(self):
        for wish in (dict(per_serving={'protein': (20, None)}), dict(per_serving={'energy-kcal': (None, 700)}), dict(of_day={'iron': 15})):
            self.assertEqual([a.says for a in F.answers(hit(PICKERT), Wish(**wish)).values()], [UNKNOWN])
        self.assertEqual(F.answers(hit(PICKERT), Wish(per_100={'energy-kcal': (None, 200)}))['per_100'].says, UNKNOWN)      # the oil of the pan is missing
        self.assertEqual(F.answers(hit(PICKERT), Wish(per_100={'protein': (5, None)}))['per_100'].says, YES)

    def test_your_own_standard(self):
        s = Kitchen(':memory:')
        s.set_per_100({'protein': (8, None)})
        self.assertEqual((s.per_100(), s.per_serving(), F.standard(s).per_100), ({'protein': (8, None)}, {}, {'protein': (8, None)}))
        self.assertIn('per_100', F.standard(s).maybe)
        for wrong in ({'fat': (101, None)}, {'iron': (1, None)}, {'fat': (5, 3)}):
            self.assertRaises(ValueError, s.set_per_100, wrong)


if __name__ == '__main__':
    unittest.main()
