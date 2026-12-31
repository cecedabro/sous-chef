"""knowledge/search-words.yaml: other names of dishes and everyday words, for the search box"""
import json
import unittest
from pathlib import Path

import yaml

from app.logic.filters import Wish
from engine.knowledge import DB, Knowledge
from engine.matching import fold, words
from engine.recipe_text import MEALS

ROOT = Path(__file__).resolve().parent.parent
FILE = yaml.safe_load((ROOT/'knowledge/search-words.yaml').read_text(encoding='utf-8'))
WIKIDATA = json.loads((ROOT/'data/sources/wikidata/dishes.json').read_text(encoding='utf-8'))


@unittest.skipUnless(DB.exists(), 'no database')
class SearchWordsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.shown = [(x['title'], set(words(x['title']))) for x in Knowledge().recipe_info().values() if x['quality'] != 'C']

    def found(self, titles, never=()):
        has = lambda some, there: any(set(words(p)) <= there for p in some)
        return [t for t, there in self.shown if has(titles, there) and not has(never, there)]

    def test_every_dish_and_word_finds_a_dish(self):
        for x in FILE['dishes']:
            self.assertTrue(self.found(x['titles'], x.get('not', ())), x['id'])
        for x in FILE['words']:
            if 'titles' in x:
                self.assertTrue(self.found(x['titles']), x['names'])

    def test_a_name_means_one_thing(self):
        ids = [x['id'] for x in FILE['dishes']]
        self.assertEqual(len(ids), len(set(ids)))
        for part in ('dishes', 'words'):
            names = [n for x in FILE[part] for n in x['names']]
            self.assertEqual(len(names), len(set(names)), part)
            self.assertTrue(all(n == n.lower() for n in names), part)

    def test_every_name_has_a_source_or_is_marked_by_hand(self):
        for x in FILE['dishes']:
            item = WIKIDATA[x['wikidata']] if 'wikidata' in x else {}
            there = {fold(n).lower() for some in item.values() for n in (some['name'], *some['also']) if n}
            for n in x['names']:
                self.assertTrue(n in x.get('hand', ()) or fold(n).lower() in there, f'{x["id"]}: {n}')
        for x in FILE['words']:
            self.assertEqual(x['from'], 'hand', x['names'])

    def test_every_fact_is_one_we_can_filter_on(self):
        meals, k = {*MEALS['meals'], 'dinner'}, Knowledge()
        cuisines = set(k.every_cuisine) | {g for rows in k.places.values() for r in rows for g in r[3:5]}
        for x in FILE['words']:
            self.assertEqual(('is' in x) + ('titles' in x), 1, x['names'])
            fact = dict(x.get('is', {}))
            meal = fact.pop('meal', None)
            self.assertIn(meal, (None, *meals), x['names'])
            Wish(**fact)                                        # raises for a filter that does not exist
            self.assertTrue(all(isinstance(v, (str, int)) for v in fact.values()), x['names'])      # one value each: the search takes no lists
            self.assertIn(fact.get('cuisine', 'italian'), cuisines, x['names'])

    def test_the_examples_of_the_plan(self):
        names = {n: x for x in FILE['dishes'] for n in x['names']}
        self.assertIn('Boeuf Bourguignon', self.found(names['beef burgundy']['titles']))
        self.assertEqual(names['pannenkoek'], names['pancake'])
        said = {n: x for x in FILE['words'] for n in x['names']}
        self.assertEqual(said['snel']['is'], {'minutes': 30})
        self.assertEqual(said['italiaans']['is'], {'cuisine': 'italian'})
        self.assertEqual(said['ontbijt']['is'], {'meal': 'breakfast'})
        self.assertIn('Christmas Cake', self.found(said['kerst']['titles']))


if __name__ == '__main__':
    unittest.main()
