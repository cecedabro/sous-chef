"""What we show of a source is allowed: open text names its writers and licence, and of the rest nothing is copied."""
import html
import re
import unittest
from pathlib import Path

import yaml
from fastapi.testclient import TestClient

from app.logic.kitchen import Kitchen
from app.web import create

ROOT = Path(__file__).resolve().parent.parent
HOME = Path.home()/'sous-chef-sources'                  # our own copies; only on one Mac
CARDS = {f.parent.name: yaml.safe_load(f.read_text(encoding='utf-8')) for f in sorted((ROOT/'data/sources').glob('*/source.yaml'))}
OPEN = re.compile(r'CC BY|CC0|Licence Ouverte|Open Government|Apache|ODbL|Re-use allowed|Free to use|Unlicense')
BY_SA = 'https://creativecommons.org/licenses/by-sa/4.0/'
words = lambda text: re.findall(r'[a-zà-ÿ0-9]+', text.lower())


def said(x, key=''):
    """Every text of ours in a file, without the names and addresses of the sources"""
    if isinstance(x, dict):
        return [t for k, v in x.items() if k not in ('sources', 'title', 'url', 'source') for t in said(v, k)]
    return [t for v in x for t in said(v, key)] if isinstance(x, list) else [str(x)]


class Licences(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.web = TestClient(create(Kitchen(':memory:')), base_url='http://localhost')

    def page(self, url):
        got = self.web.get(url)
        self.assertEqual(got.status_code, 200, url)
        return got.text

    def test_every_card_links_to_its_licence(self):
        page = self.page('/sources')
        for name, c in CARDS.items():
            self.assertTrue(c['licence_url'].startswith('https://'), name)
            self.assertIn(c['licence_url'], html.unescape(page), name)

    def test_the_list_has_every_source(self):
        text = (ROOT/'data/sources/README.md').read_text(encoding='utf-8')
        self.assertEqual([n for n in CARDS if f']({n}/source.yaml)' not in text], [])

    def test_not_open_is_not_in_git(self):
        for name, c in CARDS.items():
            if not OPEN.search(c['licence']):
                self.assertEqual((c.get('copy'), c['files']), ('not in git', {}), name)

    def test_copied_text_names_its_page_and_licence(self):
        for url, origin in (('/learn/cuisines/georgian', 'en.wikipedia.org/wiki/Georgian_cuisine'), ('/learn/methods/simmer', 'en.wikibooks.org/wiki/Cookbook:Simmering'),
                            ('/read/catalogue/mixes/berbere.md', 'en.wikipedia.org/wiki/Berbere'), ('/recipe/nl/erwtensoep', 'nl.wikibooks.org/wiki/Kookboek/Erwtensoep'), ('/learn/ingredients/garlic', 'en.wikibooks.org/wiki/Cookbook:Garlic')):
            page = self.page(url)
            self.assertIn(origin, page, url)
            self.assertIn(BY_SA, page, url)

    def test_an_article_from_more_pages_names_them_all(self):
        page = self.page('/read/catalogue/cuisines/indian.md')
        for name in ('Indian_cuisine', 'Punjabi_cuisine', 'Bengali_cuisine'):
            self.assertIn(f'https://en.wikipedia.org/wiki/{name}"', page)

    def test_every_cuisine_and_method_with_copied_text(self):
        for kind in ('cuisines', 'methods', 'mixes'):
            names = set(re.findall(rf'/learn/{kind}/([\w-]+)"', self.page(f'/learn?kind={kind}')))
            self.assertGreater(len(names), 10, kind)
            for name in names:
                page = self.page(f'/learn/{kind}/{name}')
                self.assertTrue('Read the whole article' not in page or BY_SA in page, f'{kind} {name}')

    def test_no_sentence_is_copied_from_a_source_that_is_not_open(self):
        """Eight words in a row. Only the web pages; the reports in pdf were compared by hand on 2026-12-28"""
        ours = {f: said(yaml.safe_load((ROOT/f).read_text(encoding='utf-8'))) for f in ('safety/rules.yaml', 'knowledge/guidelines.yaml', 'knowledge/weekly-goals.yaml', 'knowledge/allergen-checks.yaml', 'knowledge/portions.yaml')}
        for file in HOME.glob('*/*.html'):
            w = words(html.unescape(re.sub(r'<[^>]+>', ' ', file.read_text(encoding='utf-8', errors='ignore'))))
            theirs = {tuple(w[i:i + 8]) for i in range(len(w) - 7)}
            for f, texts in ours.items():
                for t in texts:
                    v = words(t)
                    self.assertFalse(theirs & {tuple(v[i:i + 8]) for i in range(len(v) - 7)}, f'{f}: "{t[:80]}" is in {file.name}')


if __name__ == '__main__':
    unittest.main()
