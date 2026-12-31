"""data/fill/storage.csv: how long a food keeps, each number with the words it comes from, and which foods have a use-by date"""
import csv
import unittest
from pathlib import Path

from engine.knowledge import DB, Knowledge
from engine.matching import load_list

ROOT = Path(__file__).resolve().parent.parent
ROWS = list(csv.DictReader((ROOT/'data/fill/storage.csv').open(encoding='utf-8')))


class StorageTest(unittest.TestCase):
    def test_raw_meat_and_fish_have_a_use_by_date_and_never_days(self):
        use_by = {r['ingredient'] for r in ROWS if r['use_by']}
        self.assertLessEqual({'beef', 'ground-beef', 'chicken-breast', 'salmon', 'mussel', 'mixed-minced-meat', 'cod', 'duck'}, use_by)
        self.assertFalse(use_by & {r['ingredient'] for r in ROWS if r['days']})
        self.assertNotIn('canned-tuna', use_by)

    def test_every_number_has_its_words_and_page(self):
        self.assertLessEqual({r['ingredient'] for r in ROWS}, {i[0] for i in load_list()[0]})
        for r in ROWS:
            if r['days']:
                self.assertGreater(int(r['days']), 0, r)
                self.assertIn(r['place'], ('fridge', 'freezer', 'cupboard'), r)
                self.assertTrue(r['words'] and r['url'].startswith('https://en.wikibooks.org/'), r)

    @unittest.skipUnless(DB.exists(), 'no database')
    def test_the_words_stand_in_the_text(self):
        k = Knowledge()
        for r in ROWS:
            if r['words']:
                self.assertIn(r['words'], k.guides(r['ingredient'])['choose-and-keep'][0], r)


if __name__ == '__main__':
    unittest.main()
