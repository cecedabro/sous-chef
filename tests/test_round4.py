"""What the reviewers of round 4 found, so it does not come back. See docs/reviews/."""
import contextlib
import datetime as dt
import io
import re
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from fastapi.testclient import TestClient

from app.logic.find import Finder
from engine.recipe_text import minutes, total_minutes as minutes_of
from app.logic.kitchen import Kitchen
from app.pages.kitchen import place_of, with_date
from app.logic.tonight import time_of
from app.web import create
from engine import allergens, amounts, dutch, ingredient_page
from engine.knowledge import Knowledge
from engine.safety import Safety
from engine.scale import scale
from pipeline import check_links, fetch
from pipeline.build import for_readers

K = Knowledge()
F, S = Finder(K), Safety(K)
URL = 'http://localhost'
FULL = 'pasta, onion, garlic, tomato, cream, lemon, rice, potato, egg, leek, chicken breast, butter, flour'


def app():
    kitchen = Kitchen(':memory:')
    return TestClient(create(kitchen), base_url=URL, headers={'origin': URL}), kitchen


def dishes(html):
    return re.findall(r'name="dish" value="([^"]+)"', html)


class Dinner(unittest.TestCase):
    def test_no_baby_food_and_no_loose_parts(self):
        for r in ('k/kids-vegetable-puree', 'nl/vlaai', 'nl/lasagnebladen', 'nl/gevuld-ei', 't/toum-lebanese-garlic-sauce'):
            self.assertNotEqual(F.meal[r], 'dinner', r)

    def test_time_is_honest(self):
        self.assertEqual(minutes('bake for a couple hours'), 120)
        self.assertEqual(time_of(None, [('', 'Preheat the oven. Bake until golden.')], 0), (30, True))
        self.assertEqual(time_of(30, [('', 'Blanch 5 minutes'), ('', 'Bake 40 minutes')], 4), (45, True))
        self.assertEqual(time_of(60, [('', 'Bake 40 minutes')], 4), (60, False))
        self.assertEqual(time_of(None, [('', 'Grease a baking sheet and a roast pan')], 0), (1, True))

    def test_three_others_and_never(self):
        web, kitchen = app()
        first = dishes(web.post('/stock', data={'name': FULL}).text)
        self.assertEqual(len(first), 3)
        second = dishes(web.post('/others', data={'dish': first}).text)
        self.assertTrue(second)
        self.assertFalse(set(first) & set(second))
        self.assertNotIn(second[0], dishes(web.post('/others', data={'never': second[0]}).text))
        self.assertEqual(kitchen.get('never_dish'), [second[0]])

    def test_after_the_last_ones_the_first_come_back(self):
        web, _ = app()
        got = dishes(web.post('/stock', data={'name': FULL}).text)
        for _ in range(60):
            page = web.post('/others', data={'dish': got}).text
            got = dishes(page)
            self.assertTrue(got)
            if 'That was everything' in page:
                return
        self.fail('never ends')


class Adding(unittest.TestCase):
    TODAY = dt.date(2026, 12, 27)

    def test_dates(self):
        for text, name, day in (('zalm 29-12', 'zalm', '2026-12-29'), ('yoghurt tot 30 december', 'yoghurt', '2026-12-30'), ('melk tot 3/1', 'melk', '2027-01-03'), ('kip morgen', 'kip', '2026-12-28'),
                                ('sla 5 jan', 'sla', '2027-01-05'), ('wijn 2-1-2028', 'wijn', '2028-01-02')):
            self.assertEqual(with_date(text, self.TODAY), (name, dt.date.fromisoformat(day)), text)

    def test_what_is_no_date(self):
        for text in ('lemon 1/2', '2 eieren', 'feta 31-2', 'uien 3', 'cheese 48.5'):
            self.assertEqual(with_date(text, self.TODAY), (text, None))

    def test_fish_gets_use_by(self):
        web, kitchen = app()
        page = web.post('/stock', data={'name': 'zalm morgen, melk morgen'}).text
        stock = kitchen.stock()
        self.assertEqual((stock['salmon'].date_kind, stock['milk'].date_kind), ('use_by', 'best_before'))
        self.assertIn('salmon (until', page)

    def test_one_tap_for_a_typo(self):
        web, kitchen = app()
        page = web.post('/stock', data={'name': 'brocoli, spinazi'}).text
        self.assertIn('+ broccoli', page)
        page = web.post('/stock', data={'name': 'broccoli', 'rest': 'spinazi'}).text
        self.assertIn('+ spinach', page)
        self.assertIn('broccoli', kitchen.stock())

    def test_a_tin_is_not_in_the_fridge(self):
        self.assertEqual(place_of(K, 'canned-tomato'), 'cupboard')


