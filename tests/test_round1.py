"""Mistakes that readers found on 27 December 2026 (docs/reviews/2026-12-27-round-1.md). Each has a test, so it cannot come back."""
import concurrent.futures
import datetime as dt
import http.client
import shutil
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from app import find
from app.kitchen import Kitchen
from app.web import create
from engine.words import Words
from engine.amounts import grams, nutrition
from engine.scale import scale
from pipeline import fetch, tables

URL = 'http://127.0.0.1:8017'
SALMON = 'g/grilled-salmon-with-lemon-butter-sauce'


def client(kitchen=None):
    return TestClient(create(kitchen or Kitchen(':memory:'), None), base_url=URL, headers={'origin': URL})


C = client()
K, F = C.app.state.k, C.app.state.finder


def ago(days):
    return (dt.date.today() - dt.timedelta(days=days)).isoformat()


class Safety(unittest.TestCase):
    def test_low_keeps_the_use_by_date(self):
        c = client()
        c.post('/stock', data={'name': 'salmon', 'place': 'fridge', 'date': ago(1), 'date_kind': 'use_by'})
        c.post('/stock', data={'ingredient': 'salmon', 'level': 'low', 'place': 'fridge'})
        x = c.app.state.kitchen.stock()['salmon']
        self.assertEqual((x.level, x.date_kind, x.date), ('low', 'use_by', ago(1)))
        self.assertIn('Do not eat it', c.get('/').text)

    def test_past_its_date_is_not_in_time(self):
        c = client()
        c.app.state.kitchen.put('salmon', place='fridge', date=ago(1), date_kind='use_by')
        self.assertNotIn('in time', c.get('/cook').text)

    def test_every_choice_counts_for_an_allergy(self):
        for r in ('a/almond-fudge-brownies',):
            self.assertTrue(F.allergens(r, ['nut']), r)
        peanut = [r for r in F.info if 'peanut' in K.titles[r].lower()]
        self.assertEqual([r for r in peanut if not F.allergens(r, ['peanut'])], [])

    def test_time_per_weight_is_no_timer(self):
        self.assertIsNone(find.minutes('Roast for 20 minutes per 450 g'))
        self.assertEqual(find.minutes('Simmer for 1.5 hours'), 90)


class Together(unittest.TestCase):
    def test_many_pages_at_once(self):
        with tempfile.TemporaryDirectory() as d:
            c = client(Kitchen(Path(d)/'kitchen.db'))
            c.app.state.kitchen.put('salmon')
            pages = ['/', '/cook?q=zalm', '/recipe/' + SALMON, '/week', '/learn/ingredients/salmon'] * 16
            with concurrent.futures.ThreadPoolExecutor(8) as pool:
                self.assertEqual({r.status_code for r in pool.map(c.get, pages)}, {200})

    def test_a_kitchen_of_an_older_version(self):
        with tempfile.TemporaryDirectory() as d:
            db = sqlite3.connect(Path(d)/'kitchen.db')
            db.execute('CREATE TABLE shopping (id INTEGER PRIMARY KEY, at TEXT NOT NULL, ingredient TEXT, text TEXT NOT NULL, recipe TEXT)')
            db.execute("INSERT INTO shopping (at, text) VALUES ('2026-12-01', 'soap')")
            db.commit(); db.close()
            for _ in range(2):
                self.assertEqual([(x['text'], x['amount']) for x in Kitchen(Path(d)/'kitchen.db').shopping()], [('soap', '')])

    def test_too_much_at_once(self):
        self.assertEqual(C.post('/stock', data={'name': 'x' * 200_000}).status_code, 413)

    def test_strange_input(self):
        for u in ('/cook?q=a&most=²', '/cook?minutes=99999999999', '/cook?page=-3', '/idea/99999999999999999999', '/exact/baguette?ready=29:00', '/recipe/' + SALMON + '?x=-1'):
            self.assertLess(C.get(u).status_code, 500, u)
        self.assertEqual(C.get('/read/%00').status_code, 404)
        self.assertEqual(C.get('/', headers={'host': '['}).status_code, 403)


