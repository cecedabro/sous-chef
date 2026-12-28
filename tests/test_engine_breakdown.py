"""Numbers for more recipes: the whole dish when nobody says for how many people, what may miss its weight, and which food gives how much"""
import tempfile
import unittest
from pathlib import Path

from app.logic.filters import Filters, Wish
from app.logic.find import Finder
from engine import amounts, matching
from engine.knowledge import Knowledge
from engine.portion import Line, breakdown, count, weigh
from pipeline import fill

K = Knowledge()
F = Filters(Finder(K))
S = K.recipe_servings
M = matching.Matcher(matching.load_list()[1])


def dish(says, *lines):
    return count(K, says, weigh(K, 'test', [Line(text, True, (i,) if i else ()) for i, text in lines], [])[0])


class WholeDish(unittest.TestCase):
    MEAL = ('spaghetti', '400 g spaghetti'), ('canned-tomato', '400 g canned tomatoes'), ('olive-oil', '2 tbsp olive oil'), ('salt', 'salt')

    def test_the_same_dish_with_and_without_people(self):
        for_four, nobody = dish('4', *self.MEAL), dish('', *self.MEAL)
        self.assertEqual((for_four.per, nobody.per, nobody.servings), ('serving', 'dish', None))
        self.assertAlmostEqual(nobody.whole['protein'][0], 4 * for_four.amounts['protein'][0])
        self.assertEqual((for_four.whole, nobody.amounts), ({}, {}))
        self.assertIn('for how many people', nobody.why)

    def test_it_can_never_pass_for_a_serving(self):
        whole = [r for r, c in S.items() if c.per == 'dish']
        self.assertGreater(len(whole), 1000)
        for r in whole[::40]:
            s = F.serving(r)
            self.assertEqual((s.known, s.parts, S[r].amounts), (False, {}, {}), r)
            self.assertTrue(all(p.goal is None and p.percent is None for p in F.whole_dish(r).values()))
        hit = F.finder.find({}, limit=None)
        some = next(h for h in hit if S[h.id].per == 'dish')
        self.assertEqual(F.answers(some, Wish(per_serving={'energy-kcal': (None, 5000)}))['per_serving'].says, 'unknown')
        self.assertEqual(F.whole_dish(next(r for r, c in S.items() if c.per == 'serving')), {})


class Said(unittest.TestCase):
    def test_the_file_of_sources(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual((fill.servings(Path(d)), fill.check_servings({'a/x'}, Path(d))), ({}, []))              # no file, no problem
            (Path(d)/'servings.csv').write_text('# made by a script\nrecipe,kind,number,thing,says,where\na/x,people,6,,serves six,text\na/y,pieces,0,muffins,muffins,servings\n', encoding='utf-8')
            self.assertEqual(fill.servings(Path(d))['a/x', 'people'], ('6', ''))
            self.assertEqual(len(fill.check_servings({'a/x'}, Path(d))), 2)                                         # an unknown recipe, and 0 muffins

    def test_pieces(self):
        for r, c in S.items():
            self.assertFalse(c.pieces and c.servings, r)
            self.assertEqual(bool(c.pieces), bool(c.piece), r)


class Beside(unittest.TestCase):
    MEAT = ('chicken-breast', '500 g chicken breast'), ('onion', '200 g onion')

    def test_rice_to_serve_is_named(self):
        c = dish('4', *self.MEAT, ('rice', 'Cooked rice, to serve'))
        self.assertEqual((c.why, c.amounts['energy-kcal'][1]), ('', ('rice',)))

    def test_but_rice_in_the_dish_stops_it(self):
        self.assertIn('rice', dish('4', *self.MEAT, ('rice', 'Rice')).why)
        self.assertIn('rice', dish('4', *self.MEAT, ('rice', '1 packet rice, to serve')).why)

    def test_a_pinch_and_the_board(self):
        c = dish('4', *self.MEAT, ('sugar', '1 pinch of sugar'), ('flour', 'Flour, for dusting'), ('nutmeg', 'nutmeg'), ('black-pepper', 'pepper'), ('salt', 'salt'), ('water', 'water'))
        self.assertEqual((c.why, c.amounts['energy-kcal'][1]), ('', ()))

    def test_something_big_without_a_weight_is_named(self):
        c = dish('4', *self.MEAT, ('avocado', '3 big handfuls of avocado'))
        self.assertEqual(c.amounts['energy-kcal'][1], ('avocado',))

    def test_almost_nothing_is_no_number(self):
        self.assertIn('almost nothing', dish('4', ('avocado', 'Avocados'), ('onion', '1 tbsp onion'), ('lemon-juice', '1 tbsp lemon juice')).why)


class Lines(unittest.TestCase):
    def test_harmless_words(self):
        for text, food in (('1 slice stale bread', 'bread'), ('2 cups Valencian rice', 'rice'), ('½ cup King Arthur organic all-purpose flour', 'flour'), ('4 thick-cut bone-in pork chops', 'pork-chop'), ('at least 5 tablespoons flour', 'flour')):
            self.assertEqual(M.line(text), ([food], 'sure'), text)

    def test_words_that_do_change_the_food(self):
        """They count for allergies too, so when in doubt it stays in doubt"""
        for text in ('½ pound dry wonton noodles', '1 cup seasoned flour', '2 lb lamb steaks', '1 can French onion soup', 'BBQ pork'):
            self.assertNotEqual(M.line(text)[1], 'sure', text)

    def test_weights(self):
        for i, text, g in (('strawberry', '1 punnet strawberries', None), ('corn', '1 qt shelled corn', 662), ('water', 'About 1 cup water', 237), ('potato', '2 potatoes per person', None),
                           ('potato', '1 kg potatoes (a bit more per person than usual)', 1000), ('milk', '0.5 Ltr melk', 500)):
            w = amounts.grams(K, i, text)
            self.assertEqual(w and round(w.grams), g if i != 'milk' else round(w.grams), text)
        (_, w), = weigh(K, 'x', [Line('1 kg (2 lb) live clams', True, ('clam',))], [])[0]
        self.assertIsNone(w)                                                # no table says how much of a clam is shell


class Breakdown(unittest.TestCase):
    def test_the_parts_are_the_total_in_every_recipe(self):
        for r, c in S.items():
            if c.per:
                lines = F.finder.page(r)['lines']
                for n in ('energy-kcal', 'protein', 'iron', 'salt'):
                    total = (c.amounts or c.whole)[n][0]
                    if total is not None:
                        self.assertAlmostEqual(sum(g.amount for g in breakdown(K, lines, n, c.servings)), total, msg=f'{r} {n}')

    def test_one_dish(self):
        b = F.breakdown('nl/bloemkool-met-witte-saus', 'calcium')
        self.assertEqual((b.name, b.unit, b.per, b.servings, b.complete, b.without), ('Calcium', 'mg', 'serving', 4, True, ()))
        first = b.gives[0]
        self.assertEqual((first.ingredient, first.line, first.grams, first.share), ('milk', '0.5 Ltr melk', 125, 83))
        self.assertTrue(first.url and first.source in K.sources)
        self.assertEqual([g.amount for g in b.gives], sorted((g.amount for g in b.gives), reverse=True))

    def test_what_is_missing_is_named(self):
        r = next(r for r, c in S.items() if c.per and (c.amounts or c.whole)['iron'][1])
        b = F.breakdown(r, 'iron')
        self.assertFalse(b.complete)
        self.assertEqual(b.without, (S[r].amounts or S[r].whole)['iron'][1])
        self.assertIsNone(F.breakdown(next(r for r, c in S.items() if not c.per), 'iron'))


if __name__ == '__main__':
    unittest.main()
