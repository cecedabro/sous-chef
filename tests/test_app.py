"""The app, without the real kitchen and without a real AI."""
import asyncio, datetime as dt, json, unittest
from fastapi.testclient import TestClient
from app.logic import goals, helper, nudges
from app.logic.kitchen import Kitchen
from app.web import create

URL = 'http://127.0.0.1:8017'
SALMON = 'g/grilled-salmon-with-lemon-butter-sauce'
def client(kitchen=None, send=None): return TestClient(create(kitchen or Kitchen(':memory:'), send), base_url=URL, headers={'origin': URL})
C = client(); F, K = C.app.state.finder, C.app.state.k

class Stock(unittest.TestCase):
    def test_newest_event_counts_and_undo(self):
        s = Kitchen(':memory:'); s.put('salmon', place='fridge'); b = s.put('salmon', 'low', 'fridge'); self.assertEqual(s.stock()['salmon'].level, 'low'); s.undo(b); self.assertEqual(s.stock()['salmon'].level, 'have')
        s.put('salmon', 'gone'); self.assertEqual(s.stock(), {})
    def test_wrong_date(self): self.assertRaises(ValueError, Kitchen(':memory:').put, 'salmon', date='soon')
    def test_frozen_food_has_no_countdown(self): s = Kitchen(':memory:'); s.put('pea', place='freezer', date='2020-01-01'); self.assertIsNone(s.stock()['pea'].days(dt.date.today()))
    def test_cooking_lowers_and_undo_restores_all(self):
        s = Kitchen(':memory:'); s.put('salmon'); s.put('lemon', 'low'); b, _ = s.cooked('x', 'X', [('salmon', 500)], ['salmon', 'lemon'], 1, 2)
        self.assertEqual({i: x.level for i, x in s.stock().items()}, {'salmon': 'medium'}); s.undo(b); self.assertEqual({i: x.level for i, x in s.stock().items()}, {'salmon': 'have', 'lemon': 'low'}); self.assertEqual(s.meals(), [])

class Find(unittest.TestCase):
    HOME = 'salmon lemon butter olive-oil salt black-pepper'.split()
    def test_names_in_a_sentence(self): self.assertEqual(F.named('Ik wil mijn zalm opmaken'), ['salmon']); self.assertEqual(F.named('chicken thighs and lemon'), ['chicken-thigh', 'lemon'])
    def test_best_match_first(self): h = F.find(self.HOME, ['salmon'])[0]; self.assertEqual((h.id, h.missing), (SALMON, ()))
    def test_a_kind_counts_up_not_down(self): fam = F.home(['cheddar']); self.assertEqual(F.at_home(('cheese',), fam), 'cheddar'); self.assertIsNone(F.at_home(('cheddar',), F.home(['cheese'])))
    def test_allergy_leaves_out(self):
        self.assertTrue(F.allergens(SALMON, ['fish'])); self.assertNotIn(SALMON, [h.id for h in F.find(self.HOME, ['salmon'], mine=['fish'], limit=999)])
    def test_every_recipe_opens(self):
        for r in list(F.info)[::9]: F.page(r)

