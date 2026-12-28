"""Nutrition in one serving, the filters on it, the fast counts, and "check the label"."""
import dataclasses
import time
import unittest

from app.logic import goals
from app.logic.filters import Count, Filters, Wish
from app.logic.find import Finder
from app.logic.kitchen import Kitchen
from engine import amounts, portion
from engine.allergens import compared
from engine.answer import NO, UNKNOWN, YES
from engine.knowledge import Knowledge
from engine.portion import Counted, Line

K = Knowledge()
F = Filters(Finder(K))
HOME = {i: None for i in ('onion', 'garlic', 'tomato', 'egg', 'butter', 'flour', 'milk', 'olive-oil', 'rice', 'chicken', 'potato', 'carrot', 'spaghetti', 'cheddar')}
KNOWN = [r for r, c in K.recipe_servings.items() if not c.why]


def lines(*some):
    """[(text, ingredient, grams or None)] -> what weigh gives"""
    return [(Line(text, bool(i), (i,) if i else ()), amounts.Weight(g, '') if g else None) for text, i, g in some]


def hit(recipe):
    return type('Hit', (), {'id': recipe})


class OneServing(unittest.TestCase):
    def test_the_sum(self):
        c = portion.count(K, '4 servings', lines(('800 g potato', 'potato', 800), ('100 g butter', 'butter', 100)))
        want = sum(K.nutrition(i).values['energy-kcal'][1] * g / 100 for i, g in (('potato', 800), ('butter', 100))) / 4
        self.assertAlmostEqual(c.amounts['energy-kcal'][0], want)
        self.assertEqual((c.why, c.servings, c.amounts['energy-kcal'][1]), ('', 4, ()))

    def test_why_not(self):
        whole = lines(('800 g potato', 'potato', 800), ('100 g butter', 'butter', 100))
        for says, some, why in ((None, whole, 'how many people'), ('4', whole + lines(('rice', 'rice', None)), 'how much rice'), ('4', lines(('800 g potato', 'potato', 800), ('onion', 'onion', None), ('leek', 'leek', None)), 'only 1 of its 3'),
                                ('1', lines(('3 kg butter', 'butter', 3000)), 'read something wrongly')):
            c = portion.count(K, says, some)
            self.assertIn(why, c.why)
            self.assertEqual(c.amounts, {})

    def test_what_is_missing_is_named_where_it_matters(self):
        c = portion.count(K, '4', lines(('800 g potato', 'potato', 800), ('oil', 'olive-oil', None), ('pepper', 'black-pepper', None), ('salt', 'salt', None)))
        self.assertEqual(c.why and c.amounts, '' if not c.why else {})
        c = portion.count(K, '4', lines(('800 g potato', 'potato', 800), ('200 g carrot', 'carrot', 200), ('oil', 'olive-oil', None), ('salt', 'salt', None)))
        self.assertEqual([c.amounts[n][1] for n in ('energy-kcal', 'iron', 'salt')], [('olive oil',), (), ('salt',)])

    def test_washed_and_dried_is_fresh(self):
        self.assertEqual([amounts.state_of(x) for x in ('1 cup parsley, washed, dried, and chopped', '1 cup parsley, rinsed and dried', '1 tbsp dried parsley')], [None, None, 'dried'])

    def test_the_page_and_the_filter_agree(self):
        """Counting the lines of a recipe gives the same numbers as the filter. The page itself: tests/test_ux_recipe.py"""
        for r in KNOWN[::25]:
            food, counted, total, heavy = goals.of_recipe(K, F.finder.page(r)['lines'])
            self.assertFalse(heavy or counted * 2 < total and not K.recipe_servings[r].per, r)
            self.assertAlmostEqual(food['protein'][1] / K.recipe_servings[r].servings, K.recipe_servings[r].amounts['protein'][0], msg=r)

    def test_every_recipe_has_numbers_or_a_reason(self):
        self.assertEqual(set(K.recipe_servings), set(F.finder.info))
        self.assertGreater(len(KNOWN), 600)
        for r, c in K.recipe_servings.items():
            self.assertNotEqual(bool(c.why), bool(c.amounts), r)
        s = F.serving(next(r for r, c in K.recipe_servings.items() if c.why))
        self.assertEqual((s.known, s.parts, len(s.because)), (False, {}, 1))

    def test_next_to_a_day(self):
        for r in KNOWN[::40]:
            for n, p in F.serving(r, {'sex': 'women', 'age': 40}).parts.items():
                self.assertEqual(p.complete, p.amount is not None and not p.missing)
                self.assertEqual(p.percent is None, p.goal is None or p.amount is None)
                if n == 'iron' and p.amount is not None:
                    self.assertEqual((p.goal, p.percent), (16, int(100 * p.amount / 16 + .5)))


