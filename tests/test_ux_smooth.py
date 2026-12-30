"""From page to page: the back button, and what makes the changes quick. The moving itself is only in a browser."""
import re
import unittest

from app.logic.kitchen import Kitchen
from app.web import create
from fastapi.testclient import TestClient


class Smooth(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.k = Kitchen(':memory:')
        for i in ('salmon', 'leek', 'potato', 'butter'):
            cls.k.put(i)
        cls.web = TestClient(create(cls.k), base_url='http://localhost', headers={'origin': 'http://localhost'})
        cls.recipe = re.search(r'href="(/recipe/[^"?]+)"', cls.web.get('/cook').text)[1]

    def back(self, url):
        """Where the back button in the bar goes without the script, or None"""
        bar = re.search(r'<header class="bar-top">.*?</header>', self.web.get(url).text, re.S)[0]
        found = re.findall(r'<a class="back" href="([^"]+)" data-back>', bar)
        self.assertLessEqual(len(found), 1, url)
        return found[0] if found else None

    def test_no_back_button_on_a_main_page(self):
        for url in ('/', '/?in=fridge', '/cook', '/cook?minutes=30&q=leek', '/shopping', '/learn', '/learn?q=', '/week', '/me'):
            self.assertIsNone(self.back(url), url)

    def test_every_other_page_has_one_to_the_main_page_above_it(self):
        for url, up in ((self.recipe, '/cook'), (self.recipe + '?x=2', '/cook'), ('/surprise/salmon', '/cook'), ('/exact/' + next(iter(self.exact())), '/cook'), ('/learn?kind=mixes', '/learn'), ('/learn?q=iron', '/learn'),
                        ('/learn/ingredients/salmon', '/learn'), ('/learn/nutrients/iron', '/learn'), ('/learn/taste', '/learn'), ('/sources', '/learn'), ('/saved', '/cook'), ('/read/docs/decisions.md', '/learn'), ('/elements', '/me'), ('/nothing', '/')):
            self.assertEqual(self.back(url), up, url)

    def exact(self):
        return re.findall(r'href="/exact/([^"]+)"', self.web.get('/cook').text)

    def test_pages_are_small_on_the_line_and_never_old(self):
        r = self.web.get('/', headers={'accept-encoding': 'gzip'})
        self.assertEqual(r.headers['content-encoding'], 'gzip')
        self.assertEqual(r.headers['cache-control'], 'private, no-cache')

    def test_the_browser_keeps_the_look_until_it_changes(self):
        page = self.web.get('/').text
        for f in ('app.css', 'app.js'):
            url = re.search(rf'"(/static/{re.escape(f)}\?v=[^"]+)"', page)[1]
            self.assertIn('immutable', self.web.get(url).headers['cache-control'])
            self.assertEqual(self.web.get(f'/static/{f}').headers['cache-control'], 'no-cache')
            self.assertEqual(self.web.get(f'/static/{f}?v=old').headers['cache-control'], 'no-cache')

    def test_a_page_never_keeps_loading_itself(self):
        """Coming back to an old page goes through alone(), which opens the same address once at most. The rest needs a tap"""
        js = self.web.get('/static/app.js').text
        self.assertEqual(js.count('location.href = '), 4, 'a new place that opens a page: without a tap it must go through alone()')
        self.assertNotRegex(js, r'location\.(reload|assign|replace)\(')
        self.assertIn("changes()) visit(location.href, {alone: true})", js)
        self.assertRegex(js, r"function alone\(url\) \{ try \{ .*if \(been\.includes\(url\)\) throw 0;")


if __name__ == '__main__':
    unittest.main()
