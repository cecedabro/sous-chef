"""Reading the text of one recipe: which meal it is, for how many, its steps, and the times in them. Plain code, nothing guessed."""
import re
from pathlib import Path

import yaml

from . import dutch
from .amounts import NUMBER, number
from .matching import words

ROOT = Path(__file__).resolve().parent.parent
MEALS = yaml.safe_load((ROOT/'knowledge/meals.yaml').read_text(encoding='utf-8'))


# ---- is it a soup? The category and the words of the title, checked by hand against our own recipes
SOUP_WORDS = frozenset({'soup', 'soups', 'soep', 'soepen'})
SOUP_NAMES = ('bisque', 'borscht', 'borsjtsj', 'bouillabaisse', 'caldo', 'chorba', 'chowder', 'consomme', 'consommé', 'gazpacho', 'minestrone', 'minestronesoep', 'pho', 'phở', 'pozole', 'ramen', 'shorba', 'stracciatella', 'tom kha', 'tom yum')
NO_SOUP = ('abula',                      # three soups and stews to eat together with a swallow
           'chanterelle goulash',        # the recipe calls it a main dish
           'dibi', 'eru', 'mergballetjes', 'pappa al pomodoro',   # grilled meat, a vegetable dish, dumplings, bread in tomato
           'broth', 'stock', 'noodles for soup')                  # what a soup is made with, and 'Brodo' by itself

SOUPS_ANYWAY = ('scotch broth',)           # a whole soup, though "broth" says otherwise


def is_soup(category, title):
    """Also a soup that does not say so: a borscht, a chowder, a tomatensoep. A stock or the noodles for a soup are none."""
    said, plain = words(title), lambda some: (' '.join(words(x)) for x in some)     # the lists, read as a title is read
    text, named = f' {" ".join(said)} ', SOUP_WORDS & set(said) or any(w.endswith('soep') for w in said)
    there = lambda some: any(f' {x} ' in text for x in plain(some))
    if there(NO_SOUP) and not there(SOUPS_ANYWAY) or said == ['brodo']:                  # "Cappelletti in Brodo" is a soup
        return False
    return bool(named) or there(SOUP_NAMES) or category == 'Soup recipes' and not re.search(r'(?i)\bsauce\b', title)


def meal_of(category, title=''):
    """'Cake recipes' -> sweet. What is in no list is dinner; without a category we do not know. A soup is always dinner."""
    if is_soup(category, title):
        return 'dinner'
    name = words(re.sub(r'\(.*|\b[IVX]+$', '', title).strip())
    if name and len(name) <= 3 and name[-1] in MEALS['not dinner by name']:
        return 'extra'
    if any(set(some.split()) <= set(name) for some in MEALS['not dinner with this word']):
        return 'small'
    if set(words(title)) & set(MEALS['sweet with this word']) and not set(words(title)) & set(MEALS['but not with this word']):
        return 'sweet'
    said = set(words((category or '').replace('Recipes for', '').replace('recipes', '')))
    if not said:
        return 'unknown'
    return next((meal for meal, some in MEALS['meals'].items() if said & set(some)), 'dinner')


def total_minutes(text):
    """'Prep: 20 minutes; Baking: 1½ hours' -> 110. None when the recipe does not say. Of 15–20 it takes the 20."""
    outside = re.sub(r'\([^)]*\)', ' ', text or '')                                # "45 minutes (of which 30 in the oven)"
    text = outside if re.search(r'\d\s*(?:min|h)', outside) else text
    total = 0
    for whole, half, unit in re.findall(r'(?i)(\d*(?:\.\d+)?)\s*([½¼¾]?)\s*(minutes?|mins?|hours?|hrs?)\b', text or ''):
        total += ((float(whole or 0)) + {'½': .5, '¼': .25, '¾': .75}.get(half, 0)) * (60 if unit.lower().startswith('h') else 1)
    return total or None


def read_recipe(text):
    """-> (the introduction, [(heading, step)])"""
    plain = lambda s: re.sub(r'\*\*?|\[([^\]]*)\]\([^)]*\)', lambda m: m[1] or '', s).strip()
    body = re.sub(r'^---.*?^---', '', text, count=1, flags=re.S | re.M)
    part = re.search(r'^## (?:Procedure|Method|Preparation|Directions|Instructions)\b.*?$(.*?)(?=^## |\Z)', body, re.M | re.S)
    steps, heading = [], ''
    for line in (part[1] if part else body).split('\n'):
        if m := re.match(r'^#+ (.+)', line):
            heading = m[1] if part else ''
        elif m := re.match(r'^\s*\d+\.\s+(.+)', line):
            steps.append((heading, plain(m[1])))
    intro = re.search(r'^# .+?\n+([^#|\n-][^\n]{30,})', body, re.M)
    return plain(intro[1]) if intro else '', steps


