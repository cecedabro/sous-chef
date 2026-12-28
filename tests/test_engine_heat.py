"""How each food is cooked, read from the steps, and what that does to the numbers"""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from app.logic.filters import Filters
from app.logic.find import Finder
from engine import amounts
from engine.heat import WORDS, Cooked, cooked_in, left
from engine.knowledge import Knowledge
from engine.portion import Line, breakdown, count, stays, weigh
from pipeline import fill

K = Knowledge()
F = Filters(Finder(K))


def ways(steps, *foods, language='en'):
    """-> {food: 'boil', 'boil away' or None}"""
    got = cooked_in(K, [Line(i, True, (i,)) for i in foods], [('', s) for s in steps], language)
    return {i: c and c.method + (' away' if c.away else '') for i, c in zip(foods, got)}


class Steps(unittest.TestCase):
    def test_what_is_in_the_pan_cooks_along(self):
        self.assertEqual(ways(['Fry the onion in a pan.', 'Add the carrots and stock.', 'Simmer for 20 minutes.', 'Garnish with parsley.'], 'onion', 'carrot', 'parsley'),
                         {'onion': 'simmer', 'carrot': 'simmer', 'parsley': None})

    def test_the_water(self):
        self.assertEqual(ways(['Boil the potatoes until soft. Drain.', 'Mash them with the butter.'], 'potato', 'butter'), {'potato': 'boil away', 'butter': None})
        self.assertEqual(ways(['Boil the potatoes in the soup.'], 'potato'), {'potato': 'boil'})
        self.assertEqual(ways(['Boil the potatoes. Do not drain.'], 'potato'), {'potato': 'boil'})
        self.assertEqual(ways(['Soak the beans and drain.', 'Boil the beans.'], 'kidney-bean'), {'kidney-bean': 'boil'})
        self.assertEqual(ways(['Cook the spaghetti.'], 'spaghetti'), {'spaghetti': 'boil away'})
        self.assertEqual(ways(['Fry the bacon. Drain on paper towels.'], 'bacon'), {'bacon': 'fry'})

    def test_words_that_are_no_cooking(self):
        self.assertEqual(ways(['Preheat the oven to 180 °C.', 'Mix the flour and the baking powder on a baking sheet.'], 'flour'), {'flour': 'none'})
        self.assertEqual(ways(['Mix the tomato with roasted peanuts.'], 'tomato'), {'tomato': 'none'})

    def test_the_oven_takes_everything_and_what_comes_later_is_not_in_it(self):
        self.assertEqual(ways(['Mix the flour and the eggs.', 'Bake for 30 minutes.', 'Leave to cool.', 'Spread the cream on top.'], 'flour', 'egg', 'cream'), {'flour': 'bake', 'egg': 'bake', 'cream': None})

    def test_all_ingredients_until_and_them(self):
        self.assertEqual(ways(['Combine all ingredients and simmer until the carrots are soft.'], 'carrot', 'beef'), {'carrot': 'simmer', 'beef': 'simmer'})
        self.assertEqual(ways(['Fry the beef.', 'Peel the carrots. Add them to the pan.'], 'beef', 'carrot'), {'beef': 'fry', 'carrot': 'fry'})

    def test_no_table_for_it_and_no_steps(self):
        self.assertEqual(ways(['Put the potato in the microwave.'], 'potato'), {'potato': None})
        self.assertEqual(ways([], 'potato'), {'potato': None})

    def test_dutch(self):
        self.assertEqual(ways(['Verwarm de oven voor op 180 °C.', 'Kook de aardappelen gaar en giet ze af.', 'Fruit de ui.', 'Voeg de spinazie toe.'], 'potato', 'onion', 'spinach', language='nl'),
                         {'potato': 'boil away', 'onion': 'fry', 'spinach': 'fry'})
        self.assertEqual(ways(['Meng de bloem en het ei.', '30 minuten bakken in de oven.'], 'flour', 'egg', language='nl'), {'flour': 'bake', 'egg': 'bake'})

    def test_it_says_which_words(self):
        for r in list(K.recipe_servings)[::60]:
            page = F.finder.page(r)
            text = ' '.join(s for _, s in page['steps'])
            for l, _ in page['lines']:
                if l.cooked and l.cooked.method != 'none':
                    self.assertIn(l.cooked.method, WORDS)
                    self.assertTrue(all(part in text for part in l.cooked.sentence.split(' … ')), r)


KIND = {'spinach': 'leafy', 'potato': 'potato'}
STAYS = {('leafy', 'boil', 'away', 'vitamin-c'): (.4, 'usda-sr-legacy', '1 SPINACH'), ('leafy', 'boil', 'kept', 'vitamin-c'): (.55, 'usda-sr-legacy', '2 SPINACH'),
         ('leafy', 'boil', '', 'vitamin-b1'): (.7, 'usda-sr-legacy', '3 SPINACH'), ('leafy', 'boil', 'away', 'sodium'): (.5, 'usda-sr-legacy', '1 SPINACH')}


