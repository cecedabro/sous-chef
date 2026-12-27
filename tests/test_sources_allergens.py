"""The allergens of the most used ingredients, next to knowledge/allergen-checks.yaml."""
import sqlite3
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
C = yaml.safe_load((ROOT/'knowledge/allergen-checks.yaml').read_text(encoding='utf-8'))
DB = sqlite3.connect(f'file:{ROOT/"data/knowledge.db"}?mode=ro', uri=True)
MADE = {**C['contains'], **C['check_the_label']}


def ours(ingredient):
    return dict(DB.execute('SELECT allergen, level FROM allergen WHERE ingredient_id = ?', (ingredient,)))


class Allergens(unittest.TestCase):
    @classmethod
    def tearDownClass(cls): DB.close()

    def test_the_300_most_used_are_checked(self):
        top = [i for i, in DB.execute('SELECT ingredient_id FROM recipe_line_ingredient GROUP BY 1 ORDER BY count(DISTINCT recipe_id) DESC, 1 LIMIT 300')]
        self.assertEqual([i for i in top if i not in MADE and i not in C['not_on_the_list']], [])

    def test_the_same_as_the_ingredient_list(self):
        for i in C['not_on_the_list']:
            self.assertEqual(ours(i), {}, i)
        for i, said in MADE.items():
            self.assertEqual(set(ours(i)), set(said), i)

    def test_every_source_is_known(self):
        for i, said in MADE.items():
            for allergen, sources in said.items():
                self.assertLessEqual(set(sources), set(C['sources']), f'{i} {allergen}')
        for i, said in C['contains'].items():
            self.assertTrue(all(said.values()) and set(ours(i).values()) == {'contains'}, i)

    def test_every_stock_warns_for_the_same(self):
        """chicken-stock did not say what stock says"""
        for i, in DB.execute("SELECT id FROM ingredient WHERE id LIKE '%-stock'"):
            self.assertLessEqual({'celery', 'gluten'}, set(ours(i)), i)

    def test_nothing_stands_on_two_lists(self):
        self.assertFalse(set(C['not_on_the_list']) & set(MADE) | set(C['contains']) & set(C['check_the_label']))

    def test_a_kind_of_food_warns_for_what_its_family_may_contain(self):
        """white bread says gluten, and bread says the rest"""
        from engine.knowledge import Knowledge
        k = Knowledge()
        self.assertLessEqual({'nut', 'lupin', 'sesame', 'milk'}, {a for a, _ in k.allergens('white-bread')})
        self.assertIn('gluten', {a for a, _ in k.allergens('marinara-sauce')})
        k.db.close()

    def test_nothing_is_called_free(self):
        self.assertFalse({'free', 'free_from', 'safe'} & set(C))


if __name__ == '__main__':
    unittest.main()
