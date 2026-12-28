"""The loop that makes pictures of dishes, with a pretend model and a pretend painter: no computer, no internet."""
import json, os, stat, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT/'art'))
import dish_pictures as d
import review

try:
    from PIL import Image
except ImportError:
    Image = None

LOOK = {'photos': [{'shows': 'a stew', 'this_dish': 'yes'}], 'best': 'A', 'looks': 'A brown stew in a bowl.', 'must': ['stew', 'bowl']}
GOOD = {'foods': ['stew'], 'seen': ['clear', 'clear'], 'strange': [], 'people': False, 'letters': False, 'dishes': 1, 'handles': 0}


class Pretend(BaseHTTPRequestHandler):
    answers, asked, names = [], [], []
    new = {'change': 'More dill.', 'looks': 'White sauce full of green dill.', 'must': ['green dill'], 'ware': 'soup-bowl'}
    blind, fits = {'details': 'brown', 'what': 'a stew', 'real': True}, {'fits': 'yes'}
    made = {'made': 'a stew', 'visible': ['stew']}
    ours = {'not_ours': [], 'forgotten': [], 'finished': True, 'looks': 'A brown stew in a bowl.', 'must': ['stew', 'bowl'], 'served': 'in the middle', 'ware': 'soup-bowl', 'colours': ['stew: brown']}
    form = {'photo_form': 'a stew', 'painting_form': 'a stew', 'shape': 'same', 'served': 'same', 'pan': 'same'}
    points, colour = {'colour': 8, 'form': 8, 'whole': 8}, ['red', 'red']
    def do_POST(self):
        form = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        asks = form['response_format']['json_schema']['schema']['properties']
        a = Pretend.new if 'change' in asks else Pretend.blind if 'real' in asks else Pretend.fits if 'fits' in asks else Pretend.ours if 'not_ours' in asks else Pretend.made if 'made' in asks else Pretend.form if 'photo_form' in asks else Pretend.points if 'whole' in asks else {'colour': Pretend.colour[0 if len(Pretend.names) % 2 == 0 else 1]} if 'colour' in asks else Pretend.answers.pop(0)
        if set(asks) == {'colour'}: Pretend.names.append(1)
        elif a not in (Pretend.blind, Pretend.fits, Pretend.ours, Pretend.made, Pretend.form, Pretend.points): Pretend.asked.append(form)
        self.send_response(a if isinstance(a, int) else 200)
        self.send_header('Retry-After', '0')
        self.end_headers()
        if not isinstance(a, int):
            self.wfile.write(json.dumps({'choices': [{'message': {'content': a if isinstance(a, str) else json.dumps(a)}}]}).encode())
    def log_message(self, *_): pass


