"""Accounts: one person never sees or changes the kitchen of another. Only made-up people and kitchens."""
import asyncio
import base64
import concurrent.futures as cf
import datetime as dt
import gc
import hashlib
import json
import os
import random
import re
import sqlite3
import struct
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

import cbor2
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from fastapi.routing import APIRoute
from fastapi.testclient import TestClient

from app import door, owner, web
from app.logic import accounts as acc, passkeys
from app.logic.accounts import GUEST, Accounts, Limit, Passwords, Person, Refused
from app.logic.find import Recent
from app.logic.kitchen import Kitchen
from app.logic.kitchens import Kitchens, Mine, content, serving

URL, SECRET = 'http://localhost', 'a long made-up sentence'
RECIPE = '2/20-minute-beef-stroganoff'


def browser(app, url=URL):
    return TestClient(app, base_url=url, headers={'origin': url}, follow_redirects=False)


class House(unittest.TestCase):
    """An owner and two members, each with another kitchen, and a guest"""
    @classmethod
    def setUpClass(cls):
        cls.folder = tempfile.TemporaryDirectory()
        cls.private = Path(cls.folder.name)
        old = Kitchen(cls.private/'kitchen.db')
        old.put('salmon', place='fridge', date=dt.date.today().isoformat())
        owner.make('Olga', SECRET, cls.private)
        cls.app = web.create(private=cls.private)
        cls.c = cls.app.state.context
        cls.olga = browser(cls.app)
        assert cls.olga.post('/sign-in', data=dict(name='olga', password=SECRET)).status_code == 303
        page = cls.olga.post('/invites', data=dict(people=5, days=7, note='friends')).text
        cls.token = re.search(r'/join#([\w-]+)', page)[1]
        cls.anna, cls.ben, cls.guest = browser(cls.app), browser(cls.app), browser(cls.app)
        for name, who in (('Anna', cls.anna), ('Ben', cls.ben)):
            assert who.post('/join', data=dict(token=cls.token, name=name, password=SECRET + name)).status_code == 303
        cls.people = {'olga': cls.olga, 'anna': cls.anna, 'ben': cls.ben, 'guest': cls.guest}

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def kitchen(self, name):
        id = self.c.accounts.id_of(name)
        return self.c.kitchens.of(Person(id, name, 'member'))


class NeverSomebodyElse(House):
    def fill(self):
        """The same pages show something else for each of them"""
        for name, food, bad, more in (('anna', ('chicken', 'rice', 'leek', 'egg', 'lemon', 'butter'), 'milk', 'annas-secret-soap'), ('ben', ('tofu', 'spaghetti', 'tomato', 'onion', 'garlic', 'basil'), 'fish', 'bens-secret-candles')):
            who, kitchen = self.people[name], self.kitchen(name)
            for i in food:
                kitchen.put(i, place='fridge')                       # no dates: then the searches of these two look most alike
            kitchen.set('allergies', [bad])
            kitchen.want(None, more)
            kitchen.save_recipe(RECIPE if name == 'anna' else 'b/baked-potatoes', f'{more} dish')
            kitchen.save_pick(f'{more[:20]} pick', {'diet': 'vegan'}, food[0])
            kitchen.cooked(RECIPE, f'{more} meal', [(food[0], 200)], [], 1, 2)
            self.assertIn(more, who.get('/shopping').text)

    PAGES = ('/', '/cook', '/cook?q=soup', '/cook?open=quick', '/shopping', '/week', '/saved', '/me', '/learn', '/learn/find', '/learn/ingredients/salmon', '/learn/nutrients/iron', '/learn/cuisines/thai', f'/recipe/{RECIPE}', '/recipe/b/baked-potatoes', '/surprise/salmon', '/suggest?q=sal', '/sources', '/exact/baguette')

    def test_every_page_with_everybody_at_the_same_time(self):
        """What each of them sees in the crowd is, to the letter, what they see alone. This goes through the caches of the search too"""
        self.fill()
        caches, alone = [x for x in gc.get_objects() if isinstance(x, Recent)], {}
        self.assertGreaterEqual(len(caches), 4)
        for name, who in self.people.items():
            for page in self.PAGES:
                for x in caches:                                                # so nothing of an earlier question can be in it
                    x.some.clear()
                r = who.get(page)
                alone[name, page] = r.status_code, r.text
        self.assertEqual({alone[n, '/shopping'][0] for n in ('olga', 'anna', 'ben')}, {200})
        self.assertNotEqual(alone['anna', '/cook'], alone['ben', '/cook'])
        asked = [*alone] * 4
        random.Random(1).shuffle(asked)
        with mock.patch.object(self.app.state.door, 'pages', Limit(10_000, 60)), mock.patch.object(self.app.state.door, 'AT_ONCE', 100), cf.ThreadPoolExecutor(12) as many:
            for (name, page), r in zip(asked, many.map(lambda x: self.people[x[0]].get(x[1]), asked)):
                self.assertEqual((r.status_code, r.text), alone[name, page], f'{name} {page}')
        for name, page in alone:
            for other, secret in (('anna', 'annas-secret'), ('ben', 'bens-secret')):
                if name != other:
                    self.assertNotIn(secret, alone[name, page][1], f'{name} sees {other} on {page}')

    def test_everybody_saves_at_the_same_time(self):
        def one(x):
            name, n = x
            return self.people[name].post('/shopping', data=dict(text=f'{name}-thing-{n}', name=f'{name}-thing-{n}')).status_code
        with cf.ThreadPoolExecutor(12) as many:
            self.assertEqual(set(many.map(one, [(name, n) for n in range(25) for name in ('anna', 'ben', 'olga')])), {303})
        for name in ('anna', 'ben', 'olga'):
            seen = {x['text'] for x in self.kitchen(name).shopping() if '-thing-' in x['text']}
            self.assertEqual(seen, {f'{name}-thing-{n}' for n in range(25)})

    def test_no_button_changes_another_kitchen(self):
        """Anna presses every button there is; the kitchens of the others stay the same to the letter"""
        before = {name: content(self.kitchen(name).db.db) for name in ('olga', 'ben')}
        mine = content(self.kitchen('anna').db.db)
        fields = dict(name='rice', text='rice', recipe=RECIPE, step='0', on='1', x='1', eaten='1', servings='2', meal='1', rating='3', day=dt.date.today().isoformat(), batch='1', level='have', place='fridge', ingredient='rice', id='1', item='1',
                      kind='surprise', dish=RECIPE, never=RECIPE, show='days', sort='name', allergy='milk', people='3', lesson='salt', factor='1', question='x', what='1', invite='1', member=self.c.accounts.id_of('ben'), passkey='1', diet='vegan')
        for route in self.app.routes:
            if isinstance(route, APIRoute) and 'POST' in route.methods and not route.path.startswith(('/account/', '/sign-', '/join')):
                self.anna.post(route.path, data=fields)
        self.assertNotEqual(content(self.kitchen('anna').db.db), mine)
        self.assertEqual({name: content(self.kitchen(name).db.db) for name in before}, before)
        self.assertTrue(self.c.accounts.id_of('ben'))
        self.assertEqual(len(self.c.accounts.invites()), 1)

    def test_nobody_means_an_error_and_never_a_kitchen(self):
        for use in (lambda: Mine().stock(), lambda: Mine().get('allergies')):
            self.assertRaises(LookupError, use)
        with self.assertRaises(AttributeError):
            Mine().last = 1
        with serving(GUEST, self.c.kitchens.of(GUEST)):
            self.assertEqual(Mine().stock(), {})
        self.assertRaises(LookupError, lambda: Mine().stock())

    def test_an_id_is_never_a_path(self):
        for id in ('../kitchen', '', 'x' * 32, '0' * 31):
            self.assertRaises(ValueError, self.c.kitchens.file, id)


