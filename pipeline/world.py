"""What each cuisine of the world is known for: which ingredients its article names, and how special that is.

We have recipes with a cuisine for 18 cuisines, and articles about 135. An article about Georgia names walnuts again and again;
few others do. Counted from the text, so everybody can look it up in the article.
"""
import collections
import json
import re

import yaml

from engine.matching import key, words
from .cards import ROOT

FOLDER = ROOT/'catalogue/cuisines'
NOT_FOOD_HERE = {'date', 'savory', 'water', 'ice', 'spirit', 'mace', 'season', 'sprinkles', 'date-syrup', 'pale-ale', 'steak-sauce', 'shortening', 'mixed-salad-greens', 'mixed-vegetables',
                 'mixed-meat', 'mixed-fruit', 'sourdough-starter', 'vanilla-extract', 'sweetener'}      # in an article these are mostly another word: "to date", "savory dishes"
# (cuisine, ingredient): read in the article, and there it is something else. A yam is a salad in Thailand, and a Spanish tortilla an omelette
NOT_HERE = {(c, i) for i, some in {
    'yam': 'thai', 'flour-tortilla': 'spanish mexican guatemalan costa-rican chilean', 'port': 'malagasy', 'pangasius': 'polish', 'vacherin': 'french', 'truffle': 'brazilian', 'masa-harina': 'nigerian',
    'bison': 'nepalese', 'garlic-mustard': 'senegalese', 'goose': 'new-zealand', 'sorrel': 'jamaican', 'taro-leaf': 'jamaican', 'molasses': 'sri-lankan', 'peppermint': 'south-african', 'arrowroot': 'kenyan',
    'pork': 'saudi-arabian', 'wild-boar': 'irish mongolian', 'colatura': 'moroccan jewish', 'ouzo': 'iraqi', 'injera': 'somali', 'sambal': 'thai', 'beef-tallow': 'icelandic', 'lactic-acid': 'icelandic',
    'nougat': 'austrian', 'stout': 'croatian', 'whisky': 'sudanese', 'wine': 'sudanese', 'shark': 'chinese', 'cacao-powder': 'mexican', 'caramel': 'scottish', 'canned-pineapple': 'australian'}.items() for c in some.split()}
NOT_EATEN = re.compile(r'(?i)forbid|forbad|prohibit|\bban(?:s|ned)?\b|haram|taboo|not (?:eaten|consum\w+|eat|allowed)|do not eat|abstain|illegal|\bRomans?\b')      # named because it is not eaten, or not here
PLACES = ROOT/'knowledge/cuisine-places.yaml'
LONGEST = 4                                                 # words in one name


def food_words(text):
    """The text without the header, the titles, the source lines, and names of people and places: Turkey is a country here"""
    text = re.sub(r'(?s)^---.*?\n---', '', text)
    text = re.sub(r'(?m)^(?:#|Source:).*$', ' ', text)
    text = re.sub(r'(?m)^.*\]\([^)]*recipes/[^)]*\.md\).*$', ' ', text.replace('ł', 'l'))      # a list of our own recipes says nothing
    text = ' '.join(s for s in re.split(r'(?<=[.!?])\s+|\n', text) if not NOT_EATEN.search(s))
    return words(re.sub(r"(?<=[a-z,;:)'’] )[A-Z][\w-]+", ' ', text))


def named(text, alias):
    """Counter of the ingredients in the text, the longest name first: "coconut milk" is no milk"""
    said, at, out = food_words(text), 0, collections.Counter()
    while at < len(said):
        for size in range(min(LONGEST, len(said) - at), 0, -1):
            i = alias.get((' '.join(said[at:at + size]), 'en'))
            if i:
                out[i] += 1
                at += size
                break
        else:
            at += 1
    return collections.Counter({i: n for i, n in out.items() if i not in NOT_FOOD_HERE})


def places(cuisines):
    """-> [(cuisine, country code, country, place, region, continent)]. Every cuisine we use must be in the file, also the ones without a country"""
    said = yaml.safe_load(PLACES.read_text(encoding='utf-8'))
    if forgotten := sorted(set(cuisines) - set(said['places']) - set(said['no place'])):
        raise SystemExit(f'No place for the cuisine {", ".join(forgotten)}. Add it to {PLACES.relative_to(ROOT)}')
    if unknown := sorted((set(said['places']) | set(said['no place'])) - set(cuisines)):
        raise SystemExit(f'We have no cuisine called {", ".join(unknown)}. Repair it in {PLACES.relative_to(ROOT)}')
    return [(c, code, name, x['place'], x['region'], x['continent']) for c, x in said['places'].items() for code, name in x['countries'].items()]


def read(alias):
    """-> [(cuisine, title, file, url)], [(cuisine, ingredient, how often, in how many of the articles)]"""
    cuisines, found = [], {}
    for f in sorted(FOLDER.glob('*.md')):
        text = f.read_text(encoding='utf-8')
        sources = re.search(r'(?m)^sources: (\[.+\])$', text)
        if not sources:                                    # README, or only a list of dishes
            continue
        cuisines.append((f.stem, re.search(r'(?m)^# (.+)$', text)[1], f'catalogue/cuisines/{f.name}', json.loads(sources[1])[0]))
        found[f.stem] = named(text, alias)
    everywhere = collections.Counter(i for some in found.values() for i in some)
    return cuisines, [(c, i, n, everywhere[i]) for c, some in found.items() for i, n in sorted(some.items()) if (c, i) not in NOT_HERE]
