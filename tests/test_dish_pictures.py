"""The loop that makes pictures of dishes, with a pretend model and a pretend painter: no computer, no internet."""
import json, os, stat, sys, tempfile, threading, unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT/'art'))
import dish_pictures as d

try:
    from PIL import Image
except ImportError:
    Image = None

LOOK = {'photos': [{'shows': 'a stew', 'this_dish': 'yes'}], 'best': 'A', 'looks': 'A brown stew in a bowl.', 'must': ['stew', 'bowl']}
GOOD = {'foods': ['stew'], 'seen': ['clear', 'clear'], 'strange': [], 'people': False, 'letters': False, 'dishes': 1, 'handles': 0}


class Pretend(BaseHTTPRequestHandler):
    answers, asked = [], []
    blind, fits = {'details': 'brown', 'what': 'a stew', 'real': True}, {'fits': 'yes'}
    made = {'made': 'a stew', 'visible': ['stew']}
    ours = {'not_ours': [], 'forgotten': [], 'finished': True, 'looks': 'A brown stew in a bowl.', 'must': ['stew', 'bowl'], 'served': 'in the middle', 'ware': 'soup-bowl'}
    form = {'photo_form': 'a stew', 'painting_form': 'a stew', 'shape': 'same', 'served': 'same', 'pan': 'same'}
    def do_POST(self):
        form = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
        asks = form['response_format']['json_schema']['schema']['properties']
        a = Pretend.blind if 'real' in asks else Pretend.fits if 'fits' in asks else Pretend.ours if 'not_ours' in asks else Pretend.made if 'made' in asks else Pretend.form if 'photo_form' in asks else Pretend.answers.pop(0)
        if a not in (Pretend.blind, Pretend.fits, Pretend.ours, Pretend.made, Pretend.form): Pretend.asked.append(form)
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
        Pretend.answers, Pretend.asked = [], []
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
        Pretend.answers = [LOOK, GOOD, GOOD]
        d.everything(self.f); d.page(self.f)
        self.assertEqual(d.read(self.f/'stew/check-1.json')['best'], '1-7')
        self.assertFalse((self.f/'stew/look-2.json').exists())
        d.everything(self.f)                                     # nothing is asked again
        self.assertEqual(len(Pretend.asked), 3)
        self.assertNotIn('<b>', (self.f/'index.html').read_text())

    def test_second_round_and_then_no_picture(self):
        bad = {**GOOD, 'seen': ['no', 'clear']}
        Pretend.answers = [LOOK, bad, bad, {'looks': 'Better.'}, bad, bad]
        d.everything(self.f)
        self.assertIsNone(d.read(self.f/'stew/check-2.json')['best'])
        self.assertEqual(d.read(self.f/'stew/look-2.json')['looks'], 'Better.')
        d.everything(self.f)
        self.assertEqual(len(Pretend.asked), 6)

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
            self.assertEqual(d.judge(photo, ['stew', 'bowl'], photo, {'ware': ware})['good'], good, ware)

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
                self.assertEqual(d.judge(photo, ['stew', 'bowl'], photo, {})['good'], good, change)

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
        Pretend.answers = [LOOK, GOOD, GOOD]
        with mock.patch.object(d.subprocess, 'run', wraps=d.subprocess.run) as run, mock.patch.object(d.tempfile, 'NamedTemporaryFile', wraps=d.tempfile.NamedTemporaryFile):
            lists = []
            run.side_effect = lambda cmd, **k: lists.append(Path(cmd[2]).read_text()) or mock.DEFAULT
            d.everything(self.f)
        self.assertIn(ware['soup-bowl']['words'], lists[0])

    def test_the_photo_never_goes_to_the_painter(self):
        self.assertNotIn('--photo', (ROOT/'art/dish_pictures.py').read_text())


if __name__ == '__main__':
    unittest.main()