class Guests(House):
    def test_a_guest_may_only_open_what_is_on_the_list(self):
        """Every address there is. Is this test red after a new page? Then decide if strangers may see it, in app/door.py and here."""
        fill = lambda path: re.sub(r'\{[^}]*\}', '1', path)
        got = {'GET': set(), 'POST': set()}
        with mock.patch.object(self.app.state.door, 'pages', Limit(10_000, 60)):
            for route in self.app.routes:
                if not isinstance(route, APIRoute):
                    continue
                for method in route.methods - {'HEAD'}:
                    r = self.guest.request(method, fill(route.path), data={'name': 'x', 'token': 'x', 'password': 'x'} if method == 'POST' else None)
                    if not (r.status_code == 401 and r.text == 'For this you need an account.' or r.status_code == 303 and r.headers['location'].startswith('/start') and route.path not in ('/start', '/join/look')):
                        got[method].add(route.path)
        self.assertEqual(got, {'GET': {'/start', '/join', '/cook', '/recipe/{r:path}', '/learn', '/learn/find', '/learn/taste', '/learn/ingredients/{i}', '/learn/nutrients/{n}', '/learn/{kind}/{name}', '/read/{f:path}', '/exact/{name}', '/surprise/{i}', '/suggest', '/sources'},
                               'POST': {'/sign-in', '/join', '/join/look', '/passkeys/ask', '/passkeys/sign-in'}})

    def test_the_kitchen_of_a_guest_is_locked(self):
        kitchen = self.c.kitchens.of(GUEST)
        for save in (lambda: kitchen.set('people', 3), lambda: kitchen.put('salmon'), lambda: kitchen.want(None, 'x'), lambda: kitchen.tick('x', 'x', 3, 1), lambda: kitchen.save_recipe('x', 'x')):
            self.assertRaises(sqlite3.OperationalError, save)
        self.assertEqual((kitchen.stock(), kitchen.shopping(), kitchen.saved()), ({}, [], {}) if isinstance(kitchen.saved(), dict) else ({}, [], []))
        with mock.patch.object(door, 'GUESTS_SEND', ('/shopping',)):       # somebody made a mistake in the list: still nothing is saved
            r = self.guest.post('/shopping', data=dict(text='soap', name='soap'))
            self.assertTrue(r.headers['location'].startswith('/start'), r.status_code)
        self.assertEqual(kitchen.shopping(), [])

    def test_back_to_where_you_were(self):
        r = self.guest.get('/week')
        self.assertEqual(r.headers['location'], '/start?back=%2Fweek&why=open')
        self.assertIn('name="back" value="/week"', self.guest.get(r.headers['location']).text)
        self.assertEqual(browser(self.app).post('/sign-in', data=dict(name='anna', password=SECRET + 'Anna', back='/week')).headers['location'], '/week')
        r = self.guest.post('/save', data=dict(recipe=RECIPE), headers={'referer': f'{URL}/recipe/{RECIPE}'})
        self.assertIn('back=%2Frecipe%2F2%2F20-minute', r.headers['location'])
        self.assertIn('why=save', r.headers['location'])
        self.assertIn(f'href="/recipe/{RECIPE}"', self.guest.get(r.headers['location']).text)
        self.assertEqual([door.for_guests(x) for x in ('/cook?q=leek', '/week', '/', '/start', '//evil.example/cook', 'http://evil.example/cook', '')], ['/cook?q=leek', *['/cook'] * 6])
        r = self.guest.post('/save', data=dict(recipe=RECIPE), headers={'referer': 'http://evil.example/x'})
        self.assertIn('back=%2F&', r.headers['location'])
        who = browser(self.app)
        self.assertEqual(who.post('/sign-in', data=dict(name='anna', password=SECRET + 'Anna', back='//evil.example')).headers['location'], '/')

    def test_too_many_pages(self):
        with mock.patch.object(self.app.state.door, 'pages', Limit(3, 60)):
            self.assertEqual([self.guest.get('/sources').status_code for _ in range(5)], [200, 200, 200, 429, 429])
            self.assertEqual({self.anna.get('/sources').status_code for _ in range(5)}, {200})
        with mock.patch.object(self.app.state.door, 'AT_ONCE', 0):
            self.assertEqual((self.guest.get('/sources').status_code, self.anna.get('/sources').status_code), (503, 200))
        self.assertEqual(self.app.state.door.busy, 0)

    def test_a_link_cannot_put_words_on_the_page(self):
        self.assertNotIn('call this number', self.guest.get('/start?error=call+this+number&name=call+this+number').text)
        self.assertNotIn('call this number', self.guest.get('/join?error=call+this+number&token=call+this+number').text)

    def test_only_the_owner(self):
        for who in (self.anna, self.guest):
            for path in ('/invites', '/invites/drop', '/members/drop', '/ask'):
                self.assertIn(who.post(path, data=dict(people=1, days=1, invite=1, member='x', question='x')).status_code, (303, 401, 403))
        self.assertEqual((self.anna.get('/elements').status_code, self.olga.get('/elements').status_code), (403, 200))
        self.assertEqual(len(self.c.accounts.invites()), 1)
        for work in (lambda me: self.c.accounts.invite(me, 1, 1), lambda me: self.c.accounts.drop_invite(me, 1), lambda me: self.c.accounts.drop_member(me, self.c.accounts.id_of('ben'), 'ben')):
            self.assertRaises(Refused, work, Person(self.c.accounts.id_of('anna'), 'Anna', 'member'))


