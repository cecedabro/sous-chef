"""The pipeline: names, links, lineage. Values were read by hand in the original files."""
import json
import tempfile
import unittest
from pathlib import Path

from engine.dossier import dossier
from engine.encyclopedia import Encyclopedia
from engine.knowledge import Knowledge
from engine.methods import Methods
from engine.safety import Safety
from pipeline import cards, fetch, guides, link, names, quality, tables

K = Knowledge()
KNOWN = names.index(K.aliases)


class Names(unittest.TestCase):
    def test_a_state_is_not_the_name(self):
        self.assertEqual(names.find('Spinach, raw', KNOWN), ('spinach', 'raw'))
        self.assertEqual(names.find('Sweet potato baked', KNOWN), ('sweet-potato', 'cooked'))

    def test_another_food_is_not_the_food(self):
        for food in ('Potato crisps', 'Mackerel in tomato sauce', 'Apple juice drink', 'Tomato soup'):
            hit = names.find(food, KNOWN)
            self.assertNotIn(hit and hit[0], ('potato', 'mackerel', 'apple', 'tomato'), food)


class Links(unittest.TestCase):
    def food(self, **values):
        return type('Food', (), {'values': {n.replace('_', '-'): (v, None) for n, v in values.items()}})

    def test_numbers_that_do_not_fit(self):
        herb, sweet = self.food(energy_kcal=43, water=86), self.food(energy_kcal=395, water=1)
        self.assertIn('energy-kcal', link.odd(sweet, [herb]))
        self.assertIsNone(link.odd(self.food(energy_kcal=50, water=84), [herb]))

    def test_hand_wins_and_never_is_never(self):
        never = {(r['table'], r['food_code'], r['ingredient']) for r in link.read(cards.LINKS/'never.csv')}
        for f in (cards.LINKS/'auto').glob('*.csv'):
            hand = {(i, state) for i, state, _, _ in link.by_hand(f.stem)} if (cards.LINKS/f.name).exists() else set()
            for r in link.read(f):
                self.assertNotIn((f.stem, r['food_code'], r['ingredient']), never)
                self.assertNotIn((r['ingredient'], r['state']), hand)


class Lineage(unittest.TestCase):
    def test_every_claim_has_a_source(self):
        known = set(K.cards) | {'our own draft'}
        self.assertEqual([r for r in K.db.execute('SELECT DISTINCT source_id FROM claim') if r[0] not in known], [])

    def test_the_claim_leads_to_the_record(self):
        c = [c for c in K.claims('leek') if c['source'] == 'ciqual']
        self.assertTrue(c and all(x['record'] for x in c))

    def test_america_only_when_europe_has_nothing(self):
        for i in list(K.names)[::7]:
            n = K.nutrition(i)
            if n and n.source == 'usda-sr-legacy' and n.note == 'same food':
                others = K.db.execute("SELECT code FROM nutrition_link JOIN nutrition_food USING (code) JOIN nutrition_value USING (code) WHERE ingredient_id = ? AND state = ? AND match = 'same' AND nutrient = 'energy-kcal' AND source_id != 'usda-sr-legacy'", (i, n.state)).fetchall()
                self.assertEqual(others, [], i)

    def test_cards_are_complete_and_files_untouched(self):
        self.assertEqual([p for f in cards.SOURCES.glob('*/source.yaml') for p in cards.problems(f.parent, __import__('yaml').safe_load(f.read_text()))], [])

    def test_nothing_impossible(self):
        self.assertEqual(quality.check()[1], [])


class Dossiers(unittest.TestCase):
    BOOK = Encyclopedia(K, Safety(K), Methods())

    def test_every_ingredient_opens(self):
        for i in list(K.names)[::5]:
            d = dossier(self.BOOK, i, {'protein': [50, 'g', 'Protein']})
            self.assertTrue(d.name)

    def test_unknown_is_not_zero(self):
        d = dossier(self.BOOK, 'salmon', {})
        shown = {r['id'] for rows in d.nutrients.values() for r in rows}
        self.assertEqual(shown, set(d.nutrition.values) - {'energy-kj'})


class Swaps(unittest.TestCase):
    def test_the_sentence_is_really_there(self):
        pages = ' '.join(f.read_text(encoding='utf-8') for f in (cards.ROOT/'catalogue/ingredients').glob('*.md'))
        squeeze = lambda t: ''.join(c for c in t.lower() if c.isalnum())
        text = squeeze(__import__('re').sub(r'\]\([^)]*\)', ']', pages))
        for a, b, said, _ in K.db.execute("SELECT from_id, to_id, effect, url FROM substitute WHERE source_id = 'wikibooks'"):
            self.assertIn(squeeze(said)[:60], text, (a, b))


class Fetching(unittest.TestCase):
    def test_a_broken_file_is_refused(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)/'ciqual'
            folder.mkdir()
            (folder/'ciqual-2025-en.xlsx').write_bytes(b'not a table')
            self.assertTrue(fetch.sound('ciqual', folder))


class LineBreaks(unittest.TestCase):
    """The French table got line breaks inside names, and cooked quinoa lost its numbers."""
    def test_no_food_name_has_one(self):
        from pipeline import tables
        for name in ('ciqual', 'swiss-food-table', 'cofid'):
            for food in tables._ALL[name]():
                self.assertNotIn('\n', food.name)


if __name__ == '__main__':
    unittest.main()