@unittest.skipUnless(Image, 'needs Pillow, only for making pictures')
class Loop(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(); self.addCleanup(t.cleanup)
        self.f = Path(t.name)/'dishes'
        painter = Path(t.name)/'painter'
        painter.write_text(f'''#!{sys.executable}
import sys
from pathlib import Path
from PIL import Image
to = Path(sys.argv[3]); to.mkdir(parents=True, exist_ok=True)
for line in open(sys.argv[2]): Image.new('RGB', (64, 64), 'brown').save(to/(line.split(':')[0] + '.png'))
''')
        painter.chmod(painter.stat().st_mode | stat.S_IXUSR)
        s = HTTPServer(('127.0.0.1', 0), Pretend); threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close); self.addCleanup(s.shutdown)
        Pretend.answers, Pretend.asked, Pretend.names = [], [], []
        p = mock.patch.dict(os.environ, {'SOUS_CHEF_SEER': f'http://127.0.0.1:{s.server_port}/v1/chat/completions', 'SOUS_CHEF_PAINTER': str(painter), 'SOUS_CHEF_SEER_KEY': ''})
        p.start(); self.addCleanup(p.stop)
        q = mock.patch('builtins.print'); q.start(); self.addCleanup(q.stop)
        self.dish('stew')

    def dish(self, name, photos=1):
        to = self.f/name; to.mkdir(parents=True)
        if photos:
            Image.new('RGB', (400, 400), 'red').save(to/'photo-1.jpg')
        recipe = next((ROOT/'catalogue/recipes/s').glob('*.md')).relative_to(ROOT)
        d.write(to/'dish.json', {'id': name, 'title': name, 'recipe': str(recipe), 'photos': [{'file': 'photo-1.jpg', 'page': 'x', 'maker': '<b>', 'licence': 'CC0'}] * photos})
        return to

    def test_good_at_once(self):
        Pretend.answers = [LOOK, GOOD]
        d.everything(self.f); d.page(self.f)
        self.assertEqual(d.read(self.f/'stew/check-1.json')['best'], '1-7')
        self.assertFalse((self.f/'stew/look-2.json').exists())
        d.everything(self.f)                                     # nothing is asked again
        self.assertEqual(len(Pretend.asked), 2)                  # the first painting was good, so the second was not looked at
        self.assertNotIn('<b>', (self.f/'index.html').read_text())

    def test_three_rounds_and_then_kept_as_failed(self):
        bad = {**GOOD, 'seen': ['no', 'clear']}
        Pretend.answers = [LOOK, bad, bad, {'looks': 'Better.'}, bad, bad, bad, bad]
        d.everything(self.f); d.page(self.f)
        self.assertIsNone(d.read(self.f/'stew/check-3.json')['best'])
        self.assertEqual(d.read(self.f/'stew/look-2.json')['looks'], 'Better.')
        failed = d.read(self.f/'failed.json')
        self.assertEqual((failed[0]['dish'], failed[0]['state']), ('stew', 'not good'))
        self.assertIn('missing: stew', failed[0]['wrong'])
        self.assertTrue((self.f/'failed/stew.png').exists())
        self.assertFalse((self.f/'approved/stew.png').exists())
        d.everything(self.f)
        self.assertEqual(len(Pretend.asked), 8)

    def test_good_in_the_third_round_from_another_photo(self):
        x = d.read(self.f/'stew/dish.json')
        Image.new('RGB', (400, 400), 'blue').save(self.f/'stew/photo-2.jpg')
        d.write(self.f/'stew/dish.json', {**x, 'photos': [*x['photos'], {**x['photos'][0], 'file': 'photo-2.jpg'}]})
        bad = {**GOOD, 'seen': ['no', 'clear']}
        Pretend.answers = [{**LOOK, 'photos': [*LOOK['photos'], {'shows': 'a stew too', 'this_dish': 'close'}]}, bad, bad, {'looks': 'Better.'}, bad, bad, GOOD]
        d.everything(self.f); d.page(self.f)
        self.assertEqual(d.read(self.f/'stew/look-3.json')['photo'], 'photo-2.jpg')
        self.assertTrue((self.f/'approved/stew.png').exists())
        self.assertEqual(d.read(self.f/'failed.json'), [])

    def test_a_person_goes_first(self):
        Pretend.answers = [LOOK, GOOD]
        d.everything(self.f)
        stew = self.f/'stew'
        self.assertEqual((review.item(stew)['state'], review.item(stew)['show']), ('new', '1-7'))
        with self.assertRaises(ValueError): review.save(stew, 'again', '1-7', ' ')
        with self.assertRaises(ValueError): review.save(stew, 'yes', '../x', '')
        review.save(stew, 'again', '1-7', 'more dill')
        self.assertEqual(review.item(stew)['state'], 'sent')
        d.page(self.f)
        self.assertFalse((self.f/'approved/stew.png').exists())   # the check said yes, the person did not
        for _ in 1, 2: d.redo(self.f)                             # the second time there is nothing to do
        self.assertEqual(d.rounds_of(stew), [1, 4])
        self.assertEqual((review.item(stew)['state'], review.item(stew)['tries']), ('back', ['4-7', '4-8', '1-7', '1-8']))
        review.save(stew, 'again', '4-8', 'less sauce')
        d.redo(self.f)
        self.assertEqual(d.rounds_of(stew), [1, 4, 5])
        review.save(stew, 'yes', '5-8', '')
        d.page(self.f)
        self.assertTrue((self.f/'approved/stew.png').exists())
        self.assertEqual(d.read(self.f/'failed.json'), [])

    def test_the_ingredients_stand_next_to_the_painting(self):
        self.assertIn('1 eetlepel fijngesneden verse dille', review.recipe('catalogue/recipes/nl/dillesaus.md')['ingredients'])
        table = review.recipe('catalogue/recipes/b/baozi-steamed-yeasted-dumplings.md')
        self.assertIn('Granulated white sugar · 2 tbsp · 25.2 g · 5.60%', table['ingredients'])
        self.assertEqual(table['steps'][0], '# Dough')
        self.assertEqual(review.recipe(None), {'ingredients': [], 'steps': []})

    def test_feedback_without_a_photo_or_recipe(self):
        x = self.dish('mace', photos=0)
        d.write(x/'dish.json', {'title': 'Mace', 'recipe': None, 'photos': [], 'around': '{item}'})
        d.write(x/'look-1.json', {'looks': 'Orange flakes.', 'photo': None})
        review.save(x, 'again', None, 'thinner flakes')
        with mock.patch.object(Pretend, 'new', {k: v for k, v in Pretend.new.items() if k != 'ware'}):
            d.redo(self.f)
        self.assertEqual(review.item(x)['tries'], ['4-7', '4-8'])

    def test_the_review_page_is_only_for_this_computer(self):
        import urllib.error, urllib.request
        s = review.server([self.f], 0); threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close); self.addCleanup(s.shutdown)
        def get(path, body=None, **headers):
            try:
                with urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{s.server_port}{path}', body, headers)) as r: return r.status, r.read()
            except urllib.error.HTTPError as e: return e.code, b''
        self.assertEqual(json.loads(get('/items')[1])['folders'][0]['items'][0]['name'], 'stew')
        self.assertEqual(get('/picture/0/stew/photo')[0], 200)
        self.assertEqual(get('/picture/0/stew/..%2Fdish.json')[0], 404)
        self.assertEqual(get('/', Host='evil.example')[0], 403)
        no = json.dumps({'folder': 0, 'name': 'stew', 'verdict': 'no', 'painting': None, 'text': ''}).encode()
        self.assertEqual(get('/say', no, **{'Content-Type': 'text/plain'})[0], 403)
        self.assertEqual(get('/say', no, **{'Content-Type': 'application/json'})[0], 200)
        self.assertEqual(d.read(self.f/'stew/review.json')['verdict'], 'no')

    def test_the_sanity_check(self):
        photo = self.f/'stew/photo-1.jpg'
        for points, colours, good in (({}, ['red', 'red'], True), ({'whole': 4}, ['red', 'red'], False), ({'form': 3}, ['red', 'red'], False),
                                      ({'colour': 7}, ['golden or orange-brown', 'white'], False), ({'colour': 7}, ['white', 'pale yellow'], True), ({'colour': 7}, ['cannot see it', 'white'], True),
                                      ({'colour': 8}, ['golden or orange-brown', 'white'], True)):      # enough points: the colour is not asked
            with mock.patch.object(Pretend, 'points', {**Pretend.points, **points}), mock.patch.object(Pretend, 'colour', colours):
                Pretend.answers = [GOOD]
                self.assertEqual(d.judge(photo, ['stew', 'bowl'], photo, {'must': ['stew', 'bowl']})['good'], good, (points, colours))

    def test_no_guess_without_a_real_photo(self):
        self.dish('unknown', photos=0)
        Pretend.answers = [{**LOOK, 'photos': [{'shows': 'a pizza', 'this_dish': 'no'}]}]     # the model says best = A anyway
        d.everything(self.f)
        self.assertFalse((self.f/'paintings').exists())

    def test_a_dough_is_not_a_dish(self):
        with mock.patch.object(Pretend, 'ours', {**Pretend.ours, 'finished': False}):
            Pretend.answers = [LOOK]
            d.look(self.f)
        self.assertIsNone(d.read(self.f/'stew/look-1.json')['photo'])

    def test_the_script_decides(self):
        for change, good in (({}, True), ({'seen': ['clear', 'maybe']}, True), ({'seen': ['maybe', 'clear']}, False), ({'strange': ['a hand of soup']}, False),
                             ({'people': True}, False), ({'letters': True}, False), ({'dishes': 5}, False), ({'handles': 2}, False), ({'handles': 1}, True)):
            Pretend.answers = [{**GOOD, **change}]
            self.assertEqual(d.judge(self.f/'stew/photo-1.jpg', ['stew', 'bowl'])['good'], good, change)

    def test_what_it_sees_without_a_hint_counts(self):
        for name, value in (('blind', {**Pretend.blind, 'real': False}), ('fits', {'fits': 'no'})):
            with mock.patch.object(Pretend, name, value):
                Pretend.answers = [GOOD]
                self.assertFalse(d.judge(self.f/'stew/photo-1.jpg', ['stew', 'bowl'])['good'], name)

    def test_a_cocotte_has_two_handles(self):
        photo = self.f/'stew/photo-1.jpg'
        for ware, good in (('cocotte', True), ('skillet', False)):
            Pretend.answers = [{**GOOD, 'handles': 2}]
            self.assertEqual(d.judge(photo, ['stew', 'bowl'], photo, {'ware': ware, 'must': ['stew']})['good'], good, ware)

    def test_a_little_off_is_fine_and_more_is_not(self):
        photo, must = self.f/'stew/photo-1.jpg', ['stew', 'carrot', 'pepper']
        for seen, fits, good in ((['clear', 'clear', 'no'], 'yes', True), (['clear', 'no', 'no'], 'yes', False), (['clear', 'clear', 'no'], 'partly', False),
                                 (['clear', 'maybe', 'clear'], 'partly', True), (['no', 'clear', 'clear'], 'yes', False)):
            with mock.patch.object(d, 'ask', side_effect=[{'details': 'x', 'what': 'a stew', 'real': True}, {'fits': fits}, {**GOOD, 'seen': seen}]):
                self.assertEqual(d.judge(photo, must)['good'], good, (seen, fits))

    def test_the_form_comes_from_the_photo(self):
        photo = self.f/'stew/photo-1.jpg'
        for change, good in (({}, True), ({'shape': 'another thing'}, False), ({'served': 'another thing'}, False), ({'pan': 'another thing'}, False), ({'served': 'a little different', 'shape': 'a little different'}, True)):
            with mock.patch.object(Pretend, 'form', {**Pretend.form, **change}):
                Pretend.answers = [GOOD]
                self.assertEqual(d.judge(photo, ['stew', 'bowl'], photo, {'must': ['stew']})['good'], good, change)

    def test_off_stops_and_a_bad_answer_skips(self):
        Pretend.answers = [502, 503, 502]
        with self.assertRaises(d.Away):
            d.look(self.f)
        Pretend.answers = ['no json', '{}', 'no json']
        d.look(self.f)
        self.assertFalse((self.f/'stew/look-1.json').exists())

    def test_every_dish_gets_something_to_be_served_in(self):
        ware = d.servings()
        self.assertTrue(all(set(w) == {'for', 'words'} and w['words'].startswith('One ') for w in ware.values()))
        Pretend.answers = [LOOK, GOOD]
        with mock.patch.object(d.subprocess, 'run', wraps=d.subprocess.run) as run, mock.patch.object(d.tempfile, 'NamedTemporaryFile', wraps=d.tempfile.NamedTemporaryFile):
            lists = []
            run.side_effect = lambda cmd, **k: lists.append(Path(cmd[2]).read_text()) or mock.DEFAULT
            d.everything(self.f)
        self.assertIn(ware['soup-bowl']['words'], lists[0])

    def test_the_photo_never_goes_to_the_painter(self):
        self.assertNotIn('--photo', (ROOT/'art/dish_pictures.py').read_text())


if __name__ == '__main__':
    unittest.main()