class RawRequests(House):
    """Straight to the app, without a client that cleans the address or the Host first"""
    def ask(self, path, host='localhost', who=None, method='GET', query='', body=b'', hosts=None, **headers):
        """-> (status, headers, text)"""
        some = [(b'host', h.encode('latin-1')) for h in (hosts or [host])] + [(k.encode(), v.encode('latin-1')) for k, v in headers.items()]
        if who:
            some.append((b'cookie', f"sous-chef={who.cookies['sous-chef']}; __Host-sous-chef={who.cookies['sous-chef']}".encode()))
        if method == 'POST':
            some += [(b'content-length', str(len(body)).encode()), (b'content-type', b'application/x-www-form-urlencoded')]
        out = []
        async def receive(): return {'type': 'http.request', 'body': body, 'more_body': False}
        async def send(message): out.append(message)
        scope = {'type': 'http', 'asgi': {'version': '3.0'}, 'http_version': '1.1', 'method': method, 'scheme': 'http', 'path': path, 'raw_path': path.encode(), 'root_path': '', 'query_string': query.encode(), 'headers': some, 'client': ('10.0.0.9', 1), 'server': ('localhost', 80)}
        asyncio.run(self.app(scope, receive, send))
        return out[0]['status'], {k.decode(): v.decode('latin-1') for k, v in out[0]['headers']}, b''.join(m.get('body', b'') for m in out[1:]).decode()

    def test_a_forged_host_opens_nothing(self):
        bad = ['localhost/cook?', 'localhost/cook#', 'localhost/static/', 'localhost?x=', 'localhost#', 'user@localhost', 'localhost@evil.example', 'localhost:80/cook?', 'localhost:', 'localhost:80x', 'localhost:x', 'localhost:123456', 'localhost ', ' localhost', 'local host', 'localhost\t', 'localhost\n', 'localhost\\cook',
               'localhost,evil.example', 'localhost.', '[localhost]', '[::1]', 'evil.example', '', '\xb2', 'localhost:\xb2']
        for host in bad:
            for path, who in (('/me', None), ('/elements', self.anna), ('/idea/1', self.anna), ('/week', self.olga)):
                self.assertEqual(self.ask(path, host, who)[0], 403, (host, path))
            self.assertEqual(self.ask('/shopping', host, self.anna, 'POST', body=b'name=soap', origin='http://' + host)[0], 403, host)
        self.assertEqual(self.ask('/cook', hosts=['localhost', 'evil.example'])[0], 403)
        self.assertEqual(self.ask('/cook', hosts=['localhost', 'localhost/cook?'])[0], 403)
        for host in ('localhost', 'localhost:8017', 'LOCALHOST', '127.0.0.1:80'):
            self.assertEqual([self.ask('/cook', host)[0], self.ask('/me', host)[0], self.ask('/me', host, self.anna)[0], self.ask('/elements', host, self.anna)[0]], [200, 303, 200, 403], host)

    def test_the_door_and_the_routes_read_the_same_address(self):
        """Also when the Host check would one day let something through"""
        with mock.patch.object(web, 'known_host', lambda request: True):
            for path, who, status in (('/me', None, 303), ('/week', None, 303), ('/elements', self.anna, 403), ('/idea/1', self.anna, 403)):
                for host in ('localhost/cook?', 'localhost/static/x?'):
                    self.assertEqual(self.ask(path, host, who)[0], status, (path, host))
            self.assertNotIn('max-age', self.ask('/cook', 'localhost/static/art/x?')[1]['cache-control'])

    def test_a_file_that_does_not_exist(self):
        for path in ('/static/../me', '/static/nothing.js', '/static/', '/static/../../private/accounts.db', '/static/art/none.jpg', '/static/%2e%2e/me'):
            for who in (None, self.anna):
                status, headers, text = self.ask(path, who=who)
                self.assertEqual((status, text), (404, 'Not here.'), path)
                self.assertNotIn('max-age', headers['cache-control'])

    def test_our_notes_are_for_the_owner(self):
        notes = ('docs/decisions.md', 'docs/use-case.md', 'docs/areas/engine.md', 'docs/./decisions.md', 'docs//decisions.md', 'docs/../docs/decisions.md', 'catalogue/../docs/decisions.md', 'docs/areas/../decisions.md', '/docs/decisions.md', 'knowledge/CLAUDE.md', 'safety/../safety/CLAUDE.md', str(web.HERE.parent/'docs/decisions.md'),
                 *(str(f.relative_to(web.HERE.parent)) for f in (web.HERE.parent/'docs/feedback').glob('*.md')))
        for f in notes:
            for who in (None, self.anna):
                self.assertEqual(self.ask(f'/read/{f}', who=who)[0], 404, f)
        self.assertEqual({self.ask(f'/read/{f}', who=self.olga)[0] for f in ('docs/decisions.md', 'docs/areas/../decisions.md', 'knowledge/CLAUDE.md')}, {200})
        for f in ('docs/01-what-makes-a-great-cook.md', 'docs/06-engine.md', 'docs/../docs/06-engine.md', 'catalogue/safety.md', 'safety/README.md'):
            self.assertEqual({self.ask(f'/read/{f}', who=who)[0] for who in (None, self.anna, self.olga)}, {200}, f)
        self.assertEqual({self.ask(f'/read/{f}', who=self.olga)[0] for f in ('app/web.py', '../../etc/hosts.md', 'docs/\0.md', 'private/x.md')}, {404})

    def test_notes_that_are_open_are_linked(self):
        """The two on the list are there because a page of the app leads to them"""
        pages = ''.join(self.anna.get(x).text for x in ('/sources', '/learn/taste'))
        for f in door.OPEN_NOTES:
            self.assertIn(f'/read/{f}"', pages)

    def test_no_proxy_keeps_a_page(self):
        for path, who in (('/me', self.anna), ('/cook', None), ('/cook', self.anna), ('/me', None), ('/start', None), ('/nothing', self.anna), ('/elements', self.anna), ('/suggest', None)):
            self.assertEqual(self.ask(path, who=who)[1]['cache-control'], 'private, no-cache', path)
        self.assertEqual(self.ask('/shopping', who=self.anna, method='POST', body=b'name=soap', origin='http://localhost')[1]['cache-control'], 'private, no-cache')
        self.assertEqual(self.ask('/static/app.css')[1]['cache-control'], 'no-cache')
        self.assertIn('immutable', self.ask('/static/app.css', query='v=' + self.c.version)[1]['cache-control'])

    def test_broken_headers_are_no_error(self):
        for x in ('http://[x', '\xff', 'null', 'http://localhost.evil.example', 'http://evil.example/localhost', 'http://localhost/', 'ftp://localhost'):
            self.assertEqual(self.ask('/shopping', who=self.anna, method='POST', body=b'name=soap', origin=x)[0], 403, x)
        for x in ('http://[x', '\xff', 'x'):
            status, headers, _ = self.ask('/shopping', method='POST', body=b'name=soap', origin='http://localhost', referer=x)
            self.assertEqual((status, headers['location']), (303, '/start?back=%2F&why=save'))


