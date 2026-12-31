#!/usr/bin/env python3
"""The recipes of the public domain collection of ronaldl29 -> catalogue/public-domain/, in the form of our other recipes.

Usage:  python3 data/fill/public_domain.py                 convert the copy in data/sources/public-domain-recipes/
        python3 data/fill/public_domain.py fetch CLONE     first make that copy from a git clone of the collection

The words of a recipe are not changed, except that slang and jokes are cut (CUTS). Left out: the photos, the writers' names, and the recipes listed below with their reason.
The same rules as for Wikibooks give the quality letter, the flags and the pages that are left out (tools/build_catalogue.py)."""
import gzip
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CARD = ROOT/'data/sources/public-domain-recipes'
COPY = CARD/'pages.json.gz'
OUT = ROOT/'catalogue/public-domain'
REPO = 'https://github.com/ronaldl29/public-domain-recipes'

sys.path.insert(0, str(ROOT/'tools'))
argv, sys.argv = sys.argv, [sys.argv[0], '.']          # build_catalogue reads a folder name when it is loaded
import build_catalogue as rules                        # noqa: E402
sys.argv = argv

# Read by the AI (30 December 2026) and not checked by a person.
FROM_ELSEWHERE = 'says it comes from a video, site or other place with its own rights'
LEFT_OUT = {
    'tuscan-style-pork-roast': FROM_ELSEWHERE, 'yorkshire-puddings': FROM_ELSEWHERE, 'russian-1000-islands-sauce': FROM_ELSEWHERE,
    'gumbo-shrimp-and-sausage': FROM_ELSEWHERE, 'shrimp-and-grits': FROM_ELSEWHERE,
    **dict.fromkeys(['beef-jerky', 'italian-mulled-wine', 'limoncello', 'risengroed', 'taco-meat', 'tarta-de-santiago', 'bebek-mropol'], 'whole sentences are the same as in a Wikibooks recipe (CC BY-SA), which we have'),
    **dict.fromkeys(['fruit-jam', 'ketchup', 'belgian-pear-syrup'], 'home canning (rule S8)'),
    'soleier': 'eggs kept for days outside the fridge: needs tested food safety guidance (rule S8)',
    'peat-carrot-salad': 'health claims (rule S6)',
    'cheese': 'making cheese at home: needs tested food safety guidance (rule S8)',
}
# A title that says too little next to thousands of others
NAMES = {'rice': 'Plain boiled rice', 'eggs': 'Eggs: boiled, fried or scrambled', 'pasta': 'How to boil dried pasta', 'bread': 'Basic yeast bread',
         'oats': 'Oat porridge with toppings', 'pancake': 'Simple pancakes with baking soda'}
