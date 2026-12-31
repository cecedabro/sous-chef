"""data/fill/storage.csv: which foods have a use-by date, and no days of the Voedingscentrum in the repo"""
import csv
import importlib.util
import unittest
from pathlib import Path

from engine.matching import load_list

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('storage', ROOT/'data/fill/storage.py')
storage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(storage)


class StorageTest(unittest.TestCase):
    rows = {r['ingredient']: r for r in csv.DictReader((ROOT/'data/fill/storage.csv').open(encoding='utf-8'))}

    def test_raw_meat_and_fish_have_a_use_by_date(self):
        for i in ('beef', 'ground-beef', 'chicken-breast', 'salmon', 'mussel', 'mixed-minced-meat'):
            self.assertEqual(self.rows[i]['use_by'], 'yes', i)

    def test_a_whole_vegetable_has_none(self):
        for i in ('onion', 'carrot', 'pumpkin', 'cauliflower'):
            self.assertEqual(self.rows[i]['use_by'], '', i)

    def test_every_ingredient_exists_and_no_days_are_in_git(self):
        self.assertLessEqual(set(self.rows), {i[0] for i in load_list()[0]})
        self.assertEqual(list(next(iter(self.rows.values()))), ['ingredient', 'use_by', 'products'])

    def test_of_a_range_the_shortest(self):
        self.assertEqual(storage.days('3-7 dagen'), 3)
        self.assertEqual(storage.days('9 maanden tot 1 jaar'), 270)
        self.assertEqual(storage.days('1 week'), 7)
        self.assertIsNone(storage.days('minder geschikt voor'))
        self.assertIsNone(storage.days('Onbepaalde tijd'))


if __name__ == '__main__':
    unittest.main()
