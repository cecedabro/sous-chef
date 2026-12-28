"""A short food name inside another Dutch word: krab in krabbetjes. The wrong one goes, a real warning stays."""
import unittest

from app.logic.find import Finder
from engine import allergens
from engine.knowledge import Knowledge
from engine.words import Words

K = Knowledge()
F = Finder(K)
FIND = Words(K).find


def foods(recipe): return {o for l in F.lines[recipe] for o in l.options}


def words(recipe): return {a for a, in K.db.execute('SELECT points_to FROM recipe_word WHERE recipe_id = ?', (recipe,))}


class WordInWord(unittest.TestCase):
    def test_pea_soup_has_pork_ribs_and_no_crab(self):
        self.assertIn('pork-ribs', foods('nl/erwtensoep'))
        self.assertNotIn('crab', foods('nl/erwtensoep'))
        self.assertNotIn('crustacean', words('nl/erwtensoep'))
        self.assertLessEqual({'celery', 'meat'}, words('nl/erwtensoep'))
        self.assertEqual({FIND('krabbetjes'), FIND('krabbetje')}, {'pork-ribs'})

    def test_crab_is_still_crab(self):
        self.assertEqual(FIND('krab'), 'crab')
        self.assertIn('crustacean', words('nl/california-roll'))
        for word in ('krab', 'krabben', 'krabvlees', 'krabsticks', 'koningskrab', 'krabbetjes en krab'):
            self.assertIn('crustacean', allergens.named(word, 'nl'), word)

    def test_strips_are_no_roe_deer(self):
        for r in ('nl/foe-yong-hai', 'nl/burrito'):
            self.assertNotIn('roe-deer', foods(r))
        self.assertEqual((FIND('ree'), FIND('pruimpjes')), ('roe-deer', 'plum'))

    def test_not_the_food(self):
        for word, a in (('oesterzwammen', 'mollusc'), ('tacoschelpen', 'mollusc'), ('op kamertemperatuur', 'soy'), ('eekhoorntjesbrood', 'gluten'), ('ossenstaart', 'gluten'), ('tartaartjes', 'gluten'),
                        ('rommelkruid', 'milk'), ('kokosnootmelk', 'milk'), ('cassavemeel', 'gluten'), ('vruchtvlees', 'meat'), ('vleestomaten', 'meat')):
            self.assertNotIn(a, allergens.named(word, 'nl'), word)

    def test_the_warning_stays(self):
        for word, a in (('oesters', 'mollusc'), ('oestersaus', 'mollusc'), ('sint-jacobsschelpen', 'mollusc'), ('tempeh', 'soy'), ('verjaardagstaart', 'gluten'), ('brood', 'gluten'), ('garnalenpasta', 'crustacean'),
                        ('zalmstaart', 'fish'), ('melk', 'milk'), ('satésaus', 'peanut'), ('vlees', 'meat'), ('boekweitmeel', 'gluten'), ('palingworst', 'fish')):
            self.assertIn(a, allergens.named(word, 'nl'), word)


if __name__ == '__main__':
    unittest.main()
