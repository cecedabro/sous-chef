"""A made-up picture of a leaf can make somebody pick the wrong plant. So wild plants never get one."""
import importlib.util
import sqlite3
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('pictures', ROOT/'art/pictures.py')
pictures = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pictures)


class Wild(unittest.TestCase):
    def test_never_in_the_app(self):
        never = pictures.no_picture()
        self.assertLessEqual({'wild-garlic', 'elderberry', 'sorrel', 'bilberry'}, never)
        self.assertEqual([f.name for f in (ROOT/'app/static/art').glob('*/*.webp') if f.stem in never], [])

    def test_never_asked_for(self):
        self.assertFalse(pictures.no_picture() & set(pictures.descriptions()))


class Dishes(unittest.TestCase):
    def test_each_painting_is_of_a_recipe(self):
        """A recipe that got another name would lose its painting without a word"""
        from app.pictures import Pictures
        have = Pictures()
        db = sqlite3.connect(f'file:{ROOT/"data/knowledge.db"}?mode=ro', uri=True)
        self.assertEqual(have.dishes - {i for i, in db.execute('SELECT id FROM recipe')}, set())
        self.assertEqual(have.dish('f/falafel'), '/static/art/dishes/f--falafel.webp')
        self.assertTrue((ROOT/'app'/have.dish('f/falafel')[1:]).exists())
        self.assertIsNone(have.dish('no/such-dish'))


if __name__ == '__main__':
    unittest.main()
