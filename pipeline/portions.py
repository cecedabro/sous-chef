"""The last step of the build: what is in one serving of each recipe. It asks the database that was just made, like the app does."""
import collections
import json

from engine.knowledge import Knowledge
from engine.portion import Line, count, dish_weight, weigh
from engine.recipe_text import read_recipe, servings
from . import fill
from .cards import ROOT


def add(db, path):
    """path: the file of db, with everything else in it"""
    k, lines, rows, numbers = Knowledge(path), collections.defaultdict(list), [], []
    kinds, left, wrong = fill.cooking(k)
    if wrong:
        raise SystemExit('Nothing is built. First repair this:\n' + '\n'.join(wrong))
    db.executemany('INSERT INTO cooking_kind VALUES (?,?)', kinds)
    db.executemany('INSERT INTO cooking_left VALUES (?,?,?,?,?,?,?)', left)
    db.executemany('INSERT INTO cooking_weight VALUES (?,?,?,?,?)', fill.cooking_weights())
    db.commit()                                                                 # k reads them from the file
    for recipe, _, text, sure, options in k.recipe_lines():
        lines[recipe].append(Line(text, sure, options))
    said = fill.servings()                                                      # what we could not read in the recipe ourselves
    for recipe, info in k.recipe_info().items():
        steps = read_recipe((ROOT/'catalogue'/info['file']).read_text(encoding='utf-8'))[1]
        weighed, frying = weigh(k, recipe, lines[recipe], steps)
        c = count(k, info['servings'] if servings(info['servings']) else said.get((recipe, 'people'), ('',))[0], weighed)
        dish = dish_weight(k, weighed, frying, steps)
        pieces = (None, None) if c.servings else said.get((recipe, 'pieces'), (None, None))
        rows.append((recipe, c.servings, *pieces, c.why or None, c.lines, as_text(c.left_out), dish.grams, dish.unweighed, dish.why or None))
        numbers += [(recipe, n, amount, as_text(missing)) for n, (amount, missing) in (c.amounts or c.whole).items()]
    k.db.close()
    db.executemany('INSERT INTO recipe_serving VALUES (?,?,?,?,?,?,?,?,?,?)', rows)
    db.executemany('INSERT INTO recipe_nutrition VALUES (?,?,?,?)', numbers)


def as_text(some):
    return json.dumps(some, ensure_ascii=False)
