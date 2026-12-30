"""Which dishes are soup, and how the search box finds them"""
import unittest

from app.logic.filters import Filters, Wish
from app.logic.find import Finder
from app.logic.kitchen import Kitchen
from engine.knowledge import Knowledge
from engine.recipe_text import is_soup, meal_of

K = Knowledge()
FINDER = Finder(K)
F = Filters(FINDER)
SOUP, OTHER = 'Soup recipes', 'Meat recipes'


def titles(typed):
    want, rest, either = FINDER.asked(typed)
    return [h.title for h in FINDER.find({}, want=want, text=' '.join(rest), either=either, limit=None)]


class Soup(unittest.TestCase):
    def test_what_is_a_soup(self):
        for category, title in ((SOUP, 'Ukrainian Borscht'), (SOUP, 'Gazpacho'), (SOUP, 'Stracciatella I'), (SOUP, 'Stevige kippensoep'), ('Thai recipes', 'Tom Kha Kai'), ('Clam recipes', 'New England Clam Chowder'),
                                (None, 'Pompoensoep'), ('Pasta recipes', 'Agnolotti Pasta Soup (Agnolotti in Brodo)'), (SOUP, 'Ofe Owerri')):
            self.assertTrue(is_soup(category, title), title)
        for category, title in ((SOUP, 'Dibi (Senegalese Grilled Meat)'), (SOUP, 'Bread with Tomato Sauce (Pappa al Pomodoro)'), (SOUP, 'Eru And Water Fufu'), (SOUP, 'Mergballetjes'), (SOUP, 'Brodo'), (SOUP, 'Chicken Broth II'),
                                ('Broth and stock recipes', 'Dashi (Japanese Soup Stock)'), ('Noodle recipes', 'Noodles for Soup'), ('Meat recipes', 'Soepbal'), ('Sauce recipes', 'Velouté Sauce'), (OTHER, 'Beef Stew')):
            self.assertFalse(is_soup(category, title), title)

    def test_a_soup_is_dinner(self):
        self.assertEqual({meal_of(None, 'Hot and Sour Soup'), meal_of('Stock recipes', 'Consommé'), meal_of(SOUP, 'Pasta Soup for Kids')}, {'dinner'})

    def test_soup_and_soep_find_the_same_soups(self):
        both = titles('soup')
        self.assertEqual(both, titles('soep'))
        self.assertGreater(len(both), 200)
        for title in ('Tomatensoep', 'Ukrainian Borscht', 'Tom Kha Kai', 'French Onion Soup'):
            self.assertIn(title, both)
        for title in ('Dibi (Senegalese Grilled Meat)', 'Brodo'):
            self.assertNotIn(title, both)

    def test_with_an_ingredient(self):
        self.assertEqual(FINDER.asked('tomato soup'), (['tomato'], ['soup'], False))
        self.assertEqual(FINDER.asked('tomatensoep'), (['tomato'], ['soup'], False))
        some = titles('tomatensoep')
        self.assertEqual(some, titles('tomato soup'))
        self.assertEqual(some[0], 'Tomatensoep')                               # what is called after the food comes first
        self.assertLess(len(some), len(titles('soup')))
        self.assertTrue(all(h in titles('soup') for h in some))
        self.assertIn('Stevige kippensoep', titles('chicken soup')[:5])

    def test_a_recipe_line_is_not_read_this_way(self):
        self.assertEqual(FINDER.read('1 can tomato soup')[0], ['tomato-soup'])

    def test_ramen_is_the_dish(self):
        self.assertEqual(titles('ramen')[0], 'Tonkotsu Ramen')
        self.assertEqual(FINDER.asked('ramen noodles'), (['ramen-noodle'], [], False))

    def test_the_filter_and_a_quick_pick(self):
        found = F.find([], Wish(dish='soup'))
        self.assertEqual(sorted(h.title for h in found.hits), sorted(titles('soup')))
        self.assertEqual(F.counts([], Wish())['dish']['soup'].shown, len(found.hits))
        kitchen = Kitchen(':memory:')
        self.assertEqual(F.pick({'dish': 'soup'}, kitchen).wish.dish, 'soup')
        self.assertEqual(F.pick({'dish': 'pudding'}, kitchen).gone, ('dish: pudding',))
        with self.assertRaises(ValueError):
            Wish(dish='pudding')


if __name__ == '__main__':
    unittest.main()
