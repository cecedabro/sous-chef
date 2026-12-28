"""Make it yourself: from an ingredient to the recipes for it. No AI, only names, and it says how sure it is.

A recipe of our own (own/...) goes first, but not when it only makes a kind of it. Three ways to fit, the surest first:
  same      the title is the name of the ingredient: "Pizza Dough"
  nearly    the title is another name for it, or says what is different: "Mayonnaise (Vegan)", "White Sauce"
  a kind    a recipe for a kind of it: chicken stock, when a dish asks for stock

A recipe that needs the ingredient itself does not make it: "Boiled Potatoes" are no way to get potatoes.
"""
import collections
import re
from dataclasses import dataclass

from .matching import key

SAME, NEARLY, KIND = 'same', 'nearly', 'a kind'
NUMBERED = re.compile(r'\s+(?:[IVX]+|\d+)$')                                                       # "Ghee III"
HOMEMADE = re.compile(r'(?i)^(?:home[- ]?made|basic|simple|easy|zelfgemaakte?|basis)\s+|\s+(?:recipe|recept)$')
NOTHING_SPECIAL = {'recipe', 'recept', 'homemade', 'basic'}                                         # between brackets, and it says nothing
WITH_KINDS = ('stock', 'bread', 'shortcrust-pastry')                                                 # any kind of it will do. Not for cheese: paneer is no cheddar
NOT_BY_NATURE = {'vegetable', 'meat', 'fish'}                                                        # nobody makes a chili pepper; a dish has its name. Only what is in MADE
MADE = {'mashed-potato', 'french-fries', 'hash-browns', 'potato-chips', 'pumpkin-puree', 'sauerkraut', 'beef-jerky', 'duck-confit', 'fish-sticks', 'liver-pate', 'meatball', 'roast-beef'}
ANOTHER_THING = {                                                                                    # (ingredient, recipe): the name is the same, the thing is not. Read by hand
    ('bambara-groundnut', 'o/okpa-boiled-bambara-bean-pudding'), ('masa-harina', 'm/masa-hausa-rice-pancake'), ('root-beer', 'c/cream-soda'),
    ('glutinous-rice', 's/sweet-rice-i'), ('glutinous-rice', 's/sweet-rice-ii'), ('sushi-rice', 's/sushi-rice'), ('coffee', 'nl/koffie'), ('polenta', 'nl/polenta'), ('stuffing-mix', 's/stuffing')}


@dataclass(frozen=True)
class Way:
    recipe: str
    title: str
    makes: str                      # the ingredient that it makes: chicken-stock, when you asked for stock
    sure: str                       # same, nearly or a kind
    because: str


class Homemade:
    def __init__(self, k):
        self.k, self.info = k, k.recipe_info()
        self.uses = collections.defaultdict(set)                   # recipe -> its ingredients
        for r, _, _, _, options in k.recipe_lines():
            self.uses[r].update(options)
        self.own = collections.defaultdict(list)                   # ingredient -> [Way], without the kinds
        for r in self.info:
            for way in self.makes(r):
                self.own[way.makes].append(way)
        for some in self.own.values():
            some.sort(key=self.order)
        self.maker = collections.defaultdict(set)                  # recipe -> the ingredients it makes
        for i, some in self.own.items():
            for way in some:
                self.maker[way.recipe].add(i)
        self._behind = {}

    def makes(self, r):
        """What does this recipe make? -> [Way]"""
        k, title, language = self.k, self.info[r]['title'], self.info[r]['language']
        extra = [e for e in re.findall(r'\((.*?)\)', title) if e.lower() not in NOTHING_SPECIAL]
        plain = HOMEMADE.sub('', NUMBERED.sub('', re.sub(r'\s*\(.*?\)', '', title)))
        out = []
        for i in dict.fromkeys(k.aliases.get((key(plain), lang)) for lang in sorted(('en', 'nl'), key=lambda x: x != language)):
            if not i or (i, r) in ANOTHER_THING or k.group[i] in NOT_BY_NATURE and i not in MADE or any(i in k.family(o) or o in k.family(i) for o in self.uses[r]):
                continue
            named = key(plain) in (key(k.names[i]), key(k.dutch[i]))
            sure = SAME if named and not extra else NEARLY
            out.append(Way(r, title, i, sure, f'the recipe is called "{title}"' if sure == SAME else f'the recipe says "{", ".join(extra)}"' if extra else f'"{title}" is another name for {k.names[i]}, or nearly the same'))
        return out

    def order(self, way):
        return way.sure == KIND, not way.recipe.startswith('own/'), (SAME, NEARLY, KIND).index(way.sure), self.info[way.recipe]['quality'], way.title, way.recipe

    def ways(self, ingredient, on=None):
        """The recipes that make this ingredient, the surest first. on: the recipe you look at; what leads back to it is left out. -> [Way]"""
        out = list(self.own.get(ingredient, ()))
        if ingredient in WITH_KINDS:
            for i in self.k.names:
                if i != ingredient and ingredient in self.k.family(i):
                    out += [Way(w.recipe, w.title, i, KIND, f'{self.k.names[i]} is a kind of {self.k.names[ingredient]}') for w in self.own.get(i, ())]
        return sorted((w for w in out if not on or w.recipe != on and on not in self.behind(w.recipe)), key=self.order)

    def behind(self, recipe):
        """Every recipe that you can reach from this one by making its ingredients yourself"""
        if recipe not in self._behind:
            seen, look = set(), [recipe]
            while look:
                for i in self.uses[look.pop()]:
                    for w in self.ways(i):
                        if w.recipe not in seen:
                            seen.add(w.recipe)
                            look.append(w.recipe)
            self._behind[recipe] = seen
        return self._behind[recipe]
