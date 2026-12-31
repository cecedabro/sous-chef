"""Pictures to judge: only for the owner, and never a lost answer. Made-up people, and pictures that are only a few letters."""
import concurrent.futures as cf
import json
import re
import shutil
import tempfile
import unittest
from html import unescape
from pathlib import Path
from unittest import mock
from urllib.parse import quote

from app import owner, web
from app.context import Context, above
from app.door import GUESTS, OWNER, on
from app.judge import Judge
from app.logic.kitchen import Kitchen
from fastapi.testclient import TestClient
from tests.test_elements import NO_STYLE, STYLED, classes

SECRET = 'a long made-up sentence'
RECIPE = 'b/baked-potatoes'


def item(id, **more):
    return {'id': id, 'name': id.replace('-', ' '), 'idea': '', 'picture': f'{id}.webp', **more}


def fill(folder, name='first', groups=None, **more):
    """A round with a pretend picture for each item"""
    here = folder/'judge'/name
    here.mkdir(parents=True, exist_ok=True)
    groups = groups or [{'title': 'Greens', 'note': 'look at the leaves', 'items': [item('leek', idea='less <b>dark</b>'), item('kale'), item('pea')]}, {'title': 'Dishes', 'note': '', 'items': [item('potatoes', recipe=RECIPE), item('soup', recipe='x/not-ours')]}]
    for g in groups:
        for x in g['items']:
            (here/f"{x['id']}.webp").write_bytes(b'RIFF pretend ' + x['id'].encode())
    (here/'round.json').write_text(json.dumps({'title': f'Round {name}', 'note': '', 'kind': 'ingredient', 'groups': groups, **more}), encoding='utf-8')
    return here


