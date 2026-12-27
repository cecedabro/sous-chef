"""A made-up picture of a leaf can make somebody pick the wrong plant. So wild plants never get one."""
import importlib.util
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


if __name__ == '__main__':
    unittest.main()