class ADay(unittest.TestCase):
    def test_the_examples_of_the_sources_chat(self):
        for e in goals.DISH['examples']:
            you = {n: e[n] for n in ('sex', 'age') if e[n]}
            got = goals.of_a_day(you)
            self.assertEqual({n: got[n].amount for n in e['goals']}, e['goals'])
            self.assertEqual({n: goals.percent(x, got[n].amount) for n, x in e['serving'].items()}, e['percent'])

    def test_what_we_do_not_know_gives_the_highest(self):
        highest, women = goals.of_a_day(), goals.of_a_day({'sex': 'women', 'after_menopause': True})
        self.assertEqual((highest['iron'].amount, highest['calcium'].amount, women['iron'].amount), (16, 1000, 11))
        self.assertEqual(goals.of_a_day({'sex': 'men', 'after_menopause': True})['iron'].amount, 11)
        self.assertEqual(list(highest), goals.DISH['nutrients'])
        self.assertEqual([highest[n].name for n in ('iron', 'vitamin-c', 'vitamin-b12')], ['Iron', 'Vitamin C', 'Vitamin B12'])

    def test_more_than_a_day(self):
        say = lambda n, goal, **some: goals.too_much(n, {k.replace('_', '-'): v for k, v in some.items()}, goal)
        over, limit = goals.DISH['over_goal']['say'], goals.DISH['over_limit']
        self.assertEqual(say('zinc', 10, zinc=(10, ())), '')
        self.assertEqual(say('zinc', 10, zinc=(12, ())), over)
        self.assertEqual(say('zinc', 10, zinc=(26, ())), limit['say'])
        self.assertEqual(say('iron', 16, iron=(41, ())), limit['iron'])
        self.assertEqual(say('vitamin-c', 95, vitamin_c=(5000, ())), over)                              # no limit: say nothing about one
        self.assertEqual(say('vitamin-a', 750, vitamin_a=(9000, ()), retinol=(10, ())), over)           # carrots
        self.assertEqual(say('vitamin-a', 750, vitamin_a=(9000, ()), retinol=(8000, ())), limit['say']) # liver
        self.assertIn('do not know', say('vitamin-a', 750, vitamin_a=(9000, ()), retinol=(None, ('liver',))))

    def test_one_amount_a_day_everywhere(self):
        kitchen = Kitchen(':memory:')
        kitchen.cooked('x', 'x', [('carrot', 100), ('salmon', 100)], [], 1, 1)
        dish = next(c for c in K.recipe_servings.values() if c.per == 'serving')
        for about in ({}, {'sex': 'women'}, {'sex': 'men', 'born': kitchen.today().year - 20}, {'sex': 'women', 'after_menopause': True}):
            kitchen.set_about(**{'sex': None, 'born': None, 'after_menopause': False, **about})
            you = kitchen.about()
            day = goals.daily(you)
            seen = [{n: g.amount for n, g in goals.of_a_day(you).items()}, {s.id: s.day for s in goals.shares(dish, K.nutrients, you)}, {n: a[0] for n, a in goals.advice(kitchen).items()},
                    {n: d[0] for n, d in goals.reference(kitchen)['daily'].items()}, {r['id']: r['goal'] for r in goals.week(K, kitchen)['rows']}]
            for some in seen:
                self.assertGreater(len(some), 5)
                self.assertEqual(some, {n: day[n].amount for n in some})

    def test_who_says_the_amount(self):
        day = goals.daily({'sex': 'women', 'age': 40})
        self.assertEqual((day['iron'].amount, day['iron'].who, day['salt'][:2], day['salt'].who, day['salt'].limit), (16, 'EFSA: women, 40 years', (5, 'g'), 'EFSA', True))
        self.assertEqual({n for n, d in day.items() if d.who == goals.LABEL}, {'energy-kcal', 'protein', 'carbohydrate', 'fat', 'fat-saturated', 'sugars', 'vitamin-b1', 'vitamin-b3'})
        self.assertEqual({n for n, d in day.items() if d.limit}, {'fat', 'fat-saturated', 'sugars', 'salt'})
        for n, d in day.items():
            if n in K.nutrients:
                self.assertEqual(d.unit, K.nutrients[n][2], n)
        for at, sex in enumerate(('men', 'women')):                             # the two files of EFSA say the same
            day = goals.daily({'sex': sex, 'age': 40})
            self.assertEqual({n: day[n].amount for n in goals.EFSA['amounts']}, {n: row[at] for n, row in goals.EFSA['amounts'].items()})

    def test_the_old_choice_on_me_is_not_lost(self):
        s = Kitchen(':memory:')
        s.set('reference', 'men')
        self.assertEqual((s.about(), goals.reference(s)['daily']['iron'].amount), ({'sex': 'men'}, 11))
        s.set_about(born=s.today().year - 40)
        self.assertEqual(s.about(), {'sex': 'men', 'age': 40})
        s.set_about(sex='women')
        self.assertEqual(s.about()['sex'], 'women')                             # what you said last
        s.set_about(sex=None)
        self.assertNotIn('sex', s.about())
        s = Kitchen(':memory:')
        s.set('reference', 'label')
        self.assertEqual(s.about(), {})

    def test_vitamin_d_is_never_on_the_low_side(self):
        row = dict(percent=5, limit=False, known=10)
        week = dict(meals=20, lines=10, counted=10, rows=[dict(id='energy-kcal', percent=100, limit=False, known=10), *[dict(row, id=n) for n in ('vitamin-d', 'iodine', 'vitamin-b3', 'iron')]])
        self.assertEqual([r['id'] for r in goals.on_the_low_side(week)], ['iron'])

    def test_about_you(self):
        s = Kitchen(':memory:')
        self.assertEqual(s.about(), {})
        s.set_about(sex='women', born=s.today().year - 40)
        s.set_about(after_menopause=True)
        self.assertEqual(s.about(), {'sex': 'women', 'age': 40, 'after_menopause': True})
        s.set_about(sex=None, born=None, after_menopause=False)
        self.assertEqual(s.about(), {})
        for wrong in (dict(sex='x'), dict(born=s.today().year - 17), dict(born=1700), dict(weight=70)):
            self.assertRaises(ValueError, s.set_about, **wrong)


