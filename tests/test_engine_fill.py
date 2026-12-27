"""Numbers and weights that the sources chat found for places where we had nothing: data/fill/"""
import tempfile
import unittest
from pathlib import Path

from engine import amounts, portion
from engine.knowledge import Knowledge
from pipeline import fill, link, tables

K = Knowledge()
VALUES, WEIGHTS = (link.read(fill.FOLDER/f) for f in ('fill.csv', 'weights.csv'))


class Food:
    code, values = tables.PREFIX['norwegian-food-table'] + '06.042', {'folate': (30, None)}


class Check(unittest.TestCase):
    def of(self, name, text):
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/name).write_text('# made by a script\n' + text, encoding='utf-8')
            return fill.check({'onion'}, {'norwegian-food-table': [Food]}, Path(d))

    def test_good(self):
        self.assertEqual(self.of('fill.csv', 'ingredient,state,nutrient,table,food_code,match\nonion,raw,folate,norwegian-food-table,06.042,same\n'), [])
        self.assertEqual(self.of('nothing.csv', ''), [])

    def test_wrong(self):
        for row, says in (('onoin,raw,folate,norwegian-food-table,06.042,same', 'did you mean "onion"'), ('onion,raw,iron,norwegian-food-table,06.042,same', 'no number for "iron"'),
                          ('onion,raw,folate,norwegian-food-table,99,same', '99'), ('onion,raw,folate,norwegian-food-table,06.042', '5 fields'), ('onion,raw,folate,dutch-taste-database,1,same', 'no food table')):
            self.assertIn(says, ' '.join(self.of('fill.csv', 'ingredient,state,nutrient,table,food_code,match\n' + row + '\n')), row)
        self.assertIn('more than 0', self.of('weights.csv', 'ingredient,unit,grams,table,food_code,row,match\nonion,slice,0,norwegian-food-table,06.042,x,same\n')[0])


class Reading(unittest.TestCase):
    def test_new_units(self):
        class K2:
            group = names = {'butter': 'x', 'bacon': 'x', 'stock-cube': 'x', 'cumin': 'x'}
            sources = {'t': ('a table',)}
            weigh = {'butter': ('stick', 113), 'bacon': ('slice', 28), 'stock-cube': ('cube', 4), 'cumin': ('teaspoon', 3)}
            portions = classmethod(lambda c, i: [(*c.weigh[i], 'food', 't')])
        for i, line, g in (('butter', '1 stick butter', 113), ('bacon', '6 strips bacon', 168), ('bacon', '8 slices cooked bacon', None), ('stock-cube', '2 chicken stock cubes', 8), ('cumin', '1 teaspoon cumin', 3), ('cumin', '1 tbsp cumin', 9)):
            got = amounts.grams(K2, i, line)
            self.assertEqual(got and got.grams, g, line)


class Shells(unittest.TestCase):
    def test_mussels(self):
        def plate(text, i='mussel'):
            (l, w), = portion.weigh(K, 'x', [portion.Line(text, True, (i,))], [])[0]
            return w and round(portion.on_the_plate(K, l, w))
        self.assertEqual([plate(t) for t in ('2 kg mosselen', '2 kg mosselen met schelp', '450 g (1 lb) mussels, rinsed and scrubbed', '200 g gekookte mosselen (alleen mosselen, zonder schelpen)', '100 g mussels')], [640, 640, 144, 200, None])


@unittest.skipUnless(VALUES, 'data/fill/fill.csv is not here yet')
class Filled(unittest.TestCase):
    def test_only_an_empty_place_and_always_named(self):
        used = 0
        for r in VALUES:
            n = K.nutrition(r['ingredient'], r['state'])
            if n and r['nutrient'] in n.filled:
                used += 1
                f = n.filled[r['nutrient']]
                self.assertEqual((f.source, f.match), (r['table'], r['match']))
                self.assertNotEqual(f.code, n.code)
                own = K.db.execute('SELECT 1 FROM nutrition_value WHERE code = ? AND nutrient = ?', (n.code, r['nutrient'])).fetchone()
                self.assertTrue(not own or r['nutrient'] in K._outliers.get((r['ingredient'], n.code), ()), r)
        self.assertGreater(used, .95 * len(VALUES))


@unittest.skipUnless(WEIGHTS, 'data/fill/weights.csv is not here yet')
class Weights(unittest.TestCase):
    def test_they_are_in(self):
        self.assertEqual([r for r in WEIGHTS if r['unit'] not in {u for u, *_ in K.portions(r['ingredient'])}], [])


if __name__ == '__main__':
    unittest.main()
