"""What each cuisine of the world is known for: which ingredients its article names, and how special that is.

We have recipes with a cuisine for 18 cuisines, and articles about 135. An article about Georgia names walnuts again and again;
few others do. Counted from the text, so everybody can look it up in the article.
"""
import collections
import json
import re

from engine.matching import key, words
from .cards import ROOT

FOLDER = ROOT/'catalogue/cuisines'
NOT_FOOD_HERE = {'date', 'savory', 'water', 'ice', 'spirit', 'mace', 'season', 'sprinkles', 'date-syrup', 'pale-ale'}      # in an article these are mostly another word: "to date", "savory dishes"
NOT_HERE = {('thai', 'yam')}                               # a yam is a salad in Thailand
LONGEST = 4                                                 # words in one name


def food_words(text):
    """The text without the header, the titles, the source lines, and names of people and places: Turkey is a country here"""
    text = re.sub(r'(?s)^---.*?\n---', '', text)
    text = re.sub(r'(?m)^(?:#|Source:).*$', ' ', text)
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