class ComingIn(House):
    def setUp(self):
        for limit in (*self.c.accounts.wrong.values(), self.c.accounts.joining, self.c.accounts.looking, self.app.state.door.pages, self.app.state.door.keys):
            limit.times.clear()

    def test_the_cookie(self):
        r = browser(self.app).post('/sign-in', data=dict(name='ANNA', password=SECRET + 'Anna'))
        self.assertRegex(r.headers['set-cookie'], r'^sous-chef=[\w-]{43}; HttpOnly; Max-Age=15552000; Path=/; SameSite=lax$')
        with mock.patch.object(web, 'HOSTS', {'kitchen.example'}):
            r = browser(self.app, 'https://kitchen.example').post('/sign-in', data=dict(name='anna', password=SECRET + 'Anna'))
            self.assertRegex(r.headers['set-cookie'], r'^__Host-sous-chef=[\w-]{43}; HttpOnly; Max-Age=15552000; Path=/; SameSite=lax; Secure$')

    def test_wrong_passwords(self):
        who = browser(self.app)
        nobody, wrong = (who.post('/sign-in', data=dict(name=n, password='not this one')) for n in ('nobody', 'anna'))
        self.assertEqual((nobody.status_code, wrong.status_code), (401, 401))
        self.assertTrue(acc.WRONG in nobody.text and acc.WRONG in wrong.text)          # it does not say which names exist
        for _ in range(4):
            who.post('/sign-in', data=dict(name='anna', password='not this one'))
        r = who.post('/sign-in', data=dict(name='anna', password=SECRET + 'Anna'))
        self.assertEqual((r.status_code, acc.WAIT in r.text), (429, True))
        self.assertEqual(who.post('/sign-in', data=dict(name='ben', password=SECRET + 'Ben')).status_code, 303)
        self.assertEqual(self.anna.get('/week').status_code, 200)                     # a stranger cannot lock her out

    def test_sign_out(self):
        one, two = browser(self.app), browser(self.app)
        for who in (one, two):
            who.post('/sign-in', data=dict(name='ben', password=SECRET + 'Ben'))
        kept = dict(one.cookies)
        one.post('/sign-out')
        self.assertEqual((one.get('/week').status_code, two.get('/week').status_code), (303, 200))
        self.assertEqual(browser(self.app).get('/week', cookies=kept).status_code, 303)     # the old cookie is worth nothing
        two.post('/sign-out', data=dict(everywhere='1'))
        self.assertEqual(self.ben.get('/week').status_code, 303)
        self.ben.post('/sign-in', data=dict(name='ben', password=SECRET + 'Ben'))

    def test_another_password_signs_out_the_others(self):
        other = browser(self.app)
        other.post('/sign-in', data=dict(name='ben', password=SECRET + 'Ben'))
        self.assertIn('not%20your', self.ben.post('/account/password', data=dict(old='wrong wrong', new='x' * 12)).headers['location'])
        self.ben.post('/account/password', data=dict(old=SECRET + 'Ben', new='another long one'))
        self.assertEqual((self.ben.get('/week').status_code, other.get('/week').status_code), (200, 303))
        self.ben.post('/account/password', data=dict(old='another long one', new=SECRET + 'Ben'))

    def test_a_device_after_half_a_year(self):
        a = Accounts(':memory:')
        a.make_owner('0' * 32, 'Olga', SECRET)
        token, day = a.sign_in('olga', SECRET), dt.date.today()
        a.today = lambda: day + dt.timedelta(days=179)
        self.assertEqual((a.who(token)[0].name, a.who(token)[1]), ('Olga', False))
        a.today = lambda: day + dt.timedelta(days=179 + 180)                    # it counts from the last visit
        self.assertEqual(a.who(token)[0].name, 'Olga')
        a.today = lambda: day + dt.timedelta(days=179 + 180 + 181)
        self.assertEqual(a.who(token), (GUEST, False))
        for wrong in ('', None, 'x', token[:-1]):
            self.assertEqual(a.who(wrong), (GUEST, False))

    def test_invites(self):
        a = Accounts(':memory:')
        a.make_owner('0' * 32, 'Olga', SECRET)
        me, day = Person('0' * 32, 'Olga', 'owner'), dt.date.today()
        self.assertRaises(Refused, a.make_owner, '1' * 32, 'Eve', SECRET)
        token, made = a.invite(me, 2, 7, 'friends')
        for name, password in (('x', SECRET), ('a/b', SECRET), ('../x', SECRET), ('Anna', 'short'), ('oLGA', SECRET), ('<b>hi</b>', SECRET)):
            self.assertRaises(Refused, a.join, token, name, password)
        self.assertEqual(a.invites()[0].used, 0)                                # a mistake does not use a place
        a.join(token, 'Anna', SECRET)
        a.today = lambda: day + dt.timedelta(days=8)
        self.assertRaises(Refused, a.join, token, 'Ben', SECRET)
        a.today = lambda: day
        a.join(token, 'Ben', SECRET)
        self.assertRaises(Refused, a.join, token, 'Carl', SECRET)
        self.assertEqual((a.invites()[0].used, a.invites()[0].joined), (2, ('Anna', 'Ben')))
        token, made = a.invite(me, 1, 1)
        a.drop_invite(me, made.id)
        self.assertRaises(Refused, a.join, token, 'Carl', SECRET)
        for people, days in ((0, 1), (21, 1), (1, 0), (1, 31)):
            self.assertRaises(Refused, a.invite, me, people, days)

    def test_look_at_an_invite_first(self):
        a, day = Accounts(':memory:'), dt.date.today()
        a.make_owner('0' * 32, 'Olga', SECRET)
        me = Person('0' * 32, 'Olga', 'owner')
        token, made = a.invite(me, 2, 7, 'friends')
        self.assertEqual(a.look(token), acc.Look('good', True, 2, day + dt.timedelta(days=7), 'friends'))
        self.assertEqual(a.invites()[0].used, 0)
        a.join(token, 'Anna', SECRET)
        self.assertEqual((a.look(token).says, a.look(token).left), ('good', 1))
        a.join(token, 'Ben', SECRET)
        self.assertEqual(a.look(token).says, 'full')
        one, made = a.invite(me, 1, 1)
        self.assertFalse(a.look(one).group)
        a.today = lambda: day + dt.timedelta(days=2)
        self.assertEqual(a.look(one).says, 'too old')
        a.drop_invite(me, made.id)
        self.assertEqual((a.look(one), a.look('')), (acc.Look('unknown'), acc.Look('unknown')))
        r = self.guest.post('/join/look', data=dict(token=self.token)).json()
        self.assertEqual((r['says'], r['group'], r['note']), ('good', True, 'friends'))
        self.assertEqual(self.guest.post('/join/look').json()['says'], 'unknown')
        for _ in range(30):
            r = self.guest.post('/join/look', data=dict(token='x'))
        self.assertEqual(r.status_code, 429)
        self.assertIn(acc.RULES['password'], self.guest.get('/join').text)

    def test_one_place_and_two_people_at_the_same_moment(self):
        a = Accounts(':memory:')
        a.make_owner('0' * 32, 'Olga', SECRET)
        token, _ = a.invite(Person('0' * 32, 'Olga', 'owner'), 1, 1)
        def one(n):
            try: return a.join(token, f'Person{n}', SECRET) and 1
            except Refused: return 0
        with cf.ThreadPoolExecutor(4) as many:
            self.assertEqual(sum(many.map(one, range(4))), 1)

    def test_nothing_secret_is_written_down(self):
        """The files, the addresses of pages, and what goes to the log"""
        cookie = self.anna.cookies['sous-chef']
        kept = (self.private/'accounts.db').read_bytes()
        for secret in (cookie, self.token, SECRET):
            self.assertNotIn(secret.encode(), kept)
        self.assertIn(hashlib.sha256(cookie.encode()).hexdigest().encode(), kept)
        self.assertEqual((self.private/'accounts.db').stat().st_mode & 0o77, 0)
        self.assertEqual({f.stat().st_mode & 0o77 for f in (self.private/'kitchens').glob('*.db')}, {0})
        for r in (browser(self.app).post('/join', data=dict(token=self.token, name='x', password=SECRET)), browser(self.app).post('/sign-in', data=dict(name='anna', password='wrong wrong wrong'))):
            self.assertNotIn('location', r.headers)
            self.assertNotIn('wrong wrong wrong', r.text)
            self.assertNotIn(SECRET, r.text)

    def test_welcome(self):
        who = browser(self.app)
        r = who.post('/join', data=dict(token=self.token, name='Gita', password=SECRET))
        self.assertEqual((r.headers['location'], who.get('/welcome').status_code, 'Gita' in who.get('/welcome').text), ('/welcome', 200, True))
        with mock.patch.object(passkeys, 'domain_of', lambda host: ''):
            self.assertEqual(who.get('/welcome').headers['location'], '/')
        self.assertTrue(browser(self.app).get('/welcome').headers['location'].startswith('/start'))
        who.post('/account/delete', data=dict(password=SECRET))

    def test_leaving(self):
        who = browser(self.app)
        who.post('/join', data=dict(token=self.token, name='Dora', password=SECRET))
        who.post('/shopping', data=dict(text='soap', name='soap'))
        id = self.c.accounts.id_of('dora')
        file, me = self.c.kitchens.file(id), Person(id, 'Dora', 'member')
        self.assertTrue(file.exists())
        self.assertIn('/me', who.post('/account/delete', data=dict(password='wrong wrong')).headers['location'])
        self.assertTrue(file.exists())
        self.assertTrue(who.post('/account/delete', data=dict(password=SECRET)).headers['location'].startswith('/start'))
        self.assertEqual((file.exists(), self.c.accounts.id_of('dora'), who.get('/week').status_code), (False, None, 303))
        self.assertEqual(self.c.kitchens.of(me).stock(), {})                                    # a page that was still busy
        self.assertFalse(file.exists())
        self.olga.post('/account/delete', data=dict(password=SECRET))
        self.assertTrue(self.c.accounts.id_of('olga'))

    def test_the_owner_takes_somebody_out(self):
        who = browser(self.app)
        who.post('/join', data=dict(token=self.token, name='Evert', password=SECRET))
        id = self.c.accounts.id_of('evert')
        self.olga.post('/members/drop', data=dict(member=id, name='Ben'))
        self.assertEqual(who.get('/week').status_code, 200)
        self.olga.post('/members/drop', data=dict(member=id, name='evert'))
        self.assertEqual((who.get('/week').status_code, self.c.kitchens.file(id).exists()), (303, False))
        self.olga.post('/members/drop', data=dict(member=self.c.accounts.id_of('olga'), name='olga'))
        self.assertTrue(self.c.accounts.id_of('olga'))

    def test_what_me_gets(self):
        with serving(Person(self.c.accounts.id_of('olga'), 'Olga', 'owner'), None):
            a = self.c.account()
            self.assertTrue({'Anna', 'Ben'} <= {m.name for m in a.members})
            self.assertEqual((a.name, a.kind, a.invites[0].note), ('Olga', 'owner', 'friends'))
        with serving(Person(self.c.accounts.id_of('anna'), 'Anna', 'member'), None):
            a = self.c.account()
            self.assertEqual((a.name, a.members, a.invites), ('Anna', (), ()))
        with serving(GUEST, None):
            self.assertIsNone(self.c.account())

    def test_one_password_at_a_time(self):
        """Each check takes 64 MB"""
        p, now, most = Passwords(), [0], [0]
        def slow():
            now[0] += 1
            most[0] = max(most[0], now[0])
            threading.Event().wait(.02)
            now[0] -= 1
        def one(_):
            try: return p._alone(slow) or 'done'
            except Refused as no: return no.status
        with cf.ThreadPoolExecutor(20) as many:
            got = [*many.map(one, range(20))]
        self.assertEqual(most[0], 1)
        self.assertTrue(got.count('done') >= p.WAITING and 503 in got, got)

    def test_a_limit(self):
        now = [0]
        x = Limit(2, 10, lambda: now[0])
        self.assertEqual([x.add('a'), x.add('a'), x.add('a'), x.add('b')], [True, True, False, True])
        now[0] = 11
        self.assertTrue(x.add('a'))
        x.KEYS = 5
        for n in range(20):
            x.add(n)
        self.assertEqual(len(x.times), 5)

    def test_the_address_of_a_visitor(self):
        ask = lambda **h: mock.Mock(headers=h, client=mock.Mock(host='10.0.0.1'))
        self.assertEqual(door.address(ask(**{'Cf-Connecting-IP': '1.2.3.4'})), '10.0.0.1')     # not told to trust it
        with mock.patch.object(door, 'ADDRESS', 'Cf-Connecting-IP'):
            self.assertEqual(door.address(ask(**{'Cf-Connecting-IP': '1.2.3.4'})), '1.2.3.4')
            self.assertEqual(door.address(ask(**{'Cf-Connecting-IP': '2001:db8::1'})), door.address(ask(**{'Cf-Connecting-IP': '2001:db8::2'})))
            self.assertEqual(door.address(ask(**{'Cf-Connecting-IP': 'nonsense'})), 'unknown')