# Slang and jokes that we take out: {recipe: ((the words of the writer, what stays), ...)}
CUTS = {
    'cacio-e-pepe': (('not only based but also ', ''), (""", ideal for lazy neets and similarly minded people who don't want to wash too many dishes and don't like complicated recipes with too many extra ingredients""", '')),
    'chicory-and-tomato-pesto': ((': Italian people are very sensitive about food', ''),),
    'country-skillet': ((' to fill your HP and stamina bars for the day', ''), (' ¯\\\\_(ツ)\\_/¯', '')),
    'dulce-de-leche': (('Substitute for Nootella or similar "food". ', ''),),
    'eggs': ((' Feel free to suggest more, as per the instructions on the [homepage](/index.html).', ''),),
    'flammkuchen': ((' :)', ''),),
    'francesinha': (('### Based Ingredients\n', ''),),
    'gluehwein': ((' :)', ''),),
    'guobaorou': ((' :)', ''),),
    'hearty-breakfast-oatmeal': (("""If your Oatmeal isn't Hearty Breakfast Oatmeal... Is it even Oatmeal?""", ''),),
    'kombucha': ((' ;)', ''),),
    'limoncini': (("""Please, don't confuse these dishes: they are very different and you may find yourself on the wrong side of a feud.""", ''),),
    'liverpate': ((' The last step before eating it raw someday.', ''),),
    'minestrone-soup': ((', and based', ''),),
    'nashville-chicken': ((', >E  N  J  O Y< :)', '.'),),
    'overnight-oats': ((' to retain more nutrients like testosterone', ''),),
    'parmesan-potatoes': ((' We are grown ups here after all.', ''),),
    'pate-chinois': (("""You can search for the origin of the name on the internet, I'm not an history teacher.""", ''),),
    'pho-soup': ((', while simultaneously being as based as possible', ''),),
    'sauerkraut': (('a based ', 'a '),),
    'schinkenfleckerl-gratinated': (('an idiot-proof ', 'a '),),
    'spaghetti-all-amatriciana': (("""Ignore the fact that those in the photo are pennette and not spaghetti, that's all I had that day.""", ''),),
    'spicy-sausage-pasta': ((' I also like to drink the excess red wine while cooking which adds to the enjoyment of cooking.', ''), (' :)', '')),
    'tanzania-tea-with-milk': ((' lol', ''),),
    'tomato-flavored-hamburger-macaroni': (('a based, easy', 'an easy'),),
    'tuna-sub': (('Someone you know has a tuna salad recipe.', ''),),
    'tunisian-tajine': ((' just go with the vibe and', ''),),
}
TIMES = {'prep': 'Prep', 'preparation': 'Prep', 'cook': 'Cook', '"cook"': 'Cook', 'wait': 'Wait'}
FACT = re.compile(r'^\s*(?:[-*]\s*)?(⏲️?|🍳|🍽️?)\s*(.*)$')
# the tags of the collection -> the category names that the Wikibooks recipes have; the first that fits
CATEGORIES = (('soup', 'Soup recipes'), ('stew', 'Stew recipes'), ('cookies', 'Cookie recipes'), ('cake', 'Cake recipes'), ('pie', 'Pie recipes'), ('dessert', 'Dessert recipes'), ('pudding', 'Dessert recipes'),
              ('drink', 'Beverage recipes'), ('sauce', 'Sauce recipes'), ('spread', 'Dip recipes'), ('dough', 'Dough recipes'), ('bread', 'Bread recipes'), ('jam', 'Jam and jelly recipes'), ('breakfast', 'Breakfast recipes'),
              ('pancake', 'Pancake recipes'), ('salad', 'Salad recipes'), ('pizza', 'Pizza recipes'), ('snack', 'Snack recipes'), ('side', 'Side dish recipes'), ('curry', 'Curry recipes'), ('pasta', 'Pasta recipes'),
              ('rice', 'Rice recipes'), ('chicken', 'Chicken recipes'), ('beef', 'Beef recipes'), ('pork', 'Pork recipes'), ('lamb', 'Lamb recipes'), ('fish', 'Fish recipes'), ('seafood', 'Seafood recipes'),
              ('tofu', 'Tofu recipes'), ('beans', 'Bean recipes'), ('lentil', 'Bean recipes'), ('potato', 'Potato recipes'), ('eggs', 'Egg recipes'), ('vegetables', 'Vegetable recipes'))


def fetch(clone):
    """Every recipe file as it is in the clone, with the commit that last changed it"""
    git = lambda *a: subprocess.run(['git', '-C', clone, *a], capture_output=True, text=True, check=True).stdout.strip()
    pages = {f.stem: [git('log', '-1', '--format=%h', '--', f'content/{f.name}'), f.read_text(encoding='utf-8')]
             for f in sorted(Path(clone, 'content').glob('*.md')) if not f.name.startswith('_')}
    data = {'commit': git('rev-parse', 'HEAD'), 'licence': Path(clone, 'LICENSE.md').read_text(encoding='utf-8'), 'pages': pages}
    COPY.write_bytes(gzip.compress(json.dumps(data, ensure_ascii=False, indent=0).encode('utf-8'), mtime=0))


def name_of(title):
    """'The Minestrone Soup' and 'Minestrone' are one dish"""
    plain = unicodedata.normalize('NFKD', title.lower()).encode('ascii', 'ignore').decode()
    words = [w for w in re.findall(r'[a-z0-9]+', plain) if w not in ('recipe', 'recipes', 'the', 'a')]
    if len(words) > 2 and words[-1] == 'soup':                  # "Potato Leek Soup" is "Potato Leek", but "Potato Soup" is not "Potato"
        words = words[:-1]
    return ' '.join(words)


def ours_already():
    """{dish name: the best quality letter we have of it} in the other collections, and our own"""
    have = {}
    for index in (ROOT/'catalogue/recipes/index.jsonl', ROOT/'catalogue/recipes/nl/index.jsonl'):
        for line in index.open(encoding='utf-8'):
            r = json.loads(line)
            key = name_of(r['title'])
            have[key] = min(have.get(key, 'Z'), r.get('quality') or 'C')
    return have


def cut(name, body):
    """Stops when the words are not there any more: then the list above is old"""
    for old, new in CUTS.get(name, ()):
        found = re.search(r'\s+'.join(map(re.escape, old.split(' '))), body)         # a sentence may run over two lines
        if not found:
            raise SystemExit(f'{name}: not found: {old!r}')
        body = body[:found.start()] + new + body[found.end():]
    return body


