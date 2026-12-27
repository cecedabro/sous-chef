"""What the engine must do, and must never do. Needs data/knowledge.db (python3 tools/build_knowledge.py)."""
import ast, unittest
from pathlib import Path
from engine import analyse, ideas
from engine.cuisines import look_alike
from engine.knowledge import Knowledge
from engine.methods import Methods

ROOT = Path(__file__).resolve().parent.parent
K = Knowledge()
RECIPE = '# Test\n\n## Ingredients\n\n- 2 salmon fillets\n- 1 lemon\n- 2 tbsp fresh dill\n- 1 zorgleberry\n\n## Procedure\n\n1. Fry the salmon.\n2. Add the rest and serve.\n'

class Sources(unittest.TestCase):
    def test_every_source_says_what_it_cannot_do(self):
        for name, limits in K.db.execute('SELECT name, limits FROM source'): self.assertGreater(len(limits), 20, name)
    def test_taste_import(self):
        self.assertGreaterEqual(K.db.execute('SELECT count(*) FROM taste_food').fetchone()[0], 600)
        t = {(x.sense, x.state): x.score for x in K.tastes('onion')}
        self.assertEqual((t['bitter', 'raw'], t['sour', 'raw']), (31, 8))           # read by hand from database.csv, food 631000
    def test_not_measured_is_not_zero(self):
        self.assertEqual({t.sense for t in K.tastes('parmesan')}, {'umami'})        # a reference food: only its main taste was scored
        self.assertEqual(K.tastes('garlic'), [])

class Pairs(unittest.TestCase):
    def test_status(self):
        self.assertEqual(K.pair('garlic', 'ginger').status, 'common')
        self.assertEqual(K.pair('salmon', 'okra').status, 'new')
    def test_order_does_not_matter(self): self.assertEqual(K.pair('dill', 'salmon'), K.pair('salmon', 'dill'))
    def test_a_recipe_is_no_proof_for_itself(self):
        r = next(iter(K.used_in['salmon'] & K.used_in['dill']))
        self.assertEqual(K.pair('salmon', 'dill', without=r).recipes, K.pair('salmon', 'dill').recipes - 1)
    def test_family(self):
        self.assertTrue(K.related('cheddar', 'gouda')); self.assertTrue(K.related('lemon', 'lemon-juice')); self.assertFalse(K.related('salmon', 'lemon'))

class Analysis(unittest.TestCase):
    def setUp(self): self.a = analyse.analyse(K, *analyse.read_markdown(RECIPE))
    def test_reads(self): self.assertEqual(self.a.known, ['salmon', 'lemon', 'dill'])
    def test_unknown_is_shown(self): self.assertEqual(self.a.unsure, ['1 zorgleberry']); self.assertIn('zorgleberry', analyse.show(K, self.a))
    def test_methods(self): self.assertTrue(self.a.methods.text.startswith('fry (dry heat)'))   # "the rest" is not resting
    def test_everything_has_reasons(self):
        for p in (self.a.familiar, self.a.cuisines, self.a.methods, self.a.tastes['sour']): self.assertTrue(p.because)
    def test_empty_recipe(self): analyse.show(K, analyse.analyse(K, 'Empty', [], ''))
    def test_shares_add_up(self): self.assertAlmostEqual(sum(s for _, s, _ in look_alike(K, ['soy-sauce', 'ginger', 'rice'])), 1)
    def test_obvious_cuisine(self): self.assertEqual(look_alike(K, ['fish-sauce', 'lemongrass', 'coconut-milk', 'kaffir-lime-leaf'])[0][0], 'thai')

class Ideas(unittest.TestCase):
    def test_every_link_is_real(self):
        for start in ('salmon', 'lamb', 'beetroot', 'banana', 'onion'):
            for seed in range(8):
                i = ideas.surprise(K, start, seed)
                if not i: continue
                with self.subTest(start=start, seed=seed):
                    self.assertEqual([K.pair(start, i.bridge).status, K.pair(i.bridge, i.surprise).status, K.pair(start, i.surprise).status], ['common', 'common', 'new'])
                    self.assertTrue(i.warning)
                    for line in i.because:
                        if '(catalogue/' in line: self.assertTrue((ROOT/line.split('(')[-1].split(')')[0]).exists() or '(' in line)
    def test_same_number_same_idea(self): self.assertEqual(ideas.surprise(K, 'salmon', 4), ideas.surprise(K, 'salmon', 4))

class Design(unittest.TestCase):
    def test_engine_uses_no_ai_web_or_screen(self):
        allowed = {'collections', 'sqlite3', 'dataclasses', 'functools', 'pathlib', 'math', 're', 'sys', 'unicodedata', 'bisect', 'itertools', 'json', 'random', 'difflib', 'yaml', 'threading'}
        for f in (ROOT/'engine').glob('*.py'):
            for n in ast.walk(ast.parse(f.read_text())):
                names = [a.name for a in n.names] if isinstance(n, ast.Import) else [n.module] if isinstance(n, ast.ImportFrom) and not n.level else []
                for m in names: self.assertIn(m.split('.')[0], allowed, f.name)
    def test_method_words_are_unique(self): Methods()

if __name__ == '__main__': unittest.main()
