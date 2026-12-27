"""What is in season, from the calendar of the European Commission. It has three climates; ours is the one with the Netherlands in it.

The page is made for people, so we keep what it says as a small file (calendar.json) and link its words to our ingredients.
"""
import html
import json
import re

from engine.matching import key
from .cards import SOURCES

FILE = 'eu-season-calendar/calendar.json'
SEASONS = ('spring', 'summer', 'autumn', 'winter')
KINDS = ('Fruit', 'Vegetables')
# Their word, when it is not one of our names
SAME = {'chards': 'chard', 'kales': 'kale', 'broccolis': 'broccoli', 'courgettes': 'zucchini', 'aubergines': 'eggplant', 'green onions': 'spring-onion', 'lettuces': 'lettuce', 'kakis': 'persimmon', 'endives': 'endive',
        'celeries': 'celery', 'escaroles': 'escarole', 'peppers': 'bell-pepper', 'bell peppers': 'bell-pepper', 'table grapes': 'grape', 'mandarins': 'mandarin', 'sweetcorn': 'corn', 'broad beans': 'broad-bean', 'squash': 'squash'}


def parse(page):
    """The web page -> {climate: {countries, Fruit: {spring: [...]}, Vegetables: {...}}}"""
    text = re.sub(r'(?s)<(script|style).*?</\1>', ' ', page)
    text = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', text)))
    out = {}
    for name, countries, rest in re.findall(r'(\w+) climate Where in the EU\? (.*?)\. General characteristics (.*?)(?=\w+ climate Where in the EU|Related links|$)', text, re.I):
        climate = out[name.lower()] = {'countries': [c.strip() for c in countries.split(',')]}
        for n, kind in enumerate(KINDS):
            part = rest[rest.index(f'{kind} spring'):rest.index(f'{KINDS[1]} spring') if n == 0 else len(rest)]
            words = re.split(rf'\b({"|".join(SEASONS)})\b', part)[1:]
            climate[kind] = {season: [w.strip().lower() for w in said.split(',')] for season, said in zip(words[::2], words[1::2])}
    if not any('Netherlands' in c['countries'] for c in out.values()):
        raise ValueError('the calendar has no climate with the Netherlands in it any more')
    return out


def read(alias):
    """-> ([(ingredient, season, their word)], [words we could not link])"""
    calendar = json.loads((SOURCES/FILE).read_text(encoding='utf-8'))
    ours = next(c for c in calendar.values() if 'Netherlands' in c['countries'])
    out, unknown = [], []
    for kind in KINDS:
        for season, words in ours[kind].items():
            for word in words:
                i = SAME.get(word) or alias.get((key(word), 'en'))
                (out.append((i, season, word)) if i else unknown.append(word))
    return out, unknown