def convert(text, name=''):
    """-> (title, tags, servings, time, body)"""
    _, head, body = text.split('---', 2)
    body = cut(name, body)
    title = re.search(r'(?m)^title:\s*(.*?)\s*$', head)[1].strip('"\'')
    tags = re.findall(r'[a-z0-9-]+', (re.search(r'(?m)^tags:\s*(.*)$', head) or ['', ''])[1].lower())
    servings, times, out = None, [], []
    for line in body.split('\n'):
        if m := FACT.match(line):
            label, _, said = m[2].partition(':')
            said = said.strip().rstrip('.') or re.sub(r'(?i)^serv\w*\s*', '', label).strip()
            if m[1].startswith('🍽'):
                said = re.sub(r'^(\d+)/(\d+)(?=\s|$)', r'\1–\2', said)         # "2/3 servings" is two to three, not two thirds
                servings = said if re.search(r'\d|[a-z]{3}', said, re.I) else None
            elif said:
                times.append(f"{TIMES.get(label.split()[0].lower() if label.split() else '', 'Cook')}: {said}")
            continue
        if re.match(r'\s*!\[|\s*author:', line) or re.match(r'\s*<', line):
            continue
        out.append(re.sub(r'^(\s*)\* ', r'\1- ', line.rstrip()))
    body = re.sub(r'(?m)^(\s*)\d+[.)] ', r'\g<1>1. ', '\n'.join(out))      # numbered as our other recipes: the page counts them itself
    body = re.sub(r'(?m)^## Description[ \t]*\n', '', body)                  # the words under it are the introduction
    body = re.sub(r'(?m)^##[ \t]+Directions\b.*$', '## Procedure', body)
    if parts := re.findall(r'(?m)^## (.+?) Directions\b.*$', body):           # "Prep Directions" and "Cooking Directions": one method in parts
        body = re.sub(r'(?m)^## (.+?) Directions\b.*$', r'### \1', body).replace(f'### {parts[0]}', f'## Procedure\n\n### {parts[0]}', 1)
    body = re.split(r'(?mi)^## (?:Contribution|Credits?)\b', body)[0]
    return title, tags, servings, '; '.join(times) or None, re.sub(r'\n{3,}', '\n\n', body).strip()


def main():
    data = json.loads(gzip.decompress(COPY.read_bytes()))
    have, kept, left = ours_already(), {}, {}
    for name, (revision, text) in data['pages'].items():
        title, tags, servings, time, body = convert(text, name)
        title = NAMES.get(name, title)
        ing, pro, il, quality, flags, allergens = rules.assess(body, {'warnings': [], 'lost': False})
        why = LEFT_OUT.get(name) or rules.excluded(title, body, {'cats': [], 'warnings': []}, ing, pro, il)
        if not why and have.get(name_of(title), 'Z') <= quality:
            why = f'we have this dish already, at least as complete (quality {have[name_of(title)]})'
        if why:
            left[name] = (title, why)
            continue
        if name_of(title) in have:
            title += ', a fuller recipe'                                 # two of one dish: the name says which is which
        category = next((c for tag, c in CATEGORIES if tag in tags), None)
        head = {'title': title, 'source': f"{REPO}/blob/{data['commit']}/content/{name}.md", 'revision': revision, 'license': 'Unlicense (public domain)',
                'cuisines': sorted({c for c in map(rules.cuisine_of, tags) if c}), 'category': category, 'servings': servings, 'time': time,
                'allergens_found': allergens, 'quality': quality, 'check': flags}
        kept[name] = head, body, [re.sub(r'^\s*(?:[-*]|\d+\.)\s+', '', line).strip() for line in il]

    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    index = []
    for name, (head, body, lines) in kept.items():
        # a link to another recipe of the collection: keep it when we have that one, else only the words
        body = re.sub(r'\[([^\]]*)\]\(/([a-z0-9-]+)/?\)', lambda m: f'[{m[1]}]({m[2]}.md)' if m[2] in kept else m[1], body)
        front = '\n'.join(f'{k}: {json.dumps(v, ensure_ascii=False)}' for k, v in head.items() if v not in (None, '', []))
        (OUT/f'{name}.md').write_text(f"---\n{front}\n---\n\n# {head['title']}\n\n{body}\n", encoding='utf-8')
        index.append({**{k: v for k, v in head.items() if v not in (None, '', []) and k not in ('license', 'revision')},
                      'card': 'public-domain-recipes', 'file': f'public-domain/{name}.md', 'ingredients': lines})
    (OUT/'index.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in index), encoding='utf-8')
    (OUT/'left-out.md').write_text(f'# Recipes of the public domain collection that we left out\n\nMade by `data/fill/public_domain.py`. {len(kept)} are in, {len(left)} are out.\n\n| Recipe | Why |\n|---|---|\n'
                                   + ''.join(f'| [{t}]({REPO}/blob/{data["commit"]}/content/{n}.md) | {w} |\n' for n, (t, w) in left.items()), encoding='utf-8')
    print(len(kept), 'kept,', len(left), 'left out')


if __name__ == '__main__':
    if sys.argv[1:2] == ['fetch']:
        fetch(sys.argv[2])
    main()
