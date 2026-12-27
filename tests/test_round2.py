"""What the second round of readers found (docs/reviews/2026-12-27-round-2.md). One test for every bug, so it cannot come back."""
import unittest

from app.logic import goals
from app.logic.find import Finder
from app.logic.kitchen import Kitchen
from engine.portion import stays_in_the_pan
from engine import amounts
from engine.knowledge import Knowledge
from engine.safety import Safety

K = Knowledge()
S = Safety(K)
F = Finder(K, S)


def advice(i, line='', weak=False):
    return ' | '.join(text for text, _ in S.advice(i, weak, line))


class Safe(unittest.TestCase):
    def test_no_rule_is_said(self): self.assertIn('no official rule', advice('raw-milk'))
    def test_wild_garlic_look_alike(self): self.assertIn('lily of the valley', advice('wild-garlic'))
    def test_mussels(self): self.assertIn('shell opens', advice('mussel'))
    def test_dried_beans(self): self.assertIn('boil 30 minutes', advice('kidney-bean', '200 g dried kidney beans'))
    def test_beans_from_a_tin_are_ready(self): self.assertNotIn('boil', advice('kidney-bean', '2 cans of kidney beans'))
    def test_tinned_tuna_is_not_raw(self): self.assertNotIn('freeze', advice('canned-tuna', '1 can tuna'))
    def test_honey_and_babies(self): self.assertIn('under 1 year', advice('honey'))
    def test_every_advice_has_a_source(self):
        for i in K.names:
            for text, cited in S.advice(i, True):
                self.assertTrue(cited or 'no official rule' in text, text)

    def test_liver_is_not_proposed_when_pregnant(self):
        self.assertTrue(S.leave_out('chicken-liver') and S.leave_out('beef-liver') and S.leave_out('red-wine'))
        self.assertFalse(S.leave_out('salmon'))
        kitchen = Kitchen(':memory:')
        kitchen.set('vulnerable', True)
        rich = goals.rich_in(K, 'vitamin-a', avoid=F.avoid(kitchen))
        self.assertTrue(rich)
        self.assertFalse([i for i in rich if 'liver' in i])


class Diet(unittest.TestCase):
    def test_strictest_wins(self):
        for i in ('worcestershire-sauce', 'oyster-sauce', 'parmesan'):
            self.assertEqual(K.diet(i)['vegetarian'], 'no', i)

    def test_never_vegan_with_an_animal_allergen(self):
        for i in K.names:
            if {a for a, how in K.allergens(i) if how == 'contains'} & {'milk', 'egg', 'fish', 'crustacean', 'mollusc'}:
                self.assertEqual(K.diet(i).get('vegan'), 'no', i)

    def test_allergens_that_were_missing(self):
        has = lambda i: {a for a, _ in K.allergens(i)}
        for i, a in (('stock', 'celery'), ('sambal', 'crustacean'), ('chinese-sausage', 'soy'), ('relish', 'mustard'), ('chocolate', 'milk'), ('dried-mango', 'sulphite')):
            self.assertIn(a, has(i))


class Numbers(unittest.TestCase):
    def test_below_is_not_an_amount(self):
        self.assertFalse(goals.amount_of(K.nutrition('carrot'), 'epa-and-dha'))

    def test_a_tin_of_chickpeas_is_not_dry(self):
        tin = amounts.nutrition(K, [('chickpea', 100, amounts.state_of('1 can (400 g) chickpeas, drained'))])['protein'][1]
        dry = amounts.nutrition(K, [('chickpea', 100, amounts.state_of('100 g dried chickpeas'))])['protein'][1]
        self.assertGreater(dry, 2 * tin)

    def test_dry_beans_drink_water(self):
        self.assertTrue(1.8 < amounts.when_cooked(K, 'chickpea', 'dried') < 3.5)
        self.assertEqual(amounts.when_cooked(K, 'chickpea', 'tinned'), 1)

    def test_two_days_are_compared_with_two_days(self):
        kitchen = Kitchen(':memory:')
        kitchen.cooked('x', 'x', [('carrot', 100)], [], 1, 1)
        row = next(r for r in goals.week(K, kitchen)['rows'] if r['id'] == 'protein')
        self.assertAlmostEqual(row['goal'], goals.reference(kitchen)['daily']['protein'][0])

    def test_no_opinion_with_few_meals(self):
        kitchen = Kitchen(':memory:')
        kitchen.cooked('x', 'x', [('carrot', 100)], [], 1, 1)
        self.assertEqual(goals.on_the_low_side(goals.week(K, kitchen)), [])


class Search(unittest.TestCase):
    def test_dutch_plurals(self):
        for said, i in (('uien', 'onion'), ('tomaten', 'tomato'), ('kikkererwten', 'chickpea'), ('wortels', 'carrot')):
            self.assertEqual(F.read(said)[0], [i], said)


