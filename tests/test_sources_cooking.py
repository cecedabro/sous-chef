"""What stays after cooking: the files are what the script makes, and the choices make sense."""
import csv
import importlib.util
import pathlib
import unittest

from engine.knowledge import Knowledge

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('cooking', ROOT/'data/fill/cooking.py')
fill = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fill)
C, K = fill.COOKING, Knowledge()
LEFT, HEAVY = fill.rows()
AT = {tuple(r[:4]): float(r[4]) for r in LEFT}


def kind(i):
    family = set(K.family(i))
    if family & set(C['already']):
        return None
    return next((k['kind'] for k in C['kinds'] if not family & set(k.get('not', ())) and (family & set(k.get('for', ())) or K.group[i] in k.get('groups', ()))), None)


class Cooking(unittest.TestCase):
    def test_the_files_are_what_the_script_makes(self):
        for name, head, lines in (('cooking.csv', fill.HEAD, LEFT), ('cooking-weight.csv', fill.WEIGHT_HEAD, HEAVY)):
            with open(ROOT/'data/fill'/name, encoding='utf-8') as f:
                next(f)
                self.assertEqual(list(csv.reader(f)), [head, *lines], 'run .venv/bin/python data/fill/cooking.py')

    def test_one_number_per_line_and_a_share(self):
        self.assertEqual(len(AT), len(LEFT))
        for key, left in AT.items():
            self.assertTrue(0 < left <= 1, key)

    def test_never_both_with_and_without_a_difference(self):
        for kind_, method, liquid, nutrient in AT:
            if liquid:
                self.assertNotIn((kind_, method, '', nutrient), AT)

    def test_with_the_water_there_is_never_less(self):
        for (kind_, method, liquid, nutrient), left in AT.items():
            if liquid == 'away' and (kind_, method, 'kept', nutrient) in AT:
                self.assertLessEqual(left, AT[kind_, method, 'kept', nutrient], (kind_, method, nutrient))

    def test_only_nutrients_we_have_and_none_that_we_call_unknown(self):
        nutrients = {k[3] for k in AT} - {'alcohol'}
        self.assertLessEqual(nutrients, set(K.nutrients))
        self.assertFalse(nutrients & set(C['not_known']))
        self.assertLessEqual(set(C['not_known']), set(K.nutrients))

    def test_every_ingredient_exists(self):
        named = [i for k in C['kinds'] for i in (*k.get('for', ()), *k.get('not', ()))] + C['already']
        self.assertEqual([i for i in named if i not in K.group], [])

    def test_the_right_kind(self):
        for i, want in {'spinach': 'leafy vegetable', 'broccoli': 'other vegetable', 'carrot': 'root vegetable', 'salmon': 'oily fish', 'cod': 'lean fish', 'spaghetti': 'pasta',
                        'ground-beef': 'minced meat', 'bacon': 'bacon', 'potato': 'potato', 'egg': 'egg', 'bread': None, 'canned-tomato': None, 'french-fries': None,
                        'dried-shiitake': None, 'canned-tuna': None, 'smoked-salmon': None}.items():
            self.assertEqual(kind(i), want, i)


if __name__ == '__main__':
    unittest.main()
