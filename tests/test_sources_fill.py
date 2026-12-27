"""data/fill/fill.csv: which food in another table fills an empty place in a nutrition profile. The rules are in data/fill/fill.py."""
import csv
import importlib.util
import unittest
from pathlib import Path

from engine.knowledge import Knowledge
from pipeline.tables import PREFIX

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('fill', ROOT/'data/fill/fill.py')
fill = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fill)
K = Knowledge()
ROWS = [tuple(r.values()) for r in csv.DictReader(l for l in fill.FILE.read_text(encoding='utf-8').splitlines() if not l.startswith('#'))]
WHERE = {r[:3]: (PREFIX[r[3]] + r[4], r[5]) for r in ROWS}


def amount(ingredient, state, nutrient):
    code = WHERE[ingredient, state, nutrient][0]
    return K.db.execute('SELECT amount FROM nutrition_value WHERE code = ? AND nutrient = ?', (code, nutrient)).fetchone()[0]


class TheFile(unittest.TestCase):
    def test_it_is_what_the_script_makes(self):
        self.assertEqual(ROWS, fill.rows(K)[0], 'a table or a link changed: run .venv/bin/python data/fill/fill.py and look at the difference')

    def test_one_row_per_empty_place(self): self.assertEqual(len(ROWS), len(WHERE))

    def test_every_number_exists_in_that_table(self):
        for i, state, n, table, code, match in ROWS:
            got = K.db.execute('SELECT source_id FROM nutrition_value JOIN nutrition_food USING (code) WHERE code = ? AND nutrient = ?', (PREFIX[table] + code, n)).fetchone()
            self.assertEqual(got, (table,), (i, n, code))
            self.assertIn(match, ('same', 'close'))

    def test_energy_and_its_parts_are_never_filled(self):
        self.assertFalse({r[2] for r in ROWS} & {'energy-kcal', 'energy-kj', 'protein', 'fat', 'carbohydrate', 'water'})


class Read(unittest.TestCase):
    """Read in the original tables on 27 December 2026"""
    def test_folate_in_a_raw_onion(self):                    # Norway 30, Switzerland 29.6, Sweden 20.4, Germany 15, Britain 11 microgram
        self.assertEqual((WHERE['onion', 'raw', 'folate'][0], amount('onion', 'raw', 'folate')), ('no:06.042', 30))

    def test_self_raising_flour(self): self.assertEqual((amount('self-rising-flour', 'as-sold', 'calcium'), amount('self-rising-flour', 'as-sold', 'iron')), (280, 1.74))

    def test_no_potassium_in_cream_is_not_believed(self):    # Norway says 0, Sweden 100, Britain 86
        self.assertEqual(amount('heavy-cream', 'as-sold', 'potassium'), 86)

    def test_an_empty_place_in_the_british_table_is_not_zero(self):       # folate 0 in saffron; America found 93
        self.assertEqual(amount('saffron', 'as-sold', 'folate'), 93)


class TheRules(unittest.TestCase):
    def of(self, *some, expected=False):
        return (fill.choose([(t, t, 'same', a, note) for t, a, note in some], 100, expected) or [None])[0]

    def test_the_first_table_that_the_others_agree_with(self):
        self.assertEqual(self.of(('ciqual', 20, None), ('cofid', 25, None)), 'ciqual')
        self.assertEqual(self.of(('ciqual', 90, None), ('cofid', 20, None), ('swiss-food-table', 25, None)), 'cofid')

    def test_two_that_disagree_is_not_known(self): self.assertIsNone(self.of(('ciqual', 90, None), ('cofid', 20, None)))
    def test_a_lone_zero_is_not_known(self): self.assertIsNone(self.of(('ciqual', 0, None)))
    def test_unless_it_is_to_be_expected(self): self.assertEqual(self.of(('ciqual', 0, None), expected=True), 'ciqual')
    def test_a_zero_next_to_a_number(self): self.assertEqual(self.of(('norwegian-food-table', 0, None), ('cofid', 3, None)), 'cofid')
    def test_less_than_a_lot_is_no_answer(self): self.assertIsNone(self.of(('ciqual', 20, 'below')))
    def test_america_last(self):
        self.assertEqual(self.of(('swedish-food-table', 20, None), ('usda-sr-legacy', 21, None)), 'swedish-food-table')
        self.assertEqual(self.of(('usda-sr-legacy', 21, None)), 'usda-sr-legacy')


if __name__ == '__main__':
    unittest.main()
