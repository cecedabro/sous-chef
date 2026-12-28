"""knowledge/portions.yaml and data/fill/servings.csv: every portion stands in its table, and every number of people in the words of the recipe."""
import csv
import gzip
import importlib.util
import json
import re
import unittest
from pathlib import Path

import yaml

from engine.knowledge import Knowledge
from engine.recipe_text import servings

ROOT = Path(__file__).resolve().parent.parent
P = yaml.safe_load((ROOT/'knowledge/portions.yaml').read_text(encoding='utf-8'))
TABLE = {f['foodId']: {p['portionName']: p['quantity'] for p in f['portions'] if p['unit'] == 'g'} for f in json.loads(gzip.decompress((ROOT/'data/sources/norwegian-food-table/foods.json.gz').read_bytes()))['foods']}
spec = importlib.util.spec_from_file_location('servings_fill', ROOT/'data/fill/servings.py')
fill = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fill)
K = Knowledge()
ROWS = [tuple(r.values()) for r in csv.DictReader(l for l in fill.FILE.read_text(encoding='utf-8').splitlines() if not l.startswith('#'))]
SAYS = {r: s for r, s in K.db.execute('SELECT id, servings FROM recipe')}
TEXT = {r: f for r, f in K.db.execute('SELECT id, file FROM recipe')}


class Dishes(unittest.TestCase):
    def test_every_portion_stands_in_the_table(self):
        for name, d in P['dishes'].items():
            for foods, grams in ((d['foods'], d['grams']), (d.get('foods_to', ()), d.get('to'))):
                for f in foods:
                    self.assertEqual(TABLE[f]['portion'], grams, (name, f))

    def test_a_category_has_one_kind_and_exists(self):
        all_of_them = [c for d in P['dishes'].values() for c in d['categories']] + P['no_portion']
        self.assertEqual(len(all_of_them), len(set(all_of_them)))
        self.assertEqual(set(all_of_them) - {c for c, in K.db.execute('SELECT category FROM recipe')}, set())

    def test_it_says_how_often_a_guess_is_right(self):
        """The dishes that may be guessed are the ones that were tested on enough recipes"""
        may = {n for n, d in P['dishes'].items() if d['right'][0] >= 50 and d['right'][1] >= 20}
        self.assertEqual(may, {'soup', 'main-dish', 'salad', 'cake-and-pie'})


class Foods(unittest.TestCase):
    def test_every_portion_has_a_source_that_says_it(self):
        for f in P['foods']:
            states = {s: f[s] for s in ('raw', 'cooked', 'as_sold') if s in f}
            self.assertTrue(states, f['kind'])
            for state, grams in states.items():
                rows, said, weight = f.get('from', {}).get(state, ()), f.get('says', {}).get(state), f.get('weight', {}).get(state)
                self.assertTrue(rows or said in P['sources'] or weight, (f['kind'], state))
                for row in rows:
                    code, name = row.split(': ')
                    self.assertAlmostEqual(TABLE[code][name], grams, delta=.05 * grams, msg=(f['kind'], row))
                if weight:
                    i, unit = weight.split(', ')
                    self.assertEqual([p[1] for p in K.portions(i) if p[0] == unit], [grams])

    def test_ingredients_and_groups_exist(self):
        for f in P['foods']:
            self.assertEqual(set(f.get('for', ())) | set(f.get('not', ())), (set(f.get('for', ())) | set(f.get('not', ()))) & set(K.names), f['kind'])
            self.assertLessEqual(set(f.get('groups', ())), set(K.group.values()))

    def test_a_dried_herb_is_a_gram_and_not_a_plate(self):
        def kind(i):
            family = set(K.family(i))
            return next((f for f in P['foods'] if not family & set(f.get('not', ())) and (family & set(f.get('for', ())) or K.group[i] in f.get('groups', ()))), None)
        self.assertEqual(kind('thyme')['as_sold'], 1)
        self.assertEqual(kind('spinach')['raw'], 150)
        self.assertEqual(kind('spaghetti')['raw'], 75)
        self.assertEqual(kind('sesame-seed')['kind'], 'small seeds')
        for i in ('dried-mushroom', 'seaweed', 'flour', 'stock-cube', 'lemon-zest'):
            self.assertIsNone(kind(i), i)


class Servings(unittest.TestCase):
    def test_it_is_what_the_script_makes(self): self.assertEqual(ROWS, fill.rows(), 'run .venv/bin/python data/fill/servings.py')

    def test_the_words_stand_in_the_recipe(self):
        for recipe, kind, number, thing, says, where in ROWS:
            self.assertIn(kind, ('people', 'pieces'))
            self.assertGreater(int(number), 0)
            if where == 'servings':
                self.assertIn(says, SAYS[recipe], recipe)
            elif where == 'text':
                text = next(p for p in (ROOT/TEXT[recipe], ROOT/'catalogue'/TEXT[recipe]) if p.exists()).read_text(encoding='utf-8')
                self.assertIn(says, re.sub(r'\s+', ' ', text), recipe)
            else:
                self.assertEqual(where, 'page')

    def test_only_where_the_app_reads_nothing(self):
        self.assertEqual([r[0] for r in ROWS if servings(SAYS[r[0]])], [])

    def test_examples(self):
        for says, want in {'12 muffins': ('pieces', 12, 'muffins'), '3 dozen': ('pieces', 36, 'pieces'), '8 ea. 4-inch pancakes': ('pieces', 8, 'pancakes'), '4 or 5': ('people', 4, ''), '6 mensen of meer': ('people', 6, ''),
                           '16 ounces (5 servings)': ('people', 5, ''), '2 loaves': None, '4 cups': None, 'Varies': None, '1 or more': None, '1 kg': None, "2 pizza's": None, '4?': None}.items():
            self.assertEqual(fill.read(says), want, says)


if __name__ == '__main__':
    unittest.main()