class NutritionFilters(unittest.TestCase):
    def test_a_missing_food_makes_a_number_a_lower_limit(self):
        c = Counted(4, '', 5, (), {'protein': (20.0, ('egg',)), 'fat': (10.0, ()), 'iron': (4.0, ('rice',)), 'zinc': (None, ('rice',))})
        old, K.recipe_servings['test'] = K.recipe_servings.get('test'), c
        try:
            says = lambda **some: next(iter(F.answers(hit('test'), Wish(**some)).values())).says
            self.assertEqual([says(per_serving={'protein': x}) for x in ((20, None), (21, None), (None, 19), (None, 30))], [YES, UNKNOWN, NO, UNKNOWN])
            self.assertEqual([says(per_serving={'fat': x}) for x in ((10, None), (11, None), (None, 9), (None, 10))], [YES, NO, NO, YES])
            self.assertEqual([says(of_day={'iron': x}) for x in (15, 50, 'over')], [YES, UNKNOWN, UNKNOWN])
            self.assertEqual(says(of_day={'zinc': 15}), UNKNOWN)
            self.assertEqual([says(per_serving={'fat': (11, None), 'protein': x}) for x in ((20, None), (21, None))], [NO, NO])
            self.assertEqual(says(per_serving={'fat': (10, None), 'protein': (21, None)}), UNKNOWN)
        finally:
            del K.recipe_servings['test']

    def test_your_own_goal(self):
        dish = Wish(of_day={'iron': 15})
        men, women = (len(F.find(HOME, dataclasses.replace(dish, you={'sex': x})).hits) for x in ('men', 'women'))
        self.assertGreater(men, women)

    def test_also_show_what_we_do_not_know(self):
        strict, wide = (F.find(HOME, Wish(per_serving={'energy-kcal': (None, 600)}, maybe=m)) for m in ((), ('per_serving',)))
        self.assertEqual((strict.unsure, wide.unsure), (0, strict.hidden['per_serving'].unknown))
        self.assertEqual(len(wide.hits), len(strict.hits) + wide.unsure)
        self.assertEqual((wide.hidden['per_serving'].unknown, wide.unknown), (0, 0))
        unsure = [h for h in wide.hits if F.notes(h, Wish(per_serving={'energy-kcal': (None, 600)}))]
        self.assertEqual(len(unsure), wide.unsure)

    def test_what_does_not_exist(self):
        for wrong in (dict(maybe=('allergies',)), dict(maybe=('moon',)), dict(per_serving={'gold': (1, None)}), dict(per_serving={'fat': (9, 3)}), dict(of_day={'iron': 20}), dict(of_day={'folate': 15}), dict(you={'name': 'x'})):
            self.assertRaises(ValueError, Wish, **wrong)

    def test_it_starts_with_me(self):
        s = Kitchen(':memory:')
        s.set_per_serving({'energy-kcal': (None, 700)})
        s.set_about(sex='men')
        wish = F.standard(s)
        self.assertEqual((wish.per_serving, wish.maybe, wish.you), ({'energy-kcal': (None, 700)}, ('per_serving', 'per_100'), {'sex': 'men'}))

    def test_quick_picks(self):
        s = Kitchen(':memory:')
        s.set_per_serving({'energy-kcal': (None, 700)})
        wish = F.standard(s, of_day={'iron': 15}, per_serving={'protein': (30, None)}, minutes=30, maybe=('minutes', 'per_serving', 'per_100'))
        s.save_pick('Strong', F.choices(wish, s))
        self.assertEqual(F.pick(s.picks()['Strong']['choices'], s).wish, wish)
        strict = F.choices(dataclasses.replace(wish, maybe=()), s)
        self.assertEqual(F.pick(strict, s).wish.maybe, ('per_100',))
        self.assertEqual(F.pick({'minutes': 20}, s).wish.maybe, ('per_serving', 'per_100'))
        self.assertEqual(F.pick(F.choices(F.standard(s, per_serving={}), s), s).wish.per_serving, {})
        got = F.pick({'of_day': {'iron': 15, 'gold': 15}, 'maybe': ['allergies', 'moon']}, s)
        self.assertEqual((got.wish.of_day, got.gone), ({'iron': 15}, ('of_day: gold',)))


