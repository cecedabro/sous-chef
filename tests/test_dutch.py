"""The Dutch cookbook: read as it was written, and safe for somebody with an allergy."""
import json
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from app.logic import goals
from app.logic.find import Finder
from engine.recipe_text import minutes, servings
from app.logic.kitchen import Kitchen
from app.logic.tonight import Tonight
from app.web import create
from engine import allergens, amounts, dutch
from engine.knowledge import Knowledge
from pipeline import dutchcookbook as book

K = Knowledge()
F = Finder(K)
DUTCH = [r for r, x in F.info.items() if x['language'] == 'nl']


class Words(unittest.TestCase):
    def test_amounts(self):
        for line, said in (('een halve citroen', '1/2 citroen'), ('2 eetlepels olie', '2 tablespoon olie'), ('4 à 5 grote uien', '4 to 5 large uien'), ('3 teentjes knoflook', '3 clove knoflook'), ('ongeveer 200 gram meel', '200 gram meel')):
            self.assertEqual(dutch.amount(line).split(), said.split(), line)

    def test_an_english_line_stays(self):
        for line in ('2 cups flour', '1 large egg', '1 pound beef', 'Salt to taste', '3 cloves garlic'):
            self.assertEqual(dutch.amount(line), line)

    def test_grams(self):
        for i, line, g in (('onion', '2 kleine uien', 140), ('garlic', '3 teentjes knoflook', 9), ('beef', '600 g runderriblappen', 600), ('chickpea', '1 blik kikkererwten', 253)):
            w = amounts.grams(K, i, line)
            self.assertIsNotNone(w, line)
            self.assertAlmostEqual(w.grams, g, delta=g * .2, msg=line)

    def test_times(self):
        for text, m in (('Laat het vlees 2,5 uur stoven', 150), ('nog een half uur koken', 30), ('drie kwartier', 45), ('anderhalf uur', 90), ('10 à 15 minuten bakken', 10), ('een kwartier', 15)):
            self.assertEqual(minutes(text), m, text)

    def test_people(self): self.assertEqual([servings(x) for x in ('4 personen', '4 à 5', '4', '3 liter')], [4, 4, 4, None])


class Recipes(unittest.TestCase):
    def test_there_they_are(self):
        self.assertGreater(len(DUTCH), 500)
        for r in ('nl/hachee', 'nl/erwtensoep', 'nl/stamppot-boerenkool', 'nl/hutspot'):
            self.assertIn(r, F.info)

    def test_hachee(self):
        got = {o for l in F.lines['nl/hachee'] for o in l.options}
        self.assertLessEqual({'butter', 'flour', 'onion', 'bay-leaf', 'cloves', 'juniper-berry', 'vinegar'}, got)

    def test_most_is_understood(self):
        lines = [l for r in DUTCH for l in F.lines[r]]
        self.assertGreater(sum(l.sure for l in lines) / len(lines), .8)

    def test_files_are_what_the_source_makes(self):
        before = {f.name: f.read_bytes() for f in book.OUT.iterdir()}
        with tempfile.TemporaryDirectory() as folder:                          # not in the real one: other tests read it at the same time
            book.convert(out=Path(folder)/'nl')
            self.assertEqual(before, {f.name: f.read_bytes() for f in (Path(folder)/'nl').iterdir()})

    def test_it_says_where_it_comes_from(self):
        for line in (book.OUT/'index.jsonl').open(encoding='utf-8'):
            r = json.loads(line)
            self.assertTrue(r['source'].startswith('https://nl.wikibooks.org/wiki/Kookboek/'))


class Allergy(unittest.TestCase):
    def test_inside_a_word(self):
        for word, a in (('roomboter', 'milk'), ('kaassaus', 'milk'), ('pindakaas', 'peanut'), ('garnalen', 'crustacean'), ('2 eieren', 'egg'), ('1 ei', 'egg'), ('amandelspijs', 'nut'), ('volkorenmeel', 'gluten'), ('tahin', 'sesame')):
            self.assertIn(a, allergens.named(word, 'nl'), word)

    def test_no_dish_with_the_word_is_proposed(self):
        words = {'milk': ('melk', 'boter', 'kaas', 'room'), 'egg': ('eieren', ' ei ', 'eidooier'), 'nut': ('walno', 'hazelno', 'amandel'), 'fish': ('zalm', 'haring', 'tonijn'), 'gluten': ('bloem', 'brood')}
        for allergen, some in words.items():
            for r in DUTCH:
                text = ' '.join([F.info[r]['title'], *(l.text for l in F.lines[r])]).lower()
                text = allergens.NOT_DUTCH.sub(' ', text)                        # coconut milk is no milk
                if any(w in f' {text} ' for w in some):
                    self.assertTrue(F.allergens(r, [allergen]), f'{r} {allergen}')


class Pages(unittest.TestCase):
    def test_every_dutch_page_opens(self):
        web = TestClient(create(Kitchen(':memory:')), base_url='http://localhost')
        for r in DUTCH[::12]:
            self.assertEqual(web.get(f'/recipe/{r}?x=2').status_code, 200, r)
        self.assertIn('in Dutch', web.get('/recipe/nl/hachee').text)
        self.assertIn('Stamppot', web.get('/cook?q=stamppot').text)


if __name__ == '__main__':
    unittest.main()
