"""The soups of the Boston Cooking-School Cook Book: in the words of the book, marked as old, found as soup, and nothing doubtful."""
import json
import re
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.logic.kitchen import Kitchen
from app.web import create
from engine.recipe_text import is_soup

ROOT = Path(__file__).resolve().parent.parent
INDEX = [json.loads(line) for line in (ROOT/'catalogue/boston/index.jsonl').read_text(encoding='utf-8').splitlines()]
words = lambda t: re.findall(r'[\w½¼¾⅓⅔]+', t.lower())
BOOK = set(words((ROOT/'catalogue/books/the-boston-cooking-school-cook-book.txt').read_text(encoding='utf-8').replace('_', ' ')))


class Boston(unittest.TestCase):
    def text(self, r): return (ROOT/'catalogue'/r['file']).read_text(encoding='utf-8')

    def test_every_one_says_the_book_and_its_year(self):
        for r in INDEX:
            self.assertIn('From an old book: *The Boston Cooking-School Cook Book* by Fannie Merritt Farmer, first printed in 1896', self.text(r), r['file'])

    def test_the_words_are_those_of_the_book(self):
        for r in INDEX:
            body = self.text(r).split('## Ingredients', 1)[1]
            ours = set(words(body.replace('*', ' '))) - {'procedure', 'notes', 'from', 's', 'book', '1'}
            self.assertEqual(ours - BOOK, set(), r['file'])

    def test_every_one_is_a_soup(self):
        for r in INDEX:
            self.assertTrue(is_soup(r['category'], r['title']), r['title'])

    def test_the_named_ones_are_found(self):
        web = TestClient(create(Kitchen(':memory:')), base_url='http://localhost')
        for asked, name in (('scotch broth', 'scotch-broth'), ('mulligatawny soep', 'mulligatawny-soup')):
            self.assertIn(f'href="/recipe/boston/{name}', web.get('/cook', params={'q': asked}).text, asked)

    def test_the_stock_of_the_book_can_be_read(self):
        web = TestClient(create(Kitchen(':memory:')), base_url='http://localhost')
        page = web.get('/recipe/boston/mulligatawny-soup').text
        self.assertIn('href="/read/catalogue/boston/mulligatawny-soup.md"', page)
        self.assertIn('knuckle of veal', web.get('/read/catalogue/boston/mulligatawny-soup.md').text)

    def test_complete_enough_to_be_found(self):
        self.assertEqual([r['title'] for r in INDEX if r['quality'] == 'C'], [])      # the search leaves those out

    def test_no_raw_meat_is_washed(self):
        for r in INDEX:
            self.assertIsNone(re.search(r'(?i)\bwash[^.;]*\b(?:meat|beef|veal|mutton|ox-tail|fowl|chicken)\b|\box-tail[^.]*\bwash', self.text(r)), r['file'])

    def test_no_barely_cooked_egg_and_no_bitter_almonds(self):
        for r in INDEX:
            said = self.text(r).lower()
            self.assertIsNone(re.search(r'yolks? (?:of )?\d? ?eggs?\b|whites? \d eggs|bitter almond', said), r['file'])


if __name__ == '__main__':
    unittest.main()
