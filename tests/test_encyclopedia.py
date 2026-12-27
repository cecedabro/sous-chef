"""Nutrition, spice mixes, wild plants and the pages built from them. Values were read by hand in the original files."""
import re, unittest
from pathlib import Path
import yaml
from engine import mixes
from engine.encyclopedia import Encyclopedia
from engine.knowledge import Knowledge
from engine.methods import Methods
from engine.recipe import Recipe
from engine.safety import Safety

from pipeline.tables import PREFIX
ROOT = Path(__file__).resolve().parent.parent
K = Knowledge(); S = Safety(K); E = Encyclopedia(K, S, Methods())

TABLE_OF = {letters: table for table, letters in PREFIX.items() if letters}

class Nutrition(unittest.TestCase):
    def test_import(self):
        self.assertGreaterEqual(K.db.execute("SELECT count(*) FROM nutrition_food WHERE source_id = 'ciqual'").fetchone()[0], 3400)
        self.assertEqual(K.nutrition('salmon').values['vitamin-b12'][1:], (3.95, 'µg', None), 'CIQUAL has a new edition? Look at food 26036 in it and write the new number here')
        self.assertEqual(K.nutrition('salmon', 'raw').values['protein'][1], 20.5)
    def test_unknown_is_not_zero(self):
        self.assertIsNone(K.nutrition('daisy'))
        self.assertEqual(K.db.execute("SELECT count(*) FROM nutrition_value JOIN nutrition_food USING (code) WHERE name_en = 'Lamb, cutlet, raw' AND nutrient = 'chloride'").fetchone()[0], 0)      # "-" in the original
    def test_trace_and_below_are_kept(self):
        v = K.nutrition('salmon').values
        self.assertEqual((v['sugars'][3], v['fibre'][3]), ('trace', 'below'))
    def test_borrowed_says_so(self): self.assertIn('borrowed from', K.nutrition('purple-carrot').note)
    def test_a_state_that_we_do_not_have_is_unknown(self): self.assertIsNone(K.nutrition('salmon', 'dried'))

    def test_one_table_per_profile(self):
        for i in K.names:
            n = K.nutrition(i)
            if n: self.assertEqual(TABLE_OF.get(n.code[:3], 'ciqual'), n.source, i)
    def test_norway(self):
        v = dict(K.db.execute("SELECT nutrient, amount FROM nutrition_value WHERE code = 'no:06.042'")); self.assertEqual(K.db.execute("SELECT name_en FROM nutrition_food WHERE code = 'no:06.042'").fetchone()[0], 'Onion, Norwegian, raw')
        self.assertEqual([(u, g) for u, g, *_ in K.portions('onion') if u == 'piece'], [('piece', 160)]); self.assertEqual(K.portions('garlic')[0][:2], ('clove', 3)); self.assertLess(v['protein'], 3)
    def test_britain(self):
        self.assertGreaterEqual(K.db.execute("SELECT count(*) FROM nutrition_food WHERE source_id = 'cofid'").fetchone()[0], 2800)
        self.assertEqual(K.db.execute("SELECT name_en FROM nutrition_food WHERE code = 'uk:13-669-2'").fetchone()[0], 'Watercress, raw')        # one code for two foods in the original
    def test_weight_not_known_is_empty(self): self.assertEqual(K.portions('daisy'), [])

class Identity(unittest.TestCase):
    def test_salmon_is_a_fish_and_quark_is_no_particle(self):
        for i in K.names:
            x = K.identity(i)
            if x: self.assertRegex(x.wikidata, r'^Q\d+$'); self.assertNotRegex(x.description or '', r'(?i)particle|album|village|surname', i)
        self.assertEqual(K.identity('stinging-nettle').latin, 'Urtica dioica')
    def test_second_opinion_never_says_free_from(self): self.assertEqual(K.db.execute("SELECT count(*) FROM allergen WHERE level NOT IN ('contains', 'may_contain')").fetchone()[0], 0)
    def test_only_named_by_them_means_read_the_label(self): self.assertIn(('mustard', 'may_contain'), K.allergens('horseradish'))
    def test_confirmed(self): self.assertIn('milk', K.confirmed('parmesan'))

class Mixes(unittest.TestCase):
    def test_amounts(self):
        for line, want in (('1½ tbsp cumin', ('spoons', 4.5)), ('1/2 tsp salt', ('spoons', .5)), ('15 grams bay leaves', ('grams', 15)), ('2 cloves garlic', None)): self.assertEqual(mixes.amount(line), want, line)
    def test_shares(self):
        m = K.mixes['h/homemade-baharat']; self.assertAlmostEqual(sum(m.items.values()), 1, 2); self.assertAlmostEqual(m.items['allspice'], 6 / 22.5, 3)
    def test_no_shares_when_units_do_not_match(self): self.assertEqual(mixes.shares([('a', '1 tsp a'), ('b', '3 cloves b'), ('c', '10 g c')]), {})
    def test_article(self): self.assertEqual(set(K.mixes['w/pesto'].items), {'basil', 'olive-oil', 'pine-nut', 'garlic'})
    def test_similar(self): self.assertIn('Xawaash', [o.title for _, o in E.like(K.mixes['h/homemade-baharat'])])

class Wild(unittest.TestCase):
    def check(self, item, method='mix', **use): return S.check(Recipe({'title': 'T', 'steps': [{'id': 's', 'method': method, 'uses': [{'item': item, **use}]}]}, K.names, Methods()))
    def test_wild_is_never_called_safe(self):
        for i in E.wild:
            if K.group[i] == 'wild plant': self.assertTrue(self.check(i, 'boil'), i); self.assertIn('unknown', {f.status for f in self.check(i, 'boil')} | ({'unknown'} if i == 'elderberry' else set()), i)
    def test_wild_garlic_look_alike(self): self.assertIn('lily of the valley', self.check('wild-garlic')[0].text)
    def test_elderberry(self): self.assertEqual((self.check('elderberry')[0].status, self.check('elderberry', 'boil')[0].status), ('problem', 'ok'))
    def test_never_suggested_is_no_ingredient(self):
        names = {n for n, _ in K.aliases}
        for r in S.rules['never_suggest']:
            for n in re.findall(r'[\w ]+', r['name']): self.assertNotIn(n.strip(), names)

class Pages(unittest.TestCase):
    def test_every_link_works(self):
        bad = []
        for f in [*(ROOT/'encyclopedia').rglob('*.md'), ROOT/'safety/README.md']:
            for link in re.findall(r'\]\(([^)#]+)[^)]*\)', f.read_text(encoding='utf-8')):
                if not link.startswith('http') and not (f.parent/link).exists(): bad.append(f'{f.relative_to(ROOT)}: {link}')
        self.assertEqual(bad[:5], [])
    def test_pages_are_up_to_date(self):
        for i in ('salmon', 'cumin', 'wild-garlic'): self.assertIn(E.ingredient(i), (ROOT/f'encyclopedia/ingredients/{i}.md').read_text(encoding='utf-8'), 'run tools/build_encyclopedia.py')
    def test_look_up(self):
        for name, title in (('daslook', 'wild garlic'), ('Pesto', 'pesto'), ('Homemade Baharat', 'Homemade Baharat'), ('ethiopian', 'Ethiopian cuisine'), ('poaching', 'simmer')): self.assertEqual(E.look_up(name).split('\n')[0], f'# {title}')
        self.assertIsNone(E.look_up('unobtainium'))
    def test_wild_page_warns(self): self.assertIn('completely sure', E.ingredient('stinging-nettle'))

if __name__ == '__main__': unittest.main()
