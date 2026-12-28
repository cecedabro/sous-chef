"""The start page, an invite, what a guest sees, and the account on Me. Only made-up people."""
import re
import tempfile
import unittest
from html import unescape
from pathlib import Path

from app import owner, web
from fastapi.testclient import TestClient
from tests.test_elements import NO_STYLE, STYLED, classes

SECRET, LINE = 'a long made-up sentence', 'we do not know your allergies'


class Pages(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        owner.make('olga', SECRET, Path(cls.folder.name))
        app = web.create(private=Path(cls.folder.name))
        cls.olga, cls.anna, cls.guest = (TestClient(app, base_url='http://localhost', headers={'origin': 'http://localhost'}) for _ in range(3))
        cls.olga.post('/sign-in', data=dict(name='olga', password=SECRET))
        cls.made = cls.olga.post('/invites', data=dict(people=3, days=7, note='for the test'))
        cls.token = re.search(r'/join#([\w-]+)', cls.made.text)[1]
        cls.anna.post('/join', data=dict(token=cls.token, name='anna', password=SECRET))

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def get(self, who, url):
        r = who.get(url)
        self.assertEqual(r.status_code, 200, url)
        return unescape(r.text)

    def test_only_known_classes_and_no_script_in_a_page(self):
        for who, url in ((self.guest, '/start'), (self.guest, '/join'), (self.guest, '/cook'), (self.olga, '/me'), (self.anna, '/me'), (self.anna, '/welcome')):
            page = self.get(who, url)
            self.assertFalse(classes(page) - STYLED - NO_STYLE, url)
            self.assertFalse(re.findall(r'<script(?![^>]*src=)', page), url)
        self.assertFalse(classes(self.made.text) - STYLED - NO_STYLE)

    def test_a_guest_reads_everywhere_that_we_know_no_allergies(self):
        for url in ('/cook', '/cook?cuisine=italian', '/learn', '/learn/ingredients/leek', '/learn/find', '/sources'):
            self.assertIn(LINE, self.get(self.guest, url), url)
        self.assertNotIn(LINE, self.get(self.anna, '/cook'))

    def test_a_guest_sees_dishes_and_only_what_is_open(self):
        page = self.get(self.guest, '/cook')
        self.assertIn('/recipe/', page)
        self.assertNotIn('Your kitchen is empty', page)
        self.assertNotIn('Missing', page)
        tabs = re.search(r'<nav class="tabs".*?</nav>', page, re.S)[0]
        self.assertEqual(re.findall(r'href="([^"]+)"', tabs), ['/cook', '/learn'])
        recipe = self.get(self.guest, re.search(r'href="(/recipe/[^"?]+)', page)[1])
        self.assertNotIn('class="missing"', recipe)

    def test_the_start_page_brings_you_back_only_to_an_open_page(self):
        self.assertIn('class="way" href="/recipe/x"', self.get(self.guest, '/start?back=/recipe/x'))
        for back in ('/week', '//evil.example', 'https://evil.example', 'javascript:alert(1)', '/'):
            self.assertIn('class="way" href="/cook"', self.get(self.guest, '/start?back=' + back), back)

    def test_a_mistake_is_an_alert_and_never_repeats_the_password(self):
        r = self.guest.post('/sign-in', data=dict(name='anna', password='wrong but secret'))
        self.assertEqual(r.status_code, 401)
        self.assertIn('role="alert"', r.text)
        self.assertNotIn('wrong but secret', r.text)
        r = self.guest.post('/join', data=dict(token=self.token, name='anna', password=SECRET))
        self.assertIn('role="alert"', r.text)
        self.assertNotIn(SECRET, r.text)

    def test_only_the_owner_sees_invites_and_people(self):
        page = self.get(self.olga, '/me')
        for words in ('for the test', 'Remove anna?', 'action="/invites"'):
            self.assertIn(words, page)
        self.assertNotIn('action="/account/delete"', page)
        page = self.get(self.anna, '/me')
        for words in ('for the test', 'olga', '/invites', '/members', '/elements'):
            self.assertNotIn(words, page)
        self.assertIn('action="/account/delete"', page)

    def test_joining_says_who_can_see_what(self):
        self.assertIn('the owner of this server can technically open the files', self.get(self.guest, '/join'))

    def test_the_start_page_says_why(self):
        for why, words in (('save', 'To save this, sign in'), ('open', 'for people with a kitchen'), ('evil', 'Cook with what you have')):
            self.assertIn(words, self.get(self.guest, f'/start?back=/cook&why={why}'))

    def test_the_link_goes_the_plain_way(self):
        """The script would ask for the answer twice, and the link is shown only once"""
        self.assertRegex(self.get(self.olga, '/me'), r'<form method="post" action="/invites"[^>]*data-plain')
        self.assertIn(self.token, self.made.text)


if __name__ == '__main__':
    unittest.main()
