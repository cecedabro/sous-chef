"""From our open recipes, English and Dutch, to: which ingredient is meant by each line, and what is used together more often than by chance."""
import collections
import csv
import json
import math
import re

import yaml

from engine import allergens, tools
from engine.matching import Matcher, ingredient_lines, key
from engine.methods import Methods
from engine.recipe_text import read_recipe, times
from . import dutchcookbook
from .cards import LINKS, ROOT, SOURCES
from .link import read

INDEX = ROOT/'catalogue/recipes/index.jsonl', ROOT/'catalogue/recipes/nl/index.jsonl', ROOT/'catalogue/public-domain/index.jsonl', ROOT/'catalogue/boston/index.jsonl'      # English, Dutch, public domain, an old book
OWN = ROOT/'catalogue/own'                                   # recipes in our own words, written by hand; the text is the only file
AT_LEAST = 3                                                   # recipes with both. Fewer is noise


def own_recipes():
    """The same record as in the index, from the text itself. `card` names its source in data/sources"""
    out = []
    for f in sorted(OWN.glob('*.md')):
        text = f.read_text(encoding='utf-8')
        said = re.search(r'(?ms)^## Ingredients$(.*?)(?=^## )', text)[1]
        out.append({**yaml.safe_load(text.split('---\n')[1]), 'file': f'own/{f.name}', 'ingredients': re.findall(r'(?m)^- (.+)$', said)})
    return out


def all_recipes():
    """[(id, record)]. The id is the path of the file without the folder: a/acorn-crusted-salmon"""
    out = {}
    for r in [*(json.loads(line) for index in INDEX for line in index.open(encoding='utf-8')), *own_recipes()]:
        name = re.sub(r'^recipes/|\.md$', '', r['file'])
        if name in out:
            raise SystemExit(f'recipe {name} appears twice')
        out[name] = r
    return list(out.items())


def cuisines_by_hand():
    out = collections.defaultdict(list)
    for r in read(LINKS/'cuisines.csv'):
        out[r['recipe']].append(r['cuisine'])
    return out


def above_chance(both, a, b, total):
    """Normalised pointwise mutual information: 0 = as often together as by chance, 1 = always together"""
    return math.log(both * total / (a * b)) / -math.log(both / total)


def add_work(db, name, text, language):
    """The steps, and the tools with their proof. Nothing at all when we cannot read the steps: then it is not known"""
    steps = [s for _, s in read_recipe(text)[1]]
    if not steps:
        return
    sentences = sum(len(tools.SENTENCE.split(s)) for s in steps)
    db.execute('INSERT INTO recipe_work VALUES (?,?,?,?)', (name, len(steps), sentences, max((t for s in steps for t in times(s)), default=None)))
    db.executemany('INSERT INTO recipe_tool VALUES (?,?,?,?,?,?,?)', [(name, n.tool, n.need, n.one_of, n.how, n.where, n.sentence) for n in tools.of_recipe(text, language)])
    db.executemany('INSERT INTO recipe_vessel VALUES (?,?,?,?,?,?)', [(name, n.tool, n.need, n.one_of, n.where, n.sentence) for n in tools.vessels_of(text, language)])


def add_recipes(db, alias, names, log):
    """Every recipe with its lines, cuisines and methods; then the pairs. -> the matcher, for the next steps"""
    methods, matcher, better = Methods(), Matcher(alias), cuisines_by_hand()
    dutch = dutchcookbook.Reader(alias, names)
    how_sure, not_understood, used, together = (collections.Counter() for _ in range(4))
    recipes = all_recipes()
    for name, r in recipes:
        db.execute('INSERT INTO recipe VALUES (?,?,?,?,?,?,?,?,?,?)', (name, r['title'], r['file'], r.get('category'), r.get('servings'), r.get('time'), r.get('quality'), r.get('card') or ('dutch-cookbook' if r.get('language') == 'nl' else 'wikibooks'), r['source'], r.get('language', 'en')))
        db.executemany('INSERT INTO recipe_cuisine VALUES (?,?)', [(name, c) for c in dict.fromkeys(better.get(name) or r.get('cuisines', []))])
        text = (ROOT/'catalogue'/r['file']).read_text(encoding='utf-8')
        db.executemany('INSERT INTO recipe_method VALUES (?,?)', [(name, m) for m in sorted(methods.in_recipe(text, r.get('language')))])
        add_work(db, name, text, r.get('language', 'en'))
        said = re.split(r'(?m)^## (?:Notes|Tips|Variations|Warnings|See|Uses|References|External|Related)', re.sub(r'(?s)^---.*?^---', '', text, count=1, flags=re.M))[0]
        said = re.sub(r'\]\([^)]*\)', '] ', said)                                 # not the address of a link
        db.executemany('INSERT INTO recipe_word VALUES (?,?)', [(name, a) for a in sorted(allergens.named(said, r.get('language', 'en')))])
        inside = set()
        lines = zip(r['ingredients'], r['links']) if r.get('language') == 'nl' else ((line, None) for line in ingredient_lines(r.get('ingredients', [])))
        for pos, (line, links) in enumerate(lines):
            found, how = matcher.line(line) if links is None else dutch.line(line, links, r.get('category') in dutchcookbook.DRINKS)
            how_sure[how] += 1
            db.execute('INSERT INTO recipe_line VALUES (?,?,?,?)', (name, pos, line, how))
            db.executemany('INSERT INTO recipe_line_ingredient VALUES (?,?,?)', [(name, pos, i) for i in found])
            if how == 'sure':
                inside |= set(found)
            else:
                not_understood[key(line)] += 1
        used.update(inside)
        some = sorted(inside)
        together.update((a, b) for n, a in enumerate(some) for b in some[n + 1:])
    db.executemany("INSERT INTO pairing VALUES (?,?,'wikibooks',?,?,NULL)",
                   [(a, b, round(above_chance(both, used[a], used[b], len(recipes)), 4), both) for (a, b), both in together.items() if both >= AT_LEAST])
    log['lines'], log['missing'], log['recipes'] = how_sure, not_understood, len(recipes)
    return matcher


def add_flavorgraph(db, matcher, log):
    """The same from about a million recipes, counted by others. Only names that we understand."""
    folder, node, raw, best = SOURCES/'flavorgraph', {}, {}, {}
    for r in csv.DictReader((folder/'nodes_191120.csv').open(encoding='utf-8')):
        if r['node_type'] == 'ingredient':
            raw[r['node_id']] = r['name']
            found, how = matcher.line(r['name'].replace('_', ' '))
            if how == 'sure' and len(found) == 1:
                node[r['node_id']] = found[0]
    for e in csv.DictReader((folder/'edges_191120.csv').open(encoding='utf-8')):
        a, b = node.get(e['id_1']), node.get(e['id_2'])
        if e['edge_type'] == 'ingr-ingr' and a and b and a != b:
            pair = min(a, b), max(a, b)
            best[pair] = max(best.get(pair, (0, '')), (float(e['score']), f"{raw[e['id_1']]} + {raw[e['id_2']]}"))
    db.executemany("INSERT INTO pairing VALUES (?,?,'flavorgraph',?,NULL,?)", [(a, b, round(score, 4), record) for (a, b), (score, record) in best.items()])
    log['flavorgraph'] = f' {len(node)} of its names map to {len(set(node.values()))} ingredients, {len(best)} links'