class TheFirstOwner(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.private = Path(self.folder.name)

    def test_the_old_kitchen_moves(self):
        old = Kitchen(self.private/'kitchen.db')
        old.put('salmon')
        old.want(None, 'soap')
        old.set('allergies', ['milk'])
        was, file = (self.private/'kitchen.db').read_bytes(), content(old.db.db)
        self.assertIn('copied and checked', owner.make('Olga', SECRET, self.private))
        self.assertEqual((self.private/'kitchen.db').read_bytes(), was)
        id = Accounts(self.private).id_of('olga')
        new = Kitchens(self.private).of(Person(id, 'Olga', 'owner'))
        self.assertEqual((content(new.db.db), [*new.stock()], new.get('allergies')), (file, ['salmon'], ['milk']))
        files = sorted(f.name for f in self.private.rglob('*'))
        self.assertRaises(Refused, owner.make, 'Eve', SECRET, self.private)     # twice changes nothing
        self.assertEqual(sorted(f.name for f in self.private.rglob('*')), files)
        self.assertEqual([*new.stock()], ['salmon'])

    def test_a_kitchen_from_an_older_version(self):
        with sqlite3.connect(self.private/'kitchen.db') as db:                  # the first version: fewer tables, fewer columns
            db.executescript('''CREATE TABLE event (id INTEGER PRIMARY KEY, at TEXT NOT NULL, batch INTEGER NOT NULL, ingredient TEXT NOT NULL, level TEXT NOT NULL, place TEXT NOT NULL, date TEXT, date_kind TEXT, undone INTEGER NOT NULL DEFAULT 0);
                CREATE TABLE setting (key TEXT PRIMARY KEY, value TEXT NOT NULL); INSERT INTO event VALUES (1, '2026-12-26T10:00:00', 1, 'leek', 'have', 'fridge', NULL, NULL, 0);''')
        db.close()
        owner.make('Olga', SECRET, self.private)
        kitchen = Kitchens(self.private).of(Person(Accounts(self.private).id_of('olga'), 'Olga', 'owner'))
        self.assertEqual(([*kitchen.stock()], kitchen.shopping()), (['leek'], []))

    def test_a_broken_file_changes_nothing(self):
        (self.private/'kitchen.db').write_bytes(b'this is no database at all' * 99)
        self.assertRaises((ValueError, sqlite3.DatabaseError), owner.make, 'Olga', SECRET, self.private)
        self.assertFalse(Accounts(self.private).ready)
        self.assertEqual([*(self.private/'kitchens').glob('*.db')], [])

    def test_without_an_owner_nobody_comes_in(self):
        app = web.create(private=self.private)
        who = browser(app)
        self.assertIn('first be made on the server', who.get('/start').text)
        self.assertEqual(who.post('/sign-in', data=dict(name='x', password=SECRET)).status_code, 401)
        self.assertEqual(who.post('/join', data=dict(token='x', name='Eve', password=SECRET)).status_code, 400)
        self.assertEqual((who.get('/').headers['location'], who.get('/healthz').text), ('/start', 'ok'))

    def test_the_command(self):
        with mock.patch.object(owner, 'PRIVATE', self.private), mock.patch.object(acc, 'PRIVATE', self.private), mock.patch.object(owner.make, '__defaults__', (self.private,)), mock.patch('builtins.print'):
            with mock.patch('getpass.getpass', side_effect=[SECRET, 'something else']):
                self.assertEqual(owner.main(['Olga']), 1)
            with mock.patch('getpass.getpass', return_value=SECRET):
                self.assertEqual((owner.main([]), owner.main(['Olga']), owner.main(['Eve']), owner.main(['--password', 'eve'])), (2, None, 1, 1))
            with mock.patch('getpass.getpass', return_value='another long one'):
                self.assertIsNone(owner.main(['--password', 'olga']))
        self.assertTrue(Accounts(self.private).sign_in('olga', 'another long one'))


# ---- passkeys
short = lambda b: base64.urlsafe_b64encode(b).rstrip(b'=').decode()


class Phone:
    """A pretend phone with Face ID"""
    def __init__(self, origin): self.origin, self.keys = origin, {}

    def client(self, kind, ask, origin): return json.dumps({'type': kind, 'challenge': ask['challenge'], 'origin': origin or self.origin, 'crossOrigin': False}).encode()

    def make(self, ask, origin=None):
        key, id = ec.generate_private_key(ec.SECP256R1()), os.urandom(16)
        n = key.public_key().public_numbers()
        self.keys[id] = [key, ask['rp']['id'], 0]
        about = hashlib.sha256(ask['rp']['id'].encode()).digest() + b'\x45' + struct.pack('>I', 0) + bytes(16) + struct.pack('>H', 16) + id + cbor2.dumps({1: 2, 3: -7, -1: 1, -2: n.x.to_bytes(32, 'big'), -3: n.y.to_bytes(32, 'big')})
        return {'id': short(id), 'rawId': short(id), 'type': 'public-key', 'clientExtensionResults': {}, 'response': {'clientDataJSON': short(self.client('webauthn.create', ask, origin)), 'attestationObject': short(cbor2.dumps({'fmt': 'none', 'attStmt': {}, 'authData': about}))}}

    def sign(self, ask, origin=None, wrong=False):
        id, one = next((id, one) for id, one in self.keys.items() if one[1] == ask['rpId'])
        one[2] += 1
        about, client = hashlib.sha256(ask['rpId'].encode()).digest() + b'\x05' + struct.pack('>I', one[2]), self.client('webauthn.get', ask, origin)
        mark = one[0].sign(about + hashlib.sha256(client).digest(), ec.ECDSA(hashes.SHA256()))
        return {'id': short(id), 'rawId': short(id), 'type': 'public-key', 'clientExtensionResults': {}, 'response': {'clientDataJSON': short(client), 'authenticatorData': short(about), 'signature': short(mark[:-1] + bytes([mark[-1] ^ 1]) if wrong else mark)}}


class Passkeys(House):
    HOME, OUT = 'https://food.home.example.org', 'https://food.example.org'

    def setUp(self):
        for some in (mock.patch.object(web, 'HOSTS', {'localhost', '127.0.0.1', 'food.home.example.org', 'food.example.org'}), mock.patch.object(passkeys, 'DOMAIN', 'example.org')):
            some.start()
            self.addCleanup(some.stop)
        for limit in (*self.c.accounts.wrong.values(), self.app.state.door.pages, self.app.state.door.keys):
            limit.times.clear()
        self.at_home = browser(self.app, self.HOME)
        self.at_home.post('/sign-in', data=dict(name='anna', password=SECRET + 'Anna'))
        self.phone = Phone(self.HOME)
        self.added = self.at_home.post('/passkeys/add', json=dict(name='My phone', credential=self.phone.make(self.at_home.post('/passkeys/new').json())))

    def sign_in(self, who, phone=None, **how):
        return who.post('/passkeys/sign-in', json=dict(credential=(phone or self.phone).sign(who.post('/passkeys/ask').json(), **how)))

    def test_one_passkey_at_home_and_in_public(self):
        self.assertEqual(self.added.json(), {'ok': True})
        for url in (self.HOME, self.OUT):
            who = browser(self.app, url)
            r = self.sign_in(who, origin=url)
            self.assertEqual((r.json(), who.get('/week').status_code), ({'ok': True}, 200), url)
            self.assertIn('__Host-sous-chef=', r.headers['set-cookie'])

    def test_what_does_not_work(self):
        who = browser(self.app, self.HOME)
        self.assertEqual(self.sign_in(who, origin='https://evil.example.org').status_code, 401)        # another site under the same domain
        self.assertEqual(self.sign_in(who, origin=self.OUT).status_code, 401)
        self.assertEqual(self.sign_in(who, wrong=True).status_code, 401)
        answer = self.phone.sign(who.post('/passkeys/ask').json())
        self.assertEqual(who.post('/passkeys/sign-in', json=dict(credential=answer)).status_code, 200)
        self.assertEqual(browser(self.app, self.HOME).post('/passkeys/sign-in', json=dict(credential=answer)).status_code, 400)      # the same answer again
        for body in ({}, [], {'credential': 1}, {'credential': {'rawId': 5}}, {'credential': {}}):
            who.post('/passkeys/ask')
            self.assertIn(who.post('/passkeys/sign-in', json=body).status_code, (400, 401), body)

    def test_a_stolen_question_adds_nothing(self):
        """The question for Anna cannot be answered by Ben, and not from another site"""
        ben = browser(self.app, self.HOME)
        ben.post('/sign-in', data=dict(name='ben', password=SECRET + 'Ben'))
        ask = self.at_home.post('/passkeys/new').json()
        cookie = {'__Host-sous-chef-passkey': self.at_home.cookies['__Host-sous-chef-passkey'], '__Host-sous-chef': ben.cookies['__Host-sous-chef']}
        self.assertEqual(browser(self.app, self.HOME).post('/passkeys/add', json=dict(credential=Phone(self.HOME).make(ask)), cookies=cookie).status_code, 400)
        ask = self.at_home.post('/passkeys/new').json()
        self.assertEqual(self.at_home.post('/passkeys/add', json=dict(credential=Phone(self.HOME).make(ask, origin='https://evil.example.org'))).status_code, 400)

    def test_taking_it_away(self):
        n = self.c.accounts.account(Person(self.c.accounts.id_of('anna'), 'Anna', 'member')).passkeys[-1].id
        self.ben.post('/passkeys/drop', data=dict(passkey=n))
        self.assertEqual(self.sign_in(browser(self.app, self.HOME)).status_code, 200)       # not of Ben, so it stays
        self.at_home.post('/passkeys/drop', data=dict(passkey=n))
        self.assertEqual(self.sign_in(browser(self.app, self.HOME)).status_code, 401)

    def test_too_many_tries(self):
        who = browser(self.app, self.HOME)
        for _ in range(20):
            self.sign_in(who, wrong=True)
        self.assertEqual(self.sign_in(who).status_code, 429)

    def test_which_domain(self):
        self.assertEqual([passkeys.domain_of(x) for x in ('food.home.example.org', 'example.org', 'localhost', '127.0.0.1', '::1', 'badexample.org')], ['example.org', 'example.org', 'localhost', '', '', 'badexample.org'])


if __name__ == '__main__':
    unittest.main()
