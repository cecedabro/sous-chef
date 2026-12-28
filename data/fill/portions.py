"""How well does the normal portion of a dish (knowledge/portions.yaml) tell for how many people a recipe is? Tested on the recipes that say it themselves. Run after a build: .venv/bin/python data/fill/portions.py"""
import collections
import statistics
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
from app.logic.find import Finder
from engine import portion
from engine.knowledge import Knowledge
from engine.recipe_text import servings

DISHES = yaml.safe_load((ROOT/'knowledge/portions.yaml').read_text(encoding='utf-8'))['dishes']
KIND = {c: name for name, d in DISHES.items() for c in d['categories']}
LIQUID = {'water', 'stock', 'chicken-stock', 'beef-stock', 'vegetable-stock', 'fish-stock', 'milk', 'coconut-milk'}
FACTOR = 1.5


def weight(k, page):
    """Grams of the whole dish, or None when something heavy has no weight"""
    lines = page['lines']
    _, counted, total, heavy = portion.of_recipe(k, lines)
    if heavy or not counted or counted * 2 < total or any(l.options and not w and set(l.options) & LIQUID for l, w in lines):
        return None
    return sum(portion.on_the_plate(k, l, w) for l, w in lines if portion.counts(k, l, w))


def test():
    """-> {kind: [(people by the portion, people by the recipe, grams per person)]}, {kind: how many recipes do not say it}"""
    k = Knowledge()
    finder = Finder(k)
    tested, new = collections.defaultdict(list), collections.Counter()
    for recipe, info in finder.info.items():
        kind = KIND.get(info['category'])
        if not kind or not (grams := weight(k, finder.page(recipe))):
            continue
        people = servings(info['servings'])
        if people:
            tested[kind].append((grams / DISHES[kind]['grams'], people, grams / people))
        else:
            new[kind] += 1
    return tested, new


def right(some):
    """How many percent is at most FACTOR times too high or too low"""
    return round(100 * sum(1 / FACTOR <= max(1, round(guess)) / people <= FACTOR for guess, people, _ in some) / len(some))


def main():
    tested, new = test()
    for kind, some in tested.items():
        print(f'{kind:18} right {right(some):3}% of {len(some):3}   portion {DISHES[kind]["grams"]} g, middle of our recipes {statistics.median(g for *_, g in some):.0f} g   recipes that could get an estimate: {new[kind]}')


if __name__ == '__main__':
    main()
