"""Which allergens do the words of a recipe point to? The lists are in knowledge/allergen-words.yaml and dutch-kitchen.yaml.

The ingredient lines are matched to ingredients, and those have their own allergens. This is the second net: it also catches what
only the steps say ("fry the garlic in butter") and what we could not match. Finding nothing is never proof.
"""
import re
from pathlib import Path

import yaml

from .dutch import WORDS as DUTCH

LISTS = yaml.safe_load((Path(__file__).resolve().parent.parent/'knowledge/allergen-words.yaml').read_text(encoding='utf-8'))
ENGLISH = {a: re.compile(rf"\b(?:{'|'.join(map(re.escape, some))})(?:e?s)?\b") for a, some in LISTS['english'].items()}
NOT_ENGLISH = re.compile(rf"\b(?:{'|'.join(map(re.escape, LISTS['not in english']))})(?:e?s)?\b")
NOT_DUTCH = re.compile('|'.join(map(re.escape, LISTS['not in dutch'])) + r'|\bvis(?=\b[^.]*uit\b)')              # "vis de laurier eruit" is no fish
MEAT = {'en': re.compile(r'\b(?:meat|beef|pork|chicken|bacon|ham|sausage|lamb|veal|turkey|duck|gelatine?|lard)s?\b'),
        'nl': re.compile(r'vlees(?!tomaa)|spek(?!ulaas)|worst|\bham(?:blok|reep|men)?|gehakt\b|\bkip(?:filet|pen)?\b|gelatine|reuzel')}
CHECKS = yaml.safe_load((Path(__file__).resolve().parent.parent/'knowledge/allergen-checks.yaml').read_text(encoding='utf-8'))      # read in official sources by AI, not by a person
LABEL, UNLISTED, KNOWN = set(CHECKS['check_the_label']), set(CHECKS['not_on_the_list']), set(CHECKS['contains'])
ANIMAL = {'milk', 'egg', 'fish', 'crustacean', 'mollusc', 'meat'}


def _dutch(allergen, some):
    """A word of the list counts inside another word. With = in front only at its end: "rookvis" is fish, "visueel" is not."""
    free = [re.escape(w) for w in some if not w.startswith('=')]
    end = [re.escape(w[1:]) for w in some if w.startswith('=')]
    parts = ['|'.join(free)] * bool(free) + [rf"\w*(?:{'|'.join(end)})(?:sen|en|s)?\b"] * bool(end) + [r'\bei(?:tje)?s?\b'] * (allergen == 'egg')
    return re.compile('|'.join(parts))


NL = {a: _dutch(a, some) for a, some in DUTCH['allergens'].items()}


def named(text, language='en'):
    """-> {allergen}. Also 'meat', which is no allergen, but it says that a dish is not vegetarian."""
    text = text.lower()
    if language == 'nl':
        text = NOT_DUTCH.sub(' ', text)
        out = {a for a, words in NL.items() if words.search(text)}
    else:
        out = {a for phrase, a in LISTS['still'].items() if re.search(rf'\b{phrase}', text)}
        text = NOT_ENGLISH.sub(' ', text)
        out |= {a for a, words in ENGLISH.items() if words.search(text)}
    return out | ({'meat'} if MEAT[language].search(text) else set())


def compared(k, ingredient):
    """What the official sources say of this food: 'label' (made in a factory, it differs per brand), 'known' or 'not on the list'. None = nobody looked, it is only in our own draft.

    A kind of bread is bread, so it is 'label' too. The other two only hold for the food itself: a kind of chicken may be breaded.
    """
    if ingredient in UNLISTED | KNOWN:
        return 'not on the list' if ingredient in UNLISTED else 'known'
    return 'label' if LABEL & set(k.family(ingredient)) else None
