"""Bread and amounts. The percentages are checked against the ones printed in the source recipe."""
import re, unittest
from pathlib import Path
from engine import amounts, baking, cooking, recipe
from engine.knowledge import Knowledge
from engine.methods import Methods

K, M = Knowledge(), Methods(); ROOT = Path(__file__).resolve().parent.parent
def load(name): return recipe.load(name, K.names, M)
def grams(i, line): w = amounts.grams(K, i, line); return w and round(w.grams, 1)

class Dough(unittest.TestCase):
    def test_same_percentages_as_the_source(self):
        for name, water in (('baguette', 11.85 + 59.25), ('easy-french-bread', 6.12)):
            d = baking.dough(K, load(name)); text = (ROOT/f"catalogue/recipes/{load(name).source}.md").read_text(encoding='utf-8')
            self.assertAlmostEqual(d.water, water, 1); self.assertAlmostEqual(d.percent['salt'], float(re.search(r'\| Salt.*?([\d.]+)% \|', text)[1]), 1)
    def test_water_in_milk_counts(self): d = baking.dough(K, load('easy-french-bread')); self.assertGreater(d.all_water, 50); self.assertTrue(any('milk' in b for b in d.because))
    def test_no_flour_no_dough(self): self.assertIsNone(baking.dough(K, load('grilled-salmon-lemon-butter')))
    def test_plan(self):
        moments, unknown = baking.plan(load('baguette')); self.assertEqual((moments[-1].end, moments[-1].longest), (331, 378)); self.assertIn('loaves', unknown)
        self.assertFalse(next(m for m in moments if m.step == 'first-rise').hands); self.assertTrue(next(m for m in moments if m.step == 'first-knead').hands)
    def test_side_by_side(self): m = {x.step: x for x in baking.plan(load('easy-french-bread'))[0]}; self.assertEqual(m['yeast-awake'].start, 0)

class Rules(unittest.TestCase):
    def check(self, *steps): r = recipe.Recipe({'title': 'T', 'steps': [{'id': f's{n}', **s} for n, s in enumerate(steps)]}, K.names, M); return ' '.join(f.because[1] + f.text for f in cooking.check(K, r))
    DOUGH = [{'item': 'flour', 'grams': 500}, {'item': 'dry-yeast', 'grams': 5}]
    def test_yeast_dough_must_rise(self):
        bad = self.check({'method': 'mix', 'uses': self.DOUGH}, {'method': 'bake', 'uses': [{'item': 's0'}]}); good = self.check({'method': 'mix', 'uses': self.DOUGH}, {'method': 'rest', 'uses': [{'item': 's0'}]}, {'method': 'bake', 'uses': [{'item': 's1'}]})
        self.assertIn('never rises', bad); self.assertNotIn('never rises', good)
    def test_water_in_dough(self):
        mix = lambda g: self.check({'method': 'mix', 'uses': [*self.DOUGH, {'item': 'water', 'grams': g}]})
        self.assertIn('90% water', mix(450)); self.assertNotIn('% water', mix(330))

class Amounts(unittest.TestCase):
    def test_known(self):
        for i, line, want in (('onion', '2 onions, chopped', 320), ('garlic', '3 garlic cloves', 9), ('garlic', '2 cloves garlic', 6), ('salmon', '4 ea. (24 ounces) salmon fillets', 680.4), ('potato', '1½ kg potatoes', 1500), ('water', '1 cup water', 236.6),
                              ('olive-oil', '2-3 tbsp olive oil', 20), ('egg', '1 egg', 55), ('flour', '1 1/2 cups flour', 195.2), ('tomato', '2 (400 g) cans tomatoes', 800)): self.assertEqual(grams(i, line), want, line)
    def test_unknown_stays_unknown(self):
        for i, line in (('cabbage', '12 cabbage leaves'), ('salt', 'Salt to taste'), ('lemon', '1 lemon wedge'), ('tomato', '2 cans (400 g) tomatoes'), ('onion', '1 bunch onions'), ('saffron', '3 saffron')): self.assertIsNone(grams(i, line), line)
    def test_a_nutrient_counts_how_many_it_knows(self): n = amounts.nutrition(K, [('salmon', 100), ('onion', 100)]); self.assertEqual(n['protein'][3], 2); self.assertGreater(n['protein'][1], 20.5)

if __name__ == '__main__': unittest.main()