class Pages(unittest.TestCase):
    def test_all_pages(self):
        for u in ('/', '/cook?q=zalm', '/recipe/' + SALMON, '/exact/baguette?ready=18:00', '/learn?q=prei', '/learn?kind=wild', '/learn/ingredients/salmon', '/learn/mixes/' + next(iter(K.mixes)).replace('/', '-'), '/learn/cuisines/thai', '/learn/methods/fry', '/surprise/salmon', '/week', '/me', '/read/catalogue/safety.md'): self.assertEqual(C.get(u).status_code, 200, u)
    def test_links_inside_a_page_open(self):
        import re
        for u in ('/learn/ingredients/salmon', '/learn/cuisines/thai', '/learn/methods/fry', '/learn/ingredients/nettle'):
            for l in set(re.findall(r'href="(/[^"]+)"', C.get(u).text)): self.assertEqual(C.get(l).status_code, 200, f'{u}: {l}')
    def test_other_names_only_when_told(self):
        from unittest.mock import patch
        import importlib, os; from app import web
        try:
            with patch.dict(os.environ, SOUS_CHEF_HOSTS='kitchen.example'): importlib.reload(web)
            c = TestClient(web.create(Kitchen(':memory:')), base_url='https://kitchen.example')
            self.assertEqual(c.get('/').status_code, 200); self.assertEqual(c.get('/', headers={'host': 'evil.example'}).status_code, 403)
            self.assertEqual(c.post('/stock', data={'name': 'zalm'}).status_code, 403); self.assertEqual(c.post('/stock', data={'name': 'zalm'}, headers={'origin': 'https://evil.example'}).status_code, 403)
            self.assertEqual(c.post('/stock', data={'name': 'zalm'}, headers={'origin': 'https://kitchen.example'}).status_code, 200); self.assertIn('salmon', c.app.state.kitchen.stock())
        finally: importlib.reload(web)
    def test_health_works_under_any_name(self): r = C.get('/healthz', headers={'host': '10.0.0.1:8017'}); self.assertEqual((r.status_code, r.text), (200, 'ok'))
    def test_only_this_computer(self):
        self.assertEqual(C.get('/', headers={'host': 'evil.example'}).status_code, 403)
        for o in ('http://evil.example', 'null', ''): self.assertEqual(C.post('/stock', data={'name': 'salmon'}, headers={'origin': o}).status_code, 403)
    def test_private_files_stay_closed(self):
        for f in ('%2e%2e/private/kitchen.db', 'private/ai.yaml', 'README.md', 'catalogue/%2e%2e/private/ai.yaml', 'catalogue/%2e%2e/app/web.py'): self.assertEqual(C.get('/read/' + f).status_code, 404, f)
    def test_no_way_out(self): self.assertTrue(C.post('/undo', data={'batch': 1, 'back': '//evil.example'}, follow_redirects=False).headers['location'].startswith('/?'))
    def test_text_is_not_html(self): self.assertNotIn('<script>alert', C.get('/cook', params={'q': '<script>alert(1)</script>'}).text)
    def test_add_cook_and_week(self):
        c = client(); r = c.post('/stock', data={'name': 'zalm, lemon, blorf'}); self.assertIn('blorf', r.text)
        c.post('/cooked', data={'recipe': SALMON, 'eaten': '1', 'servings': '4', 'used': ['salmon']}); self.assertEqual(c.app.state.kitchen.stock()['salmon'].level, 'medium'); self.assertIn('Protein', c.get('/week').text)

class Goals(unittest.TestCase):
    def test_portion_and_unknown(self):
        s = Kitchen(':memory:'); s.cooked('x', 'X', [('salmon', 400), ('dill', None)], [], 1, 4); w = goals.week(K, s); p = next(r for r in w['rows'] if r['id'] == 'protein')
        self.assertAlmostEqual(p['amount'], K.nutrition('salmon').values['protein'][1]); self.assertEqual((w['counted'], w['lines']), (1, 2))
    def test_unknown_portions_do_not_count(self): s = Kitchen(':memory:'); s.cooked('x', 'X', [('salmon', 400)], [], 1, None); self.assertEqual(goals.week(K, s)['rows'], [])

class Nudges(unittest.TestCase):
    def make(self, s): return nudges.of_the_day(K, F, s, {})
    def test_use_soon_wins(self): s = Kitchen(':memory:'); s.put('salmon', date=dt.date.today().isoformat()); self.assertEqual(self.make(s)['kind'], 'use_soon')
    def test_old_food_is_never_proposed(self): s = Kitchen(':memory:'); s.put('salmon', date='2020-01-01', date_kind='use_by'); n = self.make(s); self.assertTrue(n is None or n['kind'] != 'use_soon')
    def test_same_all_day(self): s = Kitchen(':memory:'); s.put('salmon'); self.assertEqual(self.make(s), self.make(s))
    def test_no_nutrient_advice_without_enough_meals(self): s = Kitchen(':memory:'); s.cooked('x', 'X', [('salmon', 400)], [], 1, 4); self.assertIsNone(nudges.MAKE['nutrient'](K, F, s, {}, [], None, {}))
    def test_never_weight_or_guilt(self):
        import inspect; words = inspect.getsource(nudges).split('KINDS =')[1].lower()
        for w in ('calorie', 'lose', 'diet', 'should', 'weight'): self.assertNotIn(w, words)