class Kitchens(unittest.TestCase):
    def test_undo_of_food_keeps_the_meal(self):
        s = Kitchen(':memory:')
        s.cooked('x', 'X', [('salmon', 500)], [], 1, 2)
        s.undo(s.put('lemon'))
        self.assertEqual(len(s.meals(7)), 1)

    def test_bought_and_undo(self):
        c = client()
        kitchen = c.app.state.kitchen
        c.post('/shopping', data={'name': 'uien, toilet paper'})
        ids = [str(x['id']) for x in kitchen.shopping()]
        r = c.post('/shopping/bought', data={'item': ids})
        self.assertIn('Off the list: toilet paper', r.text)
        self.assertEqual((list(kitchen.stock()), kitchen.shopping()), (['onion'], []))
        batch = kitchen.db.execute('SELECT max(batch) FROM event').fetchone()[0]
        c.post('/undo', data={'batch': batch})
        self.assertEqual((kitchen.stock(), len(kitchen.shopping())), ({}, 2))

    def test_correct_a_meal(self):
        c = client()
        kitchen = c.app.state.kitchen
        c.post('/cooked', data={'recipe': SALMON, 'eaten': '1', 'servings': '4', 'day': ago(1)})
        m = kitchen.meals(7)[0]
        c.post('/meal', data={'meal': m['id'], 'eaten': '2', 'servings': '4', 'day': ago(2)})
        self.assertEqual((kitchen.meals(7)[0]['eaten'], kitchen.meals(7)[0]['day']), (2, ago(2)))
        c.post('/meal', data={'meal': m['id'], 'forget': '1'})
        self.assertEqual(kitchen.meals(7), [])

    def test_plan_gives_one_list_with_amounts(self):
        c = client()
        kitchen = c.app.state.kitchen
        kitchen.put('salmon')
        c.post('/plan', data={'recipe': SALMON, 'factor': '2'})
        c.post('/plan/shop')
        listed = {x['ingredient']: x['amount'] for x in kitchen.shopping()}
        self.assertNotIn('salmon', listed)
        self.assertTrue(listed['lemon'])
        self.assertIn('Grilled Salmon', c.get('/shopping').text)
        self.assertEqual(c.post('/plan', data={'recipe': 'no/such'}).status_code, 400)


class Reading(unittest.TestCase):
    def test_what_people_type(self):
        w = Words(K)
        for text, want in (('3 uien', 'onion'), ('500 g gehakt', 'ground-meat'), ('2 blikjes tonijn', 'canned-tuna'), ('pakje boter', 'butter'), ('zalmfilet', 'salmon'), ('druiven', 'grape'), ('eggs', 'egg')):
            got = w.find(text)
            self.assertTrue(got == want or got in ('tuna', 'ground-beef'), f'{text}: {got}')
        self.assertIsNone(w.find('blorf'))

    def test_scale(self):
        self.assertEqual((scale('1 egg', .5), scale('2-3 onions', 2)), ('½ egg', '4-6 onions'))


class Numbers(unittest.TestCase):
    def test_less_than_is_not_the_amount(self):
        n = K.nutrition('red-wine').values['salt']
        self.assertEqual(n[3], 'below')
        self.assertEqual(nutrition(K, [('red-wine', 240)])['salt'][1], 0)

    def test_a_wing_is_no_chicken(self):
        self.assertIsNone(grams(K, 'chicken-wing', '12 chicken wings'))



class Update(unittest.TestCase):
    """What happens when a maker is offline, or sends something else"""

    def test_no_answer_is_said_and_the_rest_goes_on(self):
        for error in (OSError('offline'), http.client.IncompleteRead(b'')):
            with patch('urllib.request.urlopen', side_effect=error), patch.object(fetch, 'WAIT', 0), patch('builtins.print') as out:
                failed = fetch.main(['agribalyse', 'flavorgraph'])
            self.assertEqual(failed, ['agribalyse', 'flavorgraph'])
            self.assertIn('Not renewed', str(out.call_args_list))

    def test_a_web_page_is_no_data(self):
        with tempfile.TemporaryDirectory() as d:
            new = Path(d)/'flavorgraph'
            shutil.copytree(fetch.SOURCES/'flavorgraph', new)
            f = next(x for x in new.iterdir() if x.suffix not in ('.yaml', '.md'))
            f.write_bytes(fetch.packed(b'<!DOCTYPE html><p>moved') if f.suffix == '.gz' else b'<!DOCTYPE html><p>moved')
            self.assertTrue(fetch.sound('flavorgraph', new))

    def test_a_lost_nutrient_is_seen(self):
        real = tables.READERS['swedish-food-table']

        def without_protein():
            for food in real():
                if tables.SOURCES != fetch.SOURCES:
                    food.values.pop('protein', None)
                yield food
        with tempfile.TemporaryDirectory() as d, patch.dict(tables.READERS, {'swedish-food-table': without_protein}):
            new = Path(d)/'swedish-food-table'
            shutil.copytree(fetch.SOURCES/'swedish-food-table', new)
            self.assertIn('values of protein', ' '.join(fetch.sound('swedish-food-table', new)))