class Tonight(unittest.TestCase):
    def setUp(self):
        import collections
        from app.logic.tonight import Tonight as T
        self.cuisines = collections.defaultdict(list)
        for c, found in K.cuisines.items():
            for r in found:
                self.cuisines[r].append(c)
        self.make = T(K, F, self.cuisines)
        self.kitchen = Kitchen(':memory:')
        for i in ('salt', 'olive-oil', 'butter', 'egg', 'milk', 'onion', 'garlic', 'potato', 'rice', 'pasta', 'flour', 'cheese', 'canned-tomato', 'leek', 'salmon'):
            self.kitchen.put(i)

    def test_three_real_dinners_with_a_reason(self):
        picks = self.make.picks(self.kitchen, [], {'leek'})
        self.assertEqual(len({p['id'] for p in picks}), 3)
        for p in picks:
            self.assertEqual(F.meal[p['id']], 'dinner')
            self.assertTrue(p['because'])

    def test_allergy_wins(self):
        for p in self.make.picks(self.kitchen, ['fish', 'milk'], {'leek'}):
            self.assertFalse(F.allergens(p['id'], ['fish', 'milk']))

    def test_a_sauce_is_no_dinner(self):
        from engine.recipe_text import meal_of
        self.assertEqual(meal_of('Egg recipes', 'Egg Butter'), 'extra')
        self.assertEqual(meal_of('Pasta recipes', 'Spaghetti with Butter and Cheese Sauce'), 'dinner')

    def test_every_lesson_has_a_source_we_have(self):
        import re
        from app.logic.tonight import LESSONS, ROOT
        for name, x in LESSONS.items():
            self.assertTrue((ROOT/x['source']).is_file(), name)
            re.compile(x['step'])
            for need in x['needs']:
                self.assertTrue(need in K.names or need.removeprefix('group:') in K.group.values(), need)

    def test_a_lesson_comes_once(self):
        from app.logic.tonight import lesson_for
        steps, food = [('', 'Boil the pasta.')], ['pasta']
        self.assertEqual(lesson_for(K, steps, food)[1], 'pasta-water')
        self.assertNotEqual((lesson_for(K, steps, food, {'pasta-water'}) or (0, 0))[1], 'pasta-water')

    def test_learned_is_kept(self):
        self.kitchen.learn('flat', 'r', 'Soup')
        self.kitchen.learn('flat', 'r2', 'Other')
        self.assertEqual(self.kitchen.learned()['flat'][1:], ('r', 'Soup'))


class Helper(unittest.TestCase):
    def test_no_wine_for_somebody_who_is_pregnant(self):
        from app.logic.helper import Tools
        from engine.methods import Methods
        kitchen = Kitchen(':memory:')
        dish = dict(title='Mussels', steps=[dict(id='pan', method='boil', text='Boil', uses=[{'item': 'white-wine'}, {'item': 'leek'}])])
        self.assertIn('ok', Tools(K, F, S, Methods(), kitchen).propose_dish(**dish))
        kitchen.set('vulnerable', True)
        self.assertIn('white wine is not for', str(Tools(K, F, S, Methods(), kitchen).propose_dish(**dish)))


class Cooking(unittest.TestCase):
    def test_amounts_in_the_steps(self):
        from engine.scale import scale_step
        self.assertEqual(scale_step('Add 1 cup of milk, bake 20 minutes at 180 °C', 2), 'Add 1 cup [2 cup] of milk, bake 20 minutes at 180 °C')
        self.assertEqual(scale_step('Use a 2 quart pan', 2), 'Use a 2 quart pan')

    def test_no_chickpeas_for_chickpea_flour(self):
        self.assertIsNone(F.maybe(('chickpea-flour',), {'chickpea': 1}))
        self.assertEqual(F.maybe(('lemon-juice',), {'lemon': 1}), 'lemon')

    def test_oil_to_fry_in_is_not_eaten(self):
        from app.logic.find import Line
        self.assertTrue(stays_in_the_pan(K, 'x', Line('Oil for deep frying', True, ('vegetable-oil',)), None))
        self.assertFalse(stays_in_the_pan(K, 'x', Line('2 tablespoons oil', True, ('vegetable-oil',)), None))


class Sources(unittest.TestCase):
    """Values read by hand in the original files"""
    def test_german_table(self):
        milk = K.nutrition('raw-milk')
        self.assertEqual((milk.source, milk.values['calcium'][1], milk.values['fat'][1]), ('german-food-table', 120, 3.78))

    def test_season(self):
        self.assertEqual(K.seasons['leek'], {'spring', 'winter'})

    def test_season_of_the_day(self):
        import datetime as dt
        from app.pages.learn import season_of
        self.assertEqual([season_of(dt.date(2026, m, 1)) for m in (12, 2, 3, 8, 11)], ['winter', 'winter', 'spring', 'summer', 'autumn'])

    def test_efsa_list_is_linked_by_latin_name(self):
        self.assertIn('gingerols', K.botanical('ginger')[0][1])


class Links(unittest.TestCase):
    def test_a_correction_must_point_at_a_real_food(self):
        """For a night, 41 corrections were ignored because of the letters in front of the code"""
        from pipeline import link
        for r in link.read(link.LINKS/'never.csv'):
            if r['table'] in link.PREFIX and link.PREFIX[r['table']]:
                self.assertFalse(r['food_code'].startswith(link.PREFIX[r['table']]), r)


class LateSafety(unittest.TestCase):
    """Bilberry, raw flour and cassia: on the page of the ingredient, and flour and cinnamon not in every dish."""
    def test_rules(self):
        said = lambda i, line='': ' '.join(t for t, _ in S.advice(i, line=line))
        self.assertIn('nightshade', said('bilberry'))
        self.assertIn('raw dough', said('bread-flour'))
        self.assertIn('Ceylon', said('cassia'))
        self.assertNotIn('raw dough', said('flour', '200 g flour'))
        self.assertNotIn('coumarin', said('ceylon-cinnamon'))
        self.assertIn('botulism', said('honey', '1 tbsp honey'))


if __name__ == '__main__':
    unittest.main()