class Judging(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.private = Path(cls.temp.name)
        owner.make('olga', SECRET, cls.private)
        cls.app = web.create(private=cls.private)
        cls.olga, cls.anna, cls.guest = (TestClient(cls.app, base_url='http://localhost', headers={'origin': 'http://localhost'}, follow_redirects=False) for _ in range(3))
        cls.olga.post('/sign-in', data=dict(name='olga', password=SECRET))
        token = re.search(r'/join#([\w-]+)', cls.olga.post('/invites', data=dict(people=3, days=7, note='x')).text)[1]
        cls.anna.post('/join', data=dict(token=token, name='anna', password=SECRET))

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def setUp(self):
        shutil.rmtree(self.private/'judge', ignore_errors=True)
        self.app.state.context.judge.steps.clear()
        self.here = fill(self.private)

    def kept(self, name='first'):
        file = self.private/'judge'/name/'verdicts.json'
        return {i: (x['verdict'], x['text']) for i, x in json.loads(file.read_text(encoding='utf-8')).items()} if file.exists() else {}

    def say(self, item, verdict='keep', text='', name='first'):
        return self.olga.post(f'/judge/{name}', data=dict(item=item, verdict=verdict, text=text))

    def page(self, url):
        r = self.olga.get(url)
        self.assertEqual(r.status_code, 200, url)
        return unescape(r.text)

    def undo(self):
        step = re.search(r'name="step" value="(\d+)"', self.page('/judge/first'))[1]
        return self.olga.post('/judge/first/undo', data=dict(step=step))

    # ---- who
    def test_only_the_owner(self):
        gets = ('/judge', '/judge/', '/judge/first', '/judge/first?item=leek&change=1', '/judge/first/all', '/judge/first/rest?group=0', '/judge/picture/first/leek', '/judge/none')
        posts = ('/judge/first', '/judge/first/rest', '/judge/first/undo')
        for who, like in ((self.anna, 403), (self.guest, 303)):
            for url, answer in [(x, who.get(x)) for x in gets] + [(x, who.post(x, data=dict(item='leek', verdict='keep', step=1))) for x in posts]:
                same = who.get('/invites') if url in gets else who.post('/invites', data=dict(people=1))
                self.assertEqual((answer.status_code, same.status_code), (like, like), url)
                self.assertNotIn('RIFF', answer.text)
                self.assertNotIn('leek', answer.text.replace(url, ''))
        self.assertEqual(self.kept(), {})
        self.assertNotIn('/judge', self.anna.get('/me').text)
        self.assertIn('href="/judge"', self.page('/me'))

    def test_every_address_is_closed(self):
        """A new page of this part cannot be forgotten in app/door.py"""
        paths = [r.path for r in self.app.routes if 'judge' in r.path]
        self.assertGreater(len(paths), 7)
        for path in paths:
            self.assertTrue(on(path, OWNER) and not on(path, GUESTS), path)

    def test_not_from_another_website(self):
        self.assertEqual(self.olga.post('/judge/first', data=dict(item='leek', verdict='keep'), headers={'origin': 'https://evil.example'}).status_code, 403)
        self.assertEqual(self.kept(), {})

    # ---- the files
    def test_nothing_to_judge(self):
        for empty in (False, True):
            shutil.rmtree(self.private/'judge')
            if empty:
                (self.private/'judge').mkdir()
            self.assertNotIn('/judge', self.page('/me'))
            self.assertIn('nothing to judge', self.page('/judge'))
            (self.private/'judge').mkdir(exist_ok=True)

    def test_the_tests_never_see_the_real_folder(self):
        self.assertIsNone(Context(Kitchen(':memory:')).judge.folder)

    def test_only_pictures_that_the_round_names(self):
        (self.here/'secret.webp').write_bytes(b'RIFF secret')
        (self.private/'outside.webp').write_bytes(b'RIFF outside')
        r = self.olga.get('/judge/picture/first/leek')
        self.assertEqual((r.status_code, r.content, r.headers['content-type']), (200, b'RIFF pretend leek', 'image/webp'))
        for bad in ('secret', 'leek.webp', 'round.json', '../round.json', '../../outside', '../../accounts.db', '..', '.', 'leek\0', 'LEEK', '/etc/passwd'):
            for url in (f'/judge/picture/first/{quote(bad, safe="")}', f'/judge/picture/{quote(bad, safe="")}/leek', f'/judge/{quote(bad, safe="")}', f'/judge/picture/first/{quote(bad)}'):
                r = self.olga.get(url)
                self.assertNotIn(b'RIFF', r.content, url)
                self.assertIn(r.status_code, (303, 307, 404) + (200,) * (bad in ('.', '..')), url)          # those two the browser itself takes out: another page then, without a picture
        (self.here/'pea.webp').unlink()
        (self.here/'pea.webp').symlink_to(self.private/'outside.webp')
        (self.private/'judge/linked').symlink_to(self.here)
        self.assertEqual({self.olga.get(x).status_code for x in ('/judge/picture/first/pea', '/judge/picture/linked/leek', '/judge/linked')}, {404})

    def test_a_picture_is_never_kept_in_between(self):
        r = self.olga.get('/judge/picture/first/leek')
        self.assertEqual(r.headers['cache-control'], 'private, no-cache')
        again = self.olga.get('/judge/picture/first/leek', headers={'if-none-match': r.headers['etag']})
        self.assertEqual((again.status_code, again.content, again.headers['cache-control']), (304, b'', 'private, no-cache'))
        (self.here/'leek.webp').write_bytes(b'RIFF a new one')
        self.assertEqual(self.olga.get('/judge/picture/first/leek', headers={'if-none-match': r.headers['etag']}).content, b'RIFF a new one')

    def test_a_broken_round_breaks_nothing_else(self):
        good = json.loads((self.here/'round.json').read_text())
        one = lambda **more: json.dumps({**good, 'groups': [{'title': '', 'items': [{**item('leek'), **more}]}]})
        for text in ('', '{', '[]', '[' * 100_000, 'null', '{"title": "x"}', json.dumps({**good, 'groups': {}}), json.dumps({**good, 'groups': [3]}), json.dumps({**good, 'kind': 'x'}), one(id='../x'), one(picture='../../outside.webp'), one(picture='leek.png'), one(id=3), one(name=None), one(idea=[]), one(recipe=3),
                     json.dumps({**good, 'groups': good['groups'] * 2})):
            other = fill(self.private, 'second')
            (other/'round.json').write_text(text)
            self.assertIn('5 left', self.page('/me'), text[:80])
            page = self.page('/judge')
            self.assertIn('Round first', page)
            self.assertIn('"second" cannot be opened', page, text[:80])
            self.assertEqual(self.olga.get('/judge/second').status_code, 400)
            self.assertEqual(self.say('leek', name='second').status_code, 400)
            self.assertEqual(self.olga.get('/judge/picture/second/leek').status_code, 400)
            self.assertEqual(self.say('leek').status_code, 303)
            self.say('leek', '')

    def test_broken_verdicts_are_never_written_over(self):
        for text in ('{"leek": ', '{"leek": 3}', '[]'):
            (self.here/'verdicts.json').write_text(text)
            self.assertEqual(self.say('kale').status_code, 400)
            self.assertEqual((self.here/'verdicts.json').read_text(), text)
            self.page('/me')

    def test_a_round_that_changes_while_the_app_runs(self):
        self.say('leek')
        fill(self.private, groups=[{'title': 'New', 'items': [item('kale'), item('beet')]}])
        page = self.page('/judge/first')
        self.assertIn('2 of 2 left', page)
        r = self.say('pea')
        self.assertIn('not+in+this+round' if '+' in r.headers['location'] else 'not%20in%20this%20round', r.headers['location'])
        self.say('beet')
        self.assertEqual(self.kept(), {'leek': ('keep', ''), 'beet': ('keep', '')})

    def test_a_picture_that_is_not_there_yet(self):
        (self.here/'kale.webp').unlink()
        self.assertIn('4 left', self.page('/me'))
        self.assertIn('1 more has no picture', self.page('/judge/first/all'))
        self.say('kale')
        self.assertEqual(self.kept(), {})

    # ---- judging
    def test_one_after_the_other(self):
        page = self.page('/judge/first')
        self.assertIn('5 of 5 left', page)
        self.assertEqual(re.findall(r'src="/judge/picture/first/([^"]+)"', page), ['leek', 'kale'])          # this one and the next, nothing more
        r = self.say('leek')
        self.assertEqual((r.status_code, r.headers['location']), (303, '/judge/first?after=leek'))
        self.assertIn('data-key="kale"', self.page(r.headers['location']))
        self.say('potatoes')
        self.assertIn('data-key="soup"', self.page('/judge/first?after=potatoes'))
        for x in ('soup', 'kale', 'pea'):
            self.say(x)
        self.assertIn('all 5 pictures', self.page('/judge/first?after=pea'))
        self.assertIn('all judged', self.page('/me'))

    def test_paint_again_has_the_proposal_filled_in(self):
        page = self.olga.get('/judge/first?item=leek&change=1').text
        self.assertRegex(page, r'<textarea[^>]*>less &lt;b&gt;dark&lt;/b&gt;</textarea>')
        self.assertEqual(self.kept(), {})
        self.say('leek', 'again', ' lighter\r\nand "smaller" é ')
        self.assertEqual(self.kept(), {'leek': ('again', 'lighter\nand "smaller" é')})
        saved = json.loads((self.here/'verdicts.json').read_text(encoding='utf-8'))['leek']
        self.assertEqual((set(saved), saved['id']), ({'id', 'verdict', 'text', 'when'}, 'leek'))
        self.assertRegex(self.page('/judge/first?item=leek&change=1'), r'<textarea[^>]*>lighter\nand "smaller" é</textarea>')

    def test_not_too_long_and_no_other_answer(self):
        self.assertEqual(self.say('leek', 'again', 'x' * 500).status_code, 303)
        self.assertEqual(self.say('leek', 'again', 'x' * 501).status_code, 400)
        self.assertEqual(self.say('leek', 'burn').status_code, 400)
        self.assertEqual(self.kept(), {'leek': ('again', 'x' * 500)})

    def test_changing_taking_back_and_undoing(self):
        self.say('leek', 'again', 'lighter')
        r = self.say('leek')
        self.assertEqual(r.headers['location'], '/judge/first?item=leek')                                    # he came for this one, so he sees it
        self.assertEqual(self.kept(), {'leek': ('keep', '')})
        self.assertEqual(self.undo().headers['location'], '/judge/first?item=leek')
        self.assertEqual(self.kept(), {'leek': ('again', 'lighter')})
        self.undo()
        self.assertEqual(self.kept(), {})
        self.assertNotIn('Undo', self.page('/judge/first'))
        self.say('leek')
        self.say('leek', '')
        self.assertEqual(self.kept(), {})
        self.undo()
        self.assertEqual(self.kept(), {'leek': ('keep', '')})

    def test_an_old_page_undoes_nothing_else(self):
        self.say('leek')
        step = re.search(r'name="step" value="(\d+)"', self.page('/judge/first'))[1]
        self.say('kale')
        self.olga.post('/judge/first/undo', data=dict(step=step))
        self.assertEqual(set(self.kept()), {'leek', 'kale'})

    def test_the_rest_of_a_group(self):
        self.say('leek', 'again', 'lighter')
        page = self.page('/judge/first/rest?group=0')
        self.assertIn('Keep these 2 pictures?', page)
        self.assertEqual(self.kept(), {'leek': ('again', 'lighter')})
        self.say('kale', 'again', 'greener')                                                                # on another device, after the question
        self.olga.post('/judge/first/rest', data=dict(item=re.findall(r'name="item" value="([^"]+)"', page)))
        self.assertEqual(self.kept(), {'leek': ('again', 'lighter'), 'kale': ('again', 'greener'), 'pea': ('keep', '')})
        self.undo()
        self.assertNotIn('pea', self.kept())
        self.assertEqual(self.olga.post('/judge/first/rest', data={}).status_code, 303)
        self.assertEqual(self.olga.get('/judge/first/rest?group=9').status_code, 303)

    def test_a_link_to_the_recipe_only_when_we_have_it(self):
        self.assertIn(f'href="/recipe/{RECIPE}"', self.page('/judge/first?item=potatoes'))
        self.assertNotIn('/recipe/', self.page('/judge/first?item=soup'))

    def test_250_quick_answers_and_none_is_lost(self):
        some = [f'food-{n}' for n in range(250)]
        fill(self.private, 'big', groups=[{'title': 'All', 'items': [item(x) for x in some]}])
        judge = Judge(self.private)
        with cf.ThreadPoolExecutor(8) as pool:
            self.assertEqual(set(pool.map(lambda x: judge.say('big', [x], 'keep'), some[:60])), {1})
            answers = list(pool.map(lambda x: self.say(x, 'again', x, 'big').status_code, some[60:80]))
        self.assertEqual((set(answers), len(self.kept('big'))), ({303}, 80))
        self.olga.post('/judge/big/rest', data=dict(item=some))
        self.assertEqual(len(self.kept('big')), 250)
        self.assertEqual(sorted(f.name for f in (self.private/'judge/big').iterdir() if f.suffix != '.webp'), ['round.json', 'verdicts.json'])

    def test_when_saving_fails_the_old_answers_stay(self):
        self.say('leek')
        with mock.patch('app.judge.os.replace', side_effect=OSError):
            r = self.say('kale')
        self.assertEqual(r.status_code, 400)
        self.assertIn('could not be saved', r.text)
        self.assertEqual(self.kept(), {'leek': ('keep', '')})

    # ---- the look
    def test_only_known_classes_and_no_script_in_a_page(self):
        fill(self.private, 'bad', kind='x')
        self.say('leek', 'again', 'lighter')
        for url in ('/me', '/judge', '/judge/first', '/judge/first?item=leek', '/judge/first?item=kale&change=1', '/judge/first/all', '/judge/first/rest?group=0'):
            page = self.page(url)
            self.assertFalse(classes(page) - STYLED - NO_STYLE, url)
            self.assertFalse(re.findall(r'<script(?![^>]*src=)', page), url)

    def test_back_goes_one_up(self):
        self.assertEqual([above(x) for x in ('/judge/first/all', '/judge/first', '/judge')], ['/judge/first', '/judge', '/me'])


if __name__ == '__main__':
    unittest.main()