def read_warnings(text):
    """What the writer warns for, in the words of the recipe"""
    part = re.search(r'(?ms)^## Warnings?\b.*?$(.*?)(?=^## |\Z)', text)
    return [re.sub(r'\*\*?|\[([^\]]*)\]\([^)]*\)', lambda m: m[1] or '', x).strip() for x in re.findall(r'(?m)^\s*(?:[-*]|\d+\.)\s+(.+)', part[1])] if part else []


def servings(text):
    """'6–8' -> 6. None when the recipe does not say how many people it is for."""
    m = re.match(r'(?i)\s*(?:±|ongeveer|circa|ca\.?|minimaal|voor|about|serves)?\s*(\d+)(?:\s*(?:[–-]|à|á|a|tot|of)\s*\d+)?\s*(?:servings?|persons?|people|portions?|personen|persoon|pers\.?|porties?)?\s*$', text or '')
    return int(m[1]) or None if m else None


WORDS_FOR = {'one': '1', 'an': '1', 'a': '1', 'two': '2', 'three': '3', 'four': '4', 'five': '5', 'six': '6', 'seven': '7', 'eight': '8', 'nine': '9', 'ten': '10', 'twelve': '12', 'fifteen': '15',
             'twenty': '20', 'twenty-five': '25', 'thirty': '30', 'forty': '40', 'forty-five': '45', 'fifty': '50', 'sixty': '60'}
ONE_TIME = r'(?:\d+(?:\.\d+)?(?:\s*[½¼¾]|\s+\d/\d)?|[½¼¾]|\d/\d)'
A_TIME = re.compile(rf"""(?<![\d./])(?P<much>{ONE_TIME})(?:\s*(?:-|–|to|or)\s*{ONE_TIME})?\s*-?\s*(?P<unit>minutes?|mins?|hours?|hrs?)\b
                         (?:\s*(?:and|en|,)?\s*(?P<more>\d+)\s*(?:minutes?|mins?)\b)?+
                         (?!\s*(?:per|for\ each|for\ every|a\ pound|a\ side|on\ each|each|/|before(?!\ (?:serving|slicing|cutting|carving|eating))))""", re.X | re.I)
NOT_A_WAIT = re.compile(r'(?i)\b(?:every|each|elke|iedere?|om de)\s*$')                      # "stir every 5 minutes"


def in_digits(text):
    """'for one hour' -> 'for 1 hour', 'half an hour' -> '30 minutes'"""
    text = dutch.time(text)
    text = re.sub(r'(?i)\ba couple(?: of)? (hours?|minutes?)\b', r'2 \1', text)
    text = re.sub(r'(?i)\b(?:several|a few) (hours?|minutes?)\b', r'3 \1', text)
    text = re.sub(r'(?i)\b(?:a )?quarter of an hour\b', '15 minutes', text)
    text = re.sub(rf'(?i)\b({"|".join(WORDS_FOR)})(?=\s*(?:-|–|to|or)\s*(?:\d+|{"|".join(WORDS_FOR)}) (?:minutes?|hours?)\b)', lambda m: WORDS_FOR[m[1].lower()], text)
    text = re.sub(r'(?i)\b(?:about )?half an? hour\b|\ba half[- ]hour\b', '30 minutes', text)
    text = re.sub(r'(?i)\b(one|an|two) (?:and a half hours?|hours? and a half)\b', lambda m: {'two': '150'}.get(m[1].lower(), '90') + ' minutes', text)
    return re.sub(rf'(?i)\b({"|".join(WORDS_FOR)})(?: more| full| additional)? (minutes?|hours?)\b', lambda m: f'{WORDS_FOR[m[1].lower()]} {m[2]}', text)


def times(text):
    """The times in one step, for the timers: 'bake 1 hour and 15 minutes' -> [75], 'fry 5 minutes, simmer 25–30 minutes' -> [5, 25].

    A range gives its first number. Empty when the time depends on something: "20 minutes per 450 g".
    """
    text = in_digits(text)
    out = []
    for m in A_TIME.finditer(text):
        if NOT_A_WAIT.search(text[:m.start()]):
            continue
        hours = m['unit'].lower().startswith('h')
        out.append(number(re.fullmatch(NUMBER, m['much'])) * (60 if hours else 1) + (int(m['more']) if m['more'] and hours else 0))
    return [t for t in dict.fromkeys(out) if t]


def minutes(text):
    """The first time in a step, or None"""
    return next(iter(times(text)), None)
