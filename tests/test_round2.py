"""What the second round of readers found (docs/reviews/2026-12-27-round-2.md). One test for every bug, so it cannot come back."""
import unittest

from app import goals
from app.find import Finder
from app.kitchen import Kitchen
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


if __name__ == '__main__':
    unittest.main()