class WithTable:
    """The knowledge, with a small table of our own"""
    cooking_kind, stays = KIND, STAYS
    def __getattr__(self, name): return getattr(K, name)


class Numbers(unittest.TestCase):
    def test_the_share(self):
        away, kept = Cooked('boil', True, 'x'), Cooked('boil', False, 'x')
        k = SimpleNamespace(cooking_kind=KIND, stays=STAYS)
        self.assertEqual([left(k, 'spinach', 'raw', c, n).share for c, n in ((away, 'vitamin-c'), (kept, 'vitamin-c'), (away, 'vitamin-b1'), (away, 'salt'))], [.4, .55, .7, .5])
        for c, state, food, n, sold in ((None, 'raw', 'spinach', 'vitamin-c', False), (away, 'cooked', 'spinach', 'vitamin-c', False), (away, 'raw', 'spinach', 'vitamin-c', True),
                                        (away, 'raw', 'beef', 'vitamin-c', False), (away, 'raw', 'spinach', 'selenium', False)):
            got = left(k, food, state, c, n, sold)
            self.assertEqual((got.share, got.known, bool(got.why)), (1, False, True), (food, state, n))
        self.assertEqual(left(k, 'beef', 'raw', Cooked('none', False, ''), 'iron').known, True)

    def test_the_total_and_the_breakdown_change_together(self):
        k = WithTable()
        lines = [Line('400 g spinach', True, ('spinach',)), Line('200 g potatoes', True, ('potato',))]
        raw = weigh(k, 'x', lines, [])[0]
        boiled = weigh(k, 'x', lines, [('', 'Boil the spinach and the potatoes. Drain.')])[0]
        before, after = (breakdown(k, some, 'vitamin-c', 2) for some in (raw, boiled))
        amount = lambda some, i: next(g for g in some if g.ingredient == i)
        self.assertAlmostEqual(amount(after, 'spinach').amount, amount(before, 'spinach').amount * .4)
        self.assertEqual((amount(after, 'spinach').change, amount(after, 'spinach').factor_row, amount(after, 'spinach').cooked), (-60, '1 SPINACH', 'boiled, the water thrown away'))
        self.assertEqual((amount(after, 'potato').change, amount(before, 'spinach').change, amount(before, 'spinach').cooked), (None, None, None))
        self.assertAlmostEqual(count(k, '2', boiled).amounts['vitamin-c'][0], sum(g.amount for g in after))
        self.assertEqual(count(k, '2', boiled).amounts['protein'], count(k, '2', raw).amounts['protein'])

    def test_never_twice(self):
        for r, c in list(K.recipe_servings.items())[::20]:
            for l, w in F.finder.page(r)['lines'] if c.per else ():
                p = l.options and amounts.profile(K, l.options[0], amounts.state_of(l.text))
                if p and (p.state in ('cooked', 'tinned') or amounts.state_of(l.text) in ('cooked', 'tinned')):
                    self.assertEqual(stays(K, l, p, 'vitamin-c').share, 1, (r, l.text))

    def test_the_line_that_stands_with_it(self):
        b = F.breakdown(next(r for r, c in K.recipe_servings.items() if c.per), 'iron')
        self.assertIn('estimate', b.says)
        self.assertTrue(all(g.why and (g.change is None or g.change <= 0) for g in b.gives))


class File(unittest.TestCase):
    def test_no_file_and_a_wrong_line(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            self.assertEqual(fill.cooking(K, d, d/'cooking.yaml'), ([], [], []))
            (d/'cooking.yaml').write_text('already: [canned-tomato]\nkinds:\n  - {kind: leafy, for: [spinach]}\n  - {kind: other, groups: [vegetable], not: [garlic]}\n', encoding='utf-8')
            (d/'cooking.csv').write_text('# made by a script\nkind,method,liquid,nutrient,left,source,row\nleafy,boil,away,iron,0.8,usda-sr-legacy,1 X\nleafy,boil,away,gold,0.8,usda-sr-legacy,1 X\n', encoding='utf-8')
            kinds, rows, wrong = fill.cooking(K, d, d/'cooking.yaml')
            kinds = dict(kinds)
            self.assertEqual((kinds['spinach'], kinds['carrot'], kinds.get('garlic'), kinds.get('canned-tomato'), kinds.get('beef')), ('leafy', 'other', None, None, None))
            self.assertEqual((len(rows), len(wrong)), (2, 1))


if __name__ == '__main__':
    unittest.main()