class Leftovers(unittest.TestCase):
    def setUp(self):
        self.web, self.kitchen = app()
        self.web.post('/stock', data={'name': FULL})
        self.web.post('/cooked', data={'recipe': 'c/crispy-salmon', 'eaten': 1, 'servings': 4, 'left': 1})

    def test_eat_it(self):
        page = self.web.get('/').text
        self.assertIn('Left over: 1 portion of Crispy Salmon', page)
        self.assertIn('For tomorrow', page)
        meal = self.kitchen.get('leftovers')[0]['meal']
        self.web.post('/leftover', data={'meal': meal, 'eaten': 1})
        self.assertEqual(self.kitchen.get('leftovers'), [])
        one, two = (self.kitchen.eaten(m['id']) for m in self.kitchen.meals())
        self.assertEqual(one, two)
        self.assertTrue(one)

    def test_more_than_there_is(self):
        meal = self.kitchen.get('leftovers')[0]['meal']
        self.assertEqual(self.web.post('/leftover', data={'meal': meal, 'eaten': 3}).status_code, 400)

    def test_undo_the_meal(self):
        self.web.post('/undo', data={'batch': self.kitchen.meals()[0]['batch']})
        self.assertNotIn('Left over', self.web.get('/').text)


class Honest(unittest.TestCase):
    def test_an_empty_kitchen_explains_itself(self):
        page = app()[0].get('/').text
        self.assertIn('three dinners', page)
        self.assertNotIn('Idea for today', page)

    def test_the_button_buys_what_the_page_calls_missing(self):
        web, kitchen = app()
        web.post('/stock', data={'name': 'salmon, lemon, flour, egg, salt, pepper'})
        said = int(re.search(r'Put the (\d+) missing', web.get('/recipe/c/crispy-salmon?x=1').text)[1])
        web.post('/shopping/recipe', data={'recipe': 'c/crispy-salmon'})
        self.assertEqual(len(kitchen.shopping()), said)

    def test_people_are_not_guessed(self):
        page = app()[0].get('/recipe/c/crispy-salmon').text                 # E22: such a guess is too often wrong
        self.assertNotIn('our estimate', page)
        self.assertIn('Nutrition of the whole dish', page)

    def test_notes_of_wikidata_stay_there(self):
        for said, real in (('spice; for the species, use Q158468', None), ('part of an egg which feeds the developing embryo (for egg yolks from chickens specifically use Q14523825)', 'part of an egg which feeds the developing embryo'),
                           ('tree used for shade', 'tree used for shade')):
            self.assertEqual(for_readers(said), real)

    def test_dinners_are_not_a_whole_day(self):
        from app.logic import goals
        rows = [dict(id='energy-kcal', percent=27, limit=False, known=9), dict(id='calcium', percent=20, limit=False, known=9), dict(id='fibre', percent=9, limit=False, known=9), dict(id='iodine', percent=1, limit=False, known=9)]
        self.assertEqual([r['id'] for r in goals.on_the_low_side(dict(rows=rows, meals=5, lines=10, counted=9))], ['fibre'])



class Safe(unittest.TestCase):
    """The reviewer who looked for ways to get hurt"""
    def care(self, recipe):
        return ' '.join(t for l in F.lines[recipe] for o in l.options for t, _ in S.advice(o, line=l.text))

    def test_minced_steak_is_never_rose(self):
        for r in ('nl/duitse-biefstuk', 'b/barbecue-meatloaf', 'g/grilled-sliders', 'm/meatloaf-dinner'):
            self.assertNotIn('55 °C', self.care(r), r)
        self.assertIn('55 °C', ' '.join(t for t, _ in S.advice('beef-steak', line='2 steaks')))

    def test_dried_or_tinned_beans_keep_the_rule_for_dried(self):
        for r in ('nl/kidneybonen-met-gestoofde-groenten', 'nl/witte-bonenschotel'):
            self.assertIn('boil 30 minutes', self.care(r), r)

    def test_what_only_the_steps_say(self):
        for r, a in (('nl/peertjes-met-aardappelkoekjes-en-biefstuk', 'egg'), ('nl/japanse-fondue-voor-een-persoon', 'sesame'), ('nl/konijn-met-pruimen', 'mustard'), ('nl/veloutesaus', 'gluten'), ('nl/mosselen-au-gratin', 'fish'),
                     ('v/vegetable-spring-roll', 'soy'), ('i/indonesian-style-fried-rice', 'peanut'), ('c/creme-saint-honore', 'milk')):
            self.assertTrue(F.allergens(r, [a]), f'{r} {a}')
        self.assertFalse(F.fits('nl/sperzieboontjes-met-knoflook', 'vegan'))
        self.assertFalse(F.fits('nl/stamppot-zuurkool', 'vegetarian'))

    def test_words_that_only_look_like_it(self):
        for text in ('kokosmelk en bloemkool', 'vis de laurier eruit', 'een thee-ei', 'koekenpan', 'visueel'):
            self.assertEqual(allergens.named(text, 'nl'), set(), text)
        self.assertEqual(allergens.named('coconut milk, 1 butternut squash, in a cake pan'), set())
        self.assertEqual(allergens.named('peanut butter'), {'peanut'})

    def test_the_warning_of_the_writer_stays(self):
        page = app()[0].get('/recipe/nl/chocolademousse').text
        self.assertIn('The writer warns', page)