def script(*messages):
    """A pretend AI that says these things in turn, and remembers what it was told."""
    left, heard = list(messages), []
    async def send(m): heard.append([*m]); return left.pop(0) if left else {'content': 'ready'}
    send.heard = heard; return send
def call(name, **args): return {'content': '', 'tool_calls': [{'id': '1', 'function': {'name': name, 'arguments': json.dumps(args)}}]}
def dish(*steps): return call('propose_dish', title='Test', why='because', steps=list(steps))
STEP = {'id': 'crisp', 'method': 'fry', 'text': 'Fry it for 7 minutes at 180 °C', 'uses': [{'item': 'salmon', 'amount': '300 g'}]}

class AI(unittest.TestCase):
    def ask(self, *m, kitchen=None, question='use my salmon'): self.send = script(*m); return client(kitchen, self.send).post('/ask', data={'question': question}).json()
    def last(self): return json.loads(self.send.heard[-1][-1]['content'])
    def test_cards_come_from_code(self): r = self.ask(call('find_recipes', ingredients=['zalm']), {'content': 'Try the first one.'}); self.assertEqual(r['answer'], 'Try the first one.'); self.assertTrue(r['cards'])
    def test_numbers_without_source_go(self):
        r = self.ask({'content': 'Bake it 12 minutes at 200 °C.'}); self.assertNotRegex(r['answer'], r'\d'); self.assertEqual(r['removed'], 2)
        self.assertIn('145 °F', helper.without_source('until 145 °F', 'cook to 145 °F')[0]); self.assertNotIn('45', helper.without_source('45 °C', '145 °F')[0])
    def test_its_own_proposal_is_no_source(self): r = self.ask(dish(STEP), {'content': 'Fry 7 minutes.'}); self.assertNotIn('7', r['answer']); self.assertTrue(r['idea'])
    def test_unknown_ingredient_goes_back(self): r = self.ask(dish({**STEP, 'uses': [{'item': 'unicorn'}]})); self.assertIn('unicorn', self.last()['repair'][0]); self.assertIsNone(r['idea'])
    def test_allergy_goes_back(self):
        s = Kitchen(':memory:'); s.set('allergies', ['fish']); r = self.ask(dish(STEP), kitchen=s); self.assertIn('contains fish', self.last()['repair'][0]); self.assertIsNone(r['idea'])
    def test_wrong_calls_do_not_break_it(self):
        for m in (call('delete_everything'), call('_send', messages=[]), call('open_recipe', wrong=1), call('open_recipe', id='../../private/ai'), dish({'id': 'x'}), {'content': '', 'tool_calls': [{'id': '1', 'function': {'name': 'my_kitchen', 'arguments': '{{'}}]}):
            self.assertEqual(self.ask(m)['answer'], 'ready'); self.assertTrue({'error', 'repair'} & set(self.last()))
    def test_it_stops(self): r = self.ask(*[call('my_kitchen')] * 50); self.assertEqual(len(self.send.heard), helper.ROUNDS); self.assertIn('could not finish', r['answer'])
    def test_it_cannot_change_the_kitchen(self): s = Kitchen(':memory:'); s.put('salmon'); before = s.stock(); self.ask(call('my_kitchen'), dish(STEP), kitchen=s); self.assertEqual(s.stock(), before)
    def test_off(self):
        async def off(_): raise helper.Off('asleep')
        self.assertEqual(client(send=off).post('/ask', data={'question': 'x'}).json(), {'off': 'asleep'})

if __name__ == '__main__': unittest.main()
