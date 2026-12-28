"""data/fill/weights.csv: what a cup, a piece or a slice weighs. The choices are in data/fill/weights.py."""
import csv
import importlib.util
import unittest
from pathlib import Path

from engine.knowledge import Knowledge
from pipeline.tables import PREFIX

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('weights', ROOT/'data/fill/weights.py')
weights = importlib.util.module_from_spec(spec)
spec.loader.exec_module(weights)
K = Knowledge()
ROWS = [tuple(r.values()) for r in csv.DictReader(l for l in weights.FILE.read_text(encoding='utf-8').splitlines() if not l.startswith('#'))]
GRAMS = {r[:2]: float(r[2]) for r in ROWS}


class Weights(unittest.TestCase):
    def test_it_is_what_the_script_reads_in_the_tables(self): self.assertEqual(ROWS, weights.rows(), 'run .venv/bin/python data/fill/weights.py')
    def test_one_weight_per_unit(self): self.assertEqual(len(ROWS), len(GRAMS))

    def test_every_food_and_ingredient_exists(self):
        for i, unit, grams, table, code, row, match in ROWS:
            self.assertIn(i, K.names)
            self.assertEqual(K.db.execute('SELECT source_id FROM nutrition_food WHERE code = ?', (PREFIX[table] + code,)).fetchone(), (table,), i)

    def test_units_have_one_way_of_writing(self):
        for i, unit, *_ in ROWS:
            self.assertRegex(unit, r'^(decilitre( (chopped|sliced|cooked))?|piece( (small|medium|large|top sirloin|tenderloin))?|slice( cooked)?|can( (small|drained))|package|leaf|fillet|stick|cube|head|sprig)$', i)

    def test_a_piece_is_never_of_another_food(self):
        self.assertEqual([r[:2] for r in ROWS if r[6] == 'close' and not r[1].startswith('decilitre')], [])

    def test_a_decilitre_can_be_right(self):
        """Nothing in a kitchen is twice as heavy as water, or lighter than a loose herb"""
        for (i, unit), grams in GRAMS.items():
            if unit.startswith('decilitre'):
                self.assertTrue(10 < grams < 160, (i, grams))

    def test_read_in_the_original(self):
        self.assertEqual(GRAMS['zucchini', 'piece'], 285)                    # Norway, 06.085
        self.assertEqual(GRAMS['bacon', 'slice'], 28)                        # America, 168277: "1 slice raw"
        self.assertEqual(GRAMS['bacon', 'slice cooked'], 8.1)                # America, 167914: fried it weighs less than a third
        self.assertEqual(GRAMS['butter', 'stick'], 113)                      # America, 173430
        self.assertEqual(GRAMS['basil', 'leaf'], .5)                         # America, 172232: "5 leaves", 2.5 g
        self.assertAlmostEqual(GRAMS['self-rising-flour', 'decilitre'] * 2.366, 125, delta=.2)          # America, 168895: a cup is 125 g


if __name__ == '__main__':
    unittest.main()
