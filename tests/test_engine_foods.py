"""Search in the ingredients: "the most iron per 100 g", and what we do not know"""
import tempfile
import unittest
from pathlib import Path

from app.logic.find import Finder
from app.logic.foods import Foods, FoodWish, Portion
from app.logic.kitchen import Kitchen
from engine.knowledge import Knowledge

K = Knowledge()
KINDS = '''foods:
  - {kind: herb, words: "a teaspoon, dried", as_sold: 1, groups: [herb]}
  - {kind: pasta, words: "a plate of pasta", raw: 75, cooked: 195, for: [pasta]}
  - {kind: liver, words: "a portion of liver", raw: 125, for: [liver, chicken-liver]}
  - {kind: vegetables, words: "vegetables with a main meal", raw: 150, cooked: 150, groups: [vegetable], not: [seaweed]}
'''
with tempfile.TemporaryDirectory() as d:
    (Path(d)/'portions.yaml').write_text(KINDS, encoding='utf-8')
    F = Foods(Finder(K), Path(d)/'portions.yaml')
NO_FILE = Foods(F.finder, Path('/there/is/no/file.yaml'))
ids = lambda found: [h.id for h in found.hits]


class Sorting(unittest.TestCase):
    def test_the_most_iron(self):
        found = F.find(sort='iron')
        some = [0 if h.less else h.amount for h in found.hits if h.amount is not None]                    # "less than 1" is no 1
        self.assertEqual(some, sorted(some, reverse=True))
        self.assertEqual(len(found.hits), len(K.names))                     # nothing is hidden
        self.assertEqual(found.unsorted, len(K.names) - len(some))
        self.assertTrue(all(h.amount is None for h in found.hits[len(some):]))
        first = found.hits[0]
        self.assertTrue(first.unit == 'mg' and first.state and first.food and first.source in K.sources)

    def test_dried_herbs_do_not_win_without_a_word(self):
        for h in F.find(sort='iron').hits[:40]:
            if K.group[h.id] in ('herb', 'spice'):
                self.assertIn('little', h.small, h.id)
        for h in NO_FILE.find(sort='iron').hits[:40]:                       # also when we have no portions yet
            if K.group[h.id] in ('herb', 'spice') or h.id == 'wakame':
                self.assertIn('little', h.small, h.id)

    def test_per_portion(self):
        found = F.find(sort='iron', per='portion')
        self.assertIn('liver', found.hits[0].id)
        self.assertNotIn('herb', {K.group[h.id] for h in found.hits[:20]})
        by = {h.id: h for h in found.hits}
        hundred, _, _ = F.amount('chicken-liver', 'iron')
        self.assertEqual((by['chicken-liver'].grams, by['chicken-liver'].amount), (125, hundred * 1.25))
        self.assertIsNone(by['flour'].amount)
        self.assertIn('normal portion', by['flour'].notes[0])
        self.assertEqual(NO_FILE.find(sort='iron', per='portion').unsorted, len(K.names))

    def test_a_portion_goes_with_the_state(self):
        self.assertEqual((F.portion('spaghetti', 'dried'), F.portion('spaghetti', 'cooked')), (Portion(75, 'a plate of pasta'), Portion(195, 'a plate of pasta')))
        self.assertIsNone(F.portion('lemongrass', 'raw'))
        self.assertIsNone(F.portion('wakame', 'dried'))

    def test_cooked(self):
        found = F.find(wish=FoodWish(state='cooked'), sort='protein')
        self.assertEqual({h.state for h in found.hits if h.amount is not None}, {'cooked'})

    def test_a_borrowed_number_is_not_its_own(self):
        borrowed = next(i for i in K.names if (n := K.nutrition(i)) and n.note.startswith('borrowed'))
        self.assertIsNone(F.numbers(borrowed))

    def test_by_name(self):
        names = [h.name for h in F.find(text='ui').hits]
        self.assertEqual(names, sorted(names))
        self.assertIn('onion', names)                                       # ui is Dutch for it


class Filters(unittest.TestCase):
    def test_the_answers_are_counted(self):
        found = F.find(wish=FoodWish(least={'iron': 5}), sort='iron')
        self.assertTrue(all(h.amount >= 5 for h in found.hits))
        no, unknown = found.hidden['least']
        self.assertEqual(len(found.hits) + no + unknown, len(K.names))
        more = F.find(wish=FoodWish(least={'iron': 5}, maybe=('least',)), sort='iron')
        self.assertEqual((more.unsure, len(more.hits)), (unknown, len(found.hits) + unknown))
        self.assertEqual(ids(more)[:len(found.hits)], ids(found))           # what surely fits stays in front

    def test_the_count_and_a_limit(self):
        wish = FoodWish(least={'iron': 5}, maybe=('least',))
        everything, some = F.find(wish=wish, sort='iron'), F.find(wish=wish, sort='iron', limit=10)
        self.assertEqual((some.hits, some.total, some.unsure), (everything.hits[:10], len(everything.hits), everything.unsure))
        self.assertEqual(F.count(wish=wish), len(everything.hits))

    def test_two_limits_group_and_home(self):
        wish = FoodWish(least={'protein': 15}, most={'fat': 5}, group=('fish',))
        for h in F.find(wish=wish, sort='protein').hits:
            self.assertTrue(K.group[h.id] == 'fish' and F.amount(h.id, 'fat')[0] <= 5, h.id)
        self.assertEqual({'cheddar', 'salt'} & set(ids(F.find({'cheddar': 1}, FoodWish(home=True)))), {'cheddar', 'salt'})
        self.assertNotIn('salmon', ids(F.find({'cheddar': 1}, FoodWish(home=True))))

    def test_diet(self):
        found = ids(F.find(wish=FoodWish(diet='vegan')))
        self.assertTrue('lentil' in found and not {'salmon', 'chicken', 'milk', 'honey'} & set(found))
        found = ids(F.find(wish=FoodWish(diet='no meat')))
        self.assertTrue({'salmon', 'fish-sauce', 'lentil'} <= set(found) and not {'chicken', 'chicken-stock', 'lard', 'gelatin', 'xo-sauce', 'parmesan'} & set(found))

    def test_allergies(self):
        found = F.find(wish=FoodWish(allergies=('milk',), maybe=('allergies',)))
        self.assertFalse([h.id for h in found.hits if 'milk' in F.finder.allergens_in[h.id]])
        self.assertTrue(any('check the label' in h.notes for h in found.hits))
        kitchen = Kitchen(':memory:')
        kitchen.set('allergies', ['nut'])
        self.assertEqual(F.standard(kitchen), FoodWish(allergies=('nut',)))

    def test_season(self):
        found = F.find(wish=FoodWish(season='winter'))
        self.assertIn('kale', ids(found))
        self.assertEqual(found.hidden['season'][1], len(K.names) - len(K.seasons))         # no season known is not "out of season"

    def test_with_and_without_numbers(self):
        known, unknown = (set(ids(F.find(wish=FoodWish(numbers=x)))) for x in ('known', 'unknown'))
        self.assertEqual((known | unknown, known & unknown), (set(K.names), set()))

    def test_a_wrong_word_is_said(self):
        for wrong in (dict(sort='irn'), dict(per='kilo'), dict(wish=FoodWish(least={'x': 1})), dict(wish=FoodWish(group=('sweets',))), dict(wish=FoodWish(season='monday')), dict(wish=FoodWish(allergies=('cats',)))):
            with self.assertRaises(ValueError, msg=wrong):
                F.find(**wrong)


if __name__ == '__main__':
    unittest.main()
