"""One stylesheet, and one page that shows every element. This keeps both true while several people work on the look."""
import re
import unittest
from pathlib import Path

from app.logic.kitchen import Kitchen
from app.web import create
from fastapi.testclient import TestClient

APP = Path(__file__).resolve().parent.parent/'app'
CSS = re.sub(r'/\*.*?\*/', '', (APP/'static/app.css').read_text(encoding='utf-8'), flags=re.S)
ELEMENTS = CSS[CSS.index('* {'):]                                              # after part 1, the settings
STYLED = {c for rule in re.findall(r'([^{}]+)\{', CSS) for c in re.findall(r'\.([a-z][\w-]*)', rule)}
SET_BY_JS = {'has-timers'}                                                   # on <body>, when a timer runs
NO_STYLE = {'on', 'idea', 'have', 'free', 'maybe', 'unsure', 'fridge'}                                  # names without a look of their own, or only sometimes there


def classes(html):
    return {c for some in re.findall(r'class="([^"]*)"', html) for c in some.split()}


class OneLook(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        kitchen = Kitchen(':memory:')
        for i in ('salmon', 'leek', 'potato', 'butter', 'rice', 'egg', 'onion', 'lemon'):
            kitchen.put(i)
        cls.web = TestClient(create(kitchen), base_url='http://localhost', headers={'origin': 'http://localhost'})
        cls.page = cls.web.get('/elements')

    def test_every_element_is_on_the_page(self):
        self.assertEqual(self.page.status_code, 200)
        missing = STYLED - classes(self.page.text) - SET_BY_JS
        self.assertFalse(missing, 'In app.css but not on /elements. Add them to app/templates/elements.html, or take them out of app.css')

    def test_every_building_block_is_on_the_page(self):
        blocks = set(re.findall(r'\{% macro (\w+)', (APP/'templates/parts.html').read_text(encoding='utf-8')))
        used = (APP/'templates/elements.html').read_text(encoding='utf-8')
        self.assertFalse({b for b in blocks if not re.search(rf'(?:\{{\{{ |call ){b}\(', used)}, 'In parts.html but not on /elements')

    def test_pages_use_only_what_the_stylesheet_knows(self):
        recipe = re.search(r'href="(/recipe/[^"?]+)"', self.web.get('/cook').text)[1]
        for url in ('/', '/cook', recipe, '/shopping', '/learn', '/learn/ingredients/salmon', '/learn/nutrients/iron', '/learn/cuisines/thai', '/learn?kind=mixes', '/learn/find?sort=iron', '/week', '/me', '/sources', '/surprise/salmon'):
            page = self.web.get(url)
            self.assertEqual(page.status_code, 200, url)
            self.assertFalse(classes(page.text) - STYLED - NO_STYLE, url)

    def test_no_style_outside_the_stylesheet(self):
        self.assertEqual([f.name for f in (APP/'static').glob('*.css')], ['app.css'])
        for f in (APP/'templates').glob('*.html'):
            text = f.read_text(encoding='utf-8')
            self.assertNotIn('<style', text, f.name)
            self.assertFalse(re.findall(r'style="(?!--)[^"]*"', text), f'{f.name}: give it a class in app.css. Only a number for the stylesheet may stand here, like --share')
        self.assertFalse(re.findall(r'\.style\.(?!height)\w+', (APP/'static/app.js').read_text(encoding='utf-8')))

    def test_colours_and_sizes_only_in_the_settings(self):
        self.assertFalse(re.findall(r':[^;{}]*#[0-9a-fA-F]{3,8}\b|\b(?:rgb|hsl)a?\(', ELEMENTS), 'Give the colour a name in part 1 of app.css')
        self.assertFalse(re.findall(r'(?:font-size|border-radius): ?\d+px', ELEMENTS), 'Use --t-... or --r-... from part 1 of app.css')
        named, used = set(re.findall(r'(--[\w-]+):', CSS)), set(re.findall(r'var\((--[\w-]+)', CSS))
        self.assertFalse(used - named - {'--share', '--show', '--at', '--warm'}, 'A setting that does not exist')


if __name__ == '__main__':
    unittest.main()