class Counting(unittest.TestCase):
    def test_the_same_as_find(self):
        wishes = [Wish(), Wish(minutes=30), Wish(home='few', diet='vegetarian'), Wish(per_serving={'protein': (25, None)}, maybe=('per_serving',)), Wish(allergies=('milk',))]
        for one, wish in zip(F.count(HOME, wishes, meal='dinner'), wishes):
            fresh = Filters(F.finder).find(HOME, wish, meal='dinner')
            self.assertEqual(one, Count(len(fresh.hits), fresh.unsure))

    def test_another_kitchen_is_another_answer(self):
        wish = Wish(home='all')
        before = F.count(HOME, [wish])[0].shown
        self.assertLess(F.count({}, [wish])[0].shown, before)
        self.assertEqual(F.count(HOME, [wish])[0].shown, before)
        for stock in (HOME, {}):
            F.find(stock, Wish(minutes=30), most_missing=3)

    def test_quick_enough_for_a_slider(self):
        wish = Wish(diet='vegetarian', minutes=60, per_serving={'protein': (20, None)})
        F.count(HOME, [wish])
        start = time.perf_counter()
        F.count(HOME, [dataclasses.replace(wish, per_serving={'protein': (n, None)}) for n in range(10)])
        self.assertLess((time.perf_counter() - start) / 10, .1)


class Labels(unittest.TestCase):
    def test_what_the_sources_say(self):
        self.assertEqual([compared(K, i) for i in ('bacon', 'butter', 'onion')], ['label', 'known', 'not on the list'])
        self.assertTrue(any(compared(K, i) is None for i in K.names))

    def test_factory_food_is_shown_with_a_warning(self):
        wish = Wish(allergies=('milk',))
        found = F.find(HOME, wish)
        with_bacon = [h for h in found.hits if 'bacon' in F.finder.all_named(h.id)]
        self.assertTrue(with_bacon)
        for h in with_bacon:
            self.assertIn('bacon', F.notes(h, wish)['allergies'][0])
            self.assertTrue(F.notes(h, wish)['allergies'][0].startswith('check the label: '))
        self.assertEqual(F.notes(with_bacon[0], Wish()), {})

    def test_what_we_know_still_hides(self):
        """Stock may have gluten: a check of the label does not make that a yes"""
        for h in F.find(HOME, Wish(allergies=('gluten',))).hits:
            self.assertFalse({'stock', 'bread', 'pasta', 'flour'} & set(F.finder.all_named(h.id)), h.id)


if __name__ == '__main__':
    unittest.main()
