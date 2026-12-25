#!/usr/bin/env python3
"""Lines that once went wrong, or must never go wrong. Run: python3 tools/test_matcher.py"""
from build_knowledge import Matcher, load_list
M = Matcher(load_list()[1])
SURE = {
    "2 cloves garlic, minced": "garlic", "1 tsp ground cloves": "cloves", "1 lb boneless, skinless chicken breasts": "chicken-breast",
    "¾ cup half and half, lukewarm": "half-and-half", "1 or more jalapeño chiles": "jalapeno", "Juice of 2 limes": "lime-juice",
    "2 tbsp peanut butter": "peanut-butter", "1 cup coconut milk": "coconut-milk", "8 green chillies, chopped": "green-chili-pepper",
    "1 tsp baking soda": "baking-soda", "2 cups cornflour": "cornstarch", "⅛ teaspoon ground red pepper": "cayenne-pepper",
    "1 red pepper, sliced": "red-bell-pepper", "1 tbsp powdered mustard": "mustard-powder", "1 cup cream cheese": "cream-cheese",
    "¼ cup fat-free sour cream": "sour-cream", "2 tbsp fresh coriander": "cilantro", "2 tsp coriander": "coriander-seed"}
EITHER = {
    "½ cup butter or margarine": {"butter", "margarine"}, "2 cups chicken or vegetable broth": {"chicken-stock", "vegetable-stock"},
    "1 cup rice or bulgur": {"rice", "bulgur"}}
NOT_SURE = ["duck fat potatoes", "1 can pea soup", "¼ cup chopped carrot, celery, etc.", "4 oz cubanelle peppers", "1 cup cherry juice", "2 cups almond cookies"]
bad = []
for t, want in SURE.items():
    got = M.line(t)
    if got != ([want], "sure"): bad.append((t, want, got))
for t, want in EITHER.items():
    got = M.line(t)
    if set(got[0]) != want or got[1] != "sure": bad.append((t, want, got))
bad += [(t, "not sure", M.line(t)) for t in NOT_SURE if M.line(t)[1] == "sure"]
g = M.line("Vegetable, corn, or canola oil")[0]
if "mixed-vegetables" in g: bad.append(("Vegetable, corn, or canola oil", "an oil", g))
if "celery" not in M.line("¼ cup chopped carrot, celery, etc.")[0]: bad.append(("carrot, celery", "celery must be seen", None))
for b in bad: print("WRONG", b)
print(f"{len(SURE) + len(EITHER) + len(NOT_SURE) + 2 - len(bad)} good, {len(bad)} wrong"); raise SystemExit(bool(bad))