class Reading(unittest.TestCase):
    def test_which_ingredient(self):
        found = lambda r: {o for l in F.lines[r] for o in l.options}
        self.assertIn('smoked-salmon', found('nl/asperges-met-zalm'))
        self.assertIn('condensed-milk', found('nl/fudge'))
        self.assertLessEqual({'flour', 'butter', 'milk'}, found('nl/souffle'))
        self.assertNotIn('smelt', found('nl/cake'))
        self.assertIn('ice', found('nl/margarita'))
        self.assertIn('mixed-minced-meat', found('nl/vleesbrood'))
        self.assertNotIn('nl/categorieen', F.info)

    def test_how_much(self):
        for line, i, g in (('2 varkenslapjes van elk ± 100 g', 'pork', 200), ('4 koolvisfilets (±200 gram per stuk)', 'saithe', 800), ('2 x 150 g kipfilet', 'chicken-breast', 300), ('5 gepelde tenen knoflook', 'garlic', 15)):
            self.assertEqual(amounts.grams(K, i, line).grams, g, line)
        self.assertIsNone(amounts.grams(K, 'chicken-breast', '400 kipfilet'))

    def test_twice_as_much(self):
        for line, twice in (('300 á 400 g biefstuk', '600 á 800 g biefstuk'), ('5 a 6 eieren', '10 a 12 eieren'), ('Circa 300 g chocolade', 'Circa 600 g chocolade'), ('twee eieren', '4 eieren')):
            self.assertEqual(scale(line, 2), twice)

    def test_time_and_people(self):
        self.assertEqual(minutes_of('± 30 minutes bereiding + 1½ hours kooktijd'), 120)
        self.assertEqual(minutes_of('45 minutes (bereiden 15 minutes, bakken 30 minutes)'), 45)
        self.assertEqual(dutch.time('1 nacht + 40 minuten'), '8 hours + 40 minutes')
        self.assertEqual(dutch.time('01:30'), '90 minutes')


class Update(unittest.TestCase):
    """The reviewer who tried to keep the data fresh without help"""
    def test_another_form_does_not_stop_the_rest(self):
        said = io.StringIO()
        with mock.patch.object(fetch, 'get', return_value=b'<!DOCTYPE html>'), mock.patch.object(fetch, 'STAGING', Path(tempfile.mkdtemp())), contextlib.redirect_stdout(said):
            failed = fetch.main(['swedish-food-table', 'wikidata', 'dutch-cookbook'], take=False)
        self.assertEqual(len(failed), 3)
        self.assertIn('another form', said.getvalue())

    def test_a_file_without_its_meaning_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            new = Path(d)/'open-food-facts'
            shutil.copytree(fetch.SOURCES/'open-food-facts', new)
            f = new/'ingredients.txt.gz'
            f.write_bytes(fetch.packed(fetch.content(f).replace(b'allergens:en', b'allergen_list:en')))
            self.assertIn('allergens', ' '.join(fetch.sound('open-food-facts', new)))
        self.assertEqual(fetch.tables.SOURCES, fetch.SOURCES)

    def test_a_typo_in_a_safety_rule_stops_the_build(self):
        wrong = check_links.check_safety({'warn': [{'applies_to': ['elderbery', 'group:meet'], 'sources': ['rivn']}]}, {'rivm': {}}, {'elderberry'}, {'meat'})
        self.assertEqual(len(wrong), 3)
        self.assertIn('did you mean "elderberry"', wrong[0])

    def test_a_calculated_number_is_not_below(self):
        self.assertEqual(ingredient_page.amount(('Salt', 2.5, 'g', 'calculated')), '2.5 g (calculated)')
        self.assertEqual(ingredient_page.amount(('Salt', 2.5, 'g', 'below')), 'below 2.5 g')

    def test_a_claim_leads_to_the_record(self):
        for i, what in (('cockle', 'allergen'), ('light-soy-sauce', 'vegan')):
            record, url = K.db.execute('SELECT record, url FROM claim WHERE ingredient_id = ? AND what = ? AND source_id = ?', (i, what, 'open-food-facts')).fetchone()
            self.assertIn(' > ', record)
            self.assertTrue(url)
        self.assertEqual(K.db.execute("SELECT count(*) FROM claim WHERE source_id <> 'our own draft' AND url IS NULL").fetchone()[0], 0)


if __name__ == '__main__':
    unittest.main()
