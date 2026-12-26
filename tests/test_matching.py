"""Lines that once went wrong, or must never go wrong."""
import unittest
from engine.matching import Matcher, load_list
M = Matcher(load_list()[1])
SURE = {
    "100 g chicken skin": "chicken-skin", "2 oz salmon roe": "salmon-roe", "1 cup cherry juice": "cherry-juice", "4 ea. (24 ounces) wild salmon fillets with skin on one side": "salmon", "24 oz skin-on Coho salmon filets": "salmon",
    "2 cloves garlic, minced": "garlic", "1 tsp ground cloves": "cloves", "1 lb boneless, skinless chicken breasts": "chicken-breast",
    "¾ cup half and half, lukewarm": "half-and-half", "1 or more jalapeño chiles": "jalapeno", "Juice of 2 limes": "lime-juice",
    "2 tbsp peanut butter": "peanut-butter", "1 cup coconut milk": "coconut-milk", "8 green chillies, chopped": "green-chili-pepper",
    "1 tsp baking soda": "baking-soda", "2 cups cornflour": "cornstarch", "⅛ teaspoon ground red pepper": "cayenne-pepper",
    "1 red pepper, sliced": "red-bell-pepper", "1 tbsp powdered mustard": "mustard-powder", "1 cup cream cheese": "cream-cheese",
    "¼ cup fat-free sour cream": "sour-cream", "2 tbsp fresh coriander": "cilantro", "2 tsp coriander": "coriander-seed"}
EITHER = {
    "½ cup butter or margarine": {"butter", "margarine"}, "2 cups chicken or vegetable broth": {"chicken-stock", "vegetable-stock"},
    "1 cup rice or bulgur": {"rice", "bulgur"}}
NOT_SURE = ["100 g chicken crackling", "2 oz salmon mousse", "duck fat potatoes", "1 can pea soup", "¼ cup chopped carrot, celery, etc.", "4 oz cubanelle peppers", "1 cup cherry compote", "2 cups almond cookies"]

class MatcherTest(unittest.TestCase):
    def test_sure(self):
        for text, want in SURE.items():
            with self.subTest(text): self.assertEqual(M.line(text), ([want], 'sure'))
    def test_either(self):
        for text, want in EITHER.items():
            with self.subTest(text): got = M.line(text); self.assertEqual((set(got[0]), got[1]), (want, 'sure'))
    def test_not_sure(self):
        for text in NOT_SURE:
            with self.subTest(text): self.assertNotEqual(M.line(text)[1], 'sure')
    def test_lists(self):
        self.assertNotIn('mixed-vegetables', M.line('Vegetable, corn, or canola oil')[0])
        self.assertIn('celery', M.line('¼ cup chopped carrot, celery, etc.')[0])
