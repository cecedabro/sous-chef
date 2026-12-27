"""Find a dish in the catalogue. Plain code, no AI: it counts what you have and what is missing."""
import collections
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from engine import amounts, dutch
from engine.allergens import ANIMAL
from engine.knowledge import DB
from engine.matching import words
from engine.safety import Safety
from engine.words import Words

ROOT = Path(__file__).resolve().parent.parent
FREE = {'water', 'ice'}                                 # everybody has these
EASY = re.compile(r'-(?:juice|zest|crumbs?|paste|yolk|white)$|^(?:ground|grated|minced|chopped|sliced|crushed|toasted|cooked|boiled|mashed)-')      # what you make at the counter from the whole thing
QUALITY = {'A': 0, 'B': 1, 'C': 2}                      # how well we could read the recipe
MEALS = yaml.safe_load((ROOT/'knowledge/meals.yaml').read_text(encoding='utf-8'))
NOISE = set(MEALS['words that say nothing'])
HOT_OIL = re.compile(r'(?i)\bheat (?:the |some )?(?:\w+ )?oil\b|\boil .{0,30}(?:skillet|frying pan|deep)')
EITHER = re.compile(r'\b(?:or|of)\b', re.I)             # "kip of zalm"


@dataclass(frozen=True)
class Line:
    """One ingredient line of a recipe"""
    text: str
    sure: bool                                          # did we understand it?
    options: tuple                                      # ingredients. More than one = or


@dataclass(frozen=True)
class Hit:
    """A dish, seen from your kitchen"""
    id: str
    title: str
    have: int
    missing: tuple                                      # names of what you do not have
    almost: tuple                                       # "lemon juice: you have lemon"
    unsure: tuple                                       # lines the app did not understand
    soon: tuple                                         # uses something that must be used soon


class Finder:
    def __init__(self, k, safety=None):
        self.k, self.safety = k, safety or Safety(k)
        self.info = k.recipe_info()
        self.lines = collections.defaultdict(list)      # recipe -> its lines
        for recipe, _, text, sure, options in k.recipe_lines():
            self.lines[recipe].append(Line(text, sure, options))
        self.title_words = {i: set(words(x['title'])) for i, x in self.info.items()}
        self.meal = {i: meal_of(x['category'], x['title']) for i, x in self.info.items()}
        self.minutes = {i: total_minutes(x['time']) for i, x in self.info.items()}
        self.words = Words(k)
        self._named = {}                                # recipe -> every ingredient that its words name

    # ---- reading what somebody types
    def read(self, text, plurals=True):
        """'kip of zalm curry' -> (ingredients, the other words, is one of the ingredients enough?)"""
        found, rest, said, at = [], [], words(text), 0
        while at < len(said):
            for size in range(min(4, len(said) - at), 0, -1):
                name = ' '.join(said[at:at + size])
                hit = self.k.aliases.get((name, 'nl')) or self.k.aliases.get((name, 'en')) or (plurals and self.words.find(name))          # also uien, tomaten
                if hit:
                    found.append(hit)
                    at += size
                    break
            else:
                if said[at] not in NOISE:
                    rest.append(said[at])
                at += 1
        return list(dict.fromkeys(found)), rest, bool(EITHER.search(text))

    def named(self, text):
        """The ingredients in a sentence, in Dutch or English: "ik wil mijn zalm opmaken" -> [salmon]"""
        return self.read(text)[0]

    # ---- comparing with your kitchen
    def home(self, stock):
        """What you have, each with its family: cheddar is also cheese"""
        return {i: set(self.k.family(i)) for i in stock}

    def at_home(self, options, home):
        """The thing in your kitchen that fits this line, or None. Cheddar is cheese, but cheese is not cheddar.

        Not for meat: a chicken breast is a kind of chicken, but no whole chicken. That is a "maybe".
        """
        for mine, family in home.items():
            fits = set(options) & family
            if mine in fits or any(self.k.group[o] != 'meat' for o in fits):
                return mine
        return None

    def maybe(self, options, stock):
        """What you have that may do: it is made from it, it is a part of it, or it is the plain kind (rice for jasmine rice)"""
        for o in options:
            near = [*(self.k.made_from.get(o, ()) if EASY.search(o) else ()), *self.k.family(o)[1:]]      # no chickpeas for chickpea flour
            near += [s for s in stock if self.k.group[s] == 'meat' and o in self.k.family(s)]
            for s in near:
                if s in stock:
                    return s
        return None

    # ---- what you must not have
    def avoid(self, kitchen):
        """-> a function: may we never propose this ingredient to this person?"""
        mine, weak = set(kitchen.get('allergies', [])), kitchen.get('vulnerable', False)
        return lambda i: bool(mine & {a for a, _ in self.k.allergens(i)}) or (weak and self.safety.leave_out(i))

    def allergens(self, recipe, mine):
        """[(ingredient, allergen)] that this recipe has or may have. Empty is no proof that it is safe.

        Strict on purpose: every choice in "tahini or peanut butter" counts, "often contains" counts, and so does an ingredient
        that is only named in the title or in a line we did not understand.
        """
        if not mine:
            return ()
        if recipe not in self._named:
            texts = [self.info[recipe]['title'], *(l.text for l in self.lines[recipe])]
            ids = [o for l in self.lines[recipe] for o in l.options] + [i for t in texts for i in self.read(t, plurals=self.info[recipe]['language'] == 'nl')[0]]
            self._named[recipe] = tuple(dict.fromkeys(ids))
        spoken = self.k.recipe_words.get(recipe, ())
        return tuple(('a word in the recipe', a) for a in sorted(spoken) if a in mine) + tuple((self.k.names[i], a) for i in self._named[recipe] for a in dict.fromkeys(a for a, _ in self.k.allergens(i)) if a in mine)

    def fits(self, recipe, diet):
        """vegan or vegetarian, as far as we can see: every line understood, and every choice known to fit. One doubt = no."""
        if self.k.recipe_words.get(recipe, set()) & ({'meat', 'fish', 'crustacean', 'mollusc'} if diet == 'vegetarian' else ANIMAL):      # "serve with sausage" in the steps
            return False
        return all(l.sure and l.options and all(self.k.diet(o).get(diet) == 'yes' for o in l.options) for l in self.lines[recipe] if not FREE & set(l.options))

    # ---- the search itself
    def compare(self, recipe, home, stock, soon=()):
        """-> Hit, or None when we understand too little of the recipe"""
        needed = [l for l in self.lines[recipe] if l.sure and not FREE & set(l.options)]
        if len(needed) < 2:
            return None
        have, missing, almost, used = 0, [], [], []
        for line in needed:
            mine = self.at_home(line.options, home)
            near = None if mine else self.maybe(line.options, stock)
            if mine:
                have += 1
                used.append(mine)
            elif near:
                almost.append(f'{self.k.names[line.options[0]]}: you have {self.k.names[near]}')
            else:
                missing.append(' or '.join(self.k.names[o] for o in line.options))
        once = lambda some: tuple(dict.fromkeys(some))
        return Hit(recipe, self.info[recipe]['title'], have, once(missing), once(almost), tuple(l.text for l in self.lines[recipe] if not l.sure), once(i for i in used if i in soon))

    def wanted(self, recipe, want, either):
        """Does it use the ingredients you ask for? A kind of it is fine."""
        there = {f for l in self.lines[recipe] if l.sure for o in l.options for f in self.k.family(o)}
        return (any if either else all)(w in there for w in want)

    def find(self, stock, want=(), text='', mine=(), soon=(), limit=24, most_missing=None, either=False, meal='', minutes=None):
        """Best first: has what you ask for, least missing, uses what must go soon, best quality.

        want: ingredients. text: words of the title. meal: 'dinner', 'sweet' ... minutes: at most this long, where the recipe says it.
        """
        home, asked, out = self.home(stock), set(words(text)), []
        for r, info in self.info.items():
            if info['quality'] == 'C' or (meal and self.meal[r] != meal) or not asked <= self.title_words[r]:
                continue
            if minutes and not (self.minutes[r] and self.minutes[r] <= minutes):
                continue
            if want and not self.wanted(r, want, either):
                continue
            hit = self.compare(r, home, stock, soon)
            if not hit or (most_missing is not None and len(hit.missing) > most_missing) or self.allergens(r, mine):
                continue
            out.append(hit)
        return sorted(out, key=self.order)[:limit]

    def order(self, hit):
        """Low = first. A missing thing weighs most; a line we did not understand is half a missing thing."""
        points = len(hit.missing) + len(hit.almost) / 4 + len(hit.unsure) / 2 - len(hit.soon) - .2 * min(hit.have, 8)
        return points, QUALITY[self.info[hit.id]['quality']], hit.title

    def page(self, recipe):
        """Everything of one recipe: the original text and what we understand of it"""
        info = self.info[recipe]
        text = (DB.parent.parent/'catalogue'/info['file']).read_text(encoding='utf-8')
        intro, steps = read_recipe(text)
        lines = [(l, amounts.grams(self.k, l.options[0], l.text) if l.sure and l.options else None) for l in self.lines[recipe]]
        in_the_pan = any(HOT_OIL.search(s) for _, s in steps)
        frying = [l.text for l, w in lines if self.stays_in_the_pan(recipe, l, w, in_the_pan)]
        return {**info, 'intro': intro, 'steps': steps, 'warnings': read_warnings(text), 'lines': [(l, None if l.text in frying else w) for l, w in lines], 'frying': frying}

    def stays_in_the_pan(self, recipe, line, weight, in_the_pan=False):
        """Oil to fry in: most of it is not eaten, so it does not count"""
        if not (line.sure and line.options and self.k.group[line.options[0]] == 'oil and fat'):
            return False
        return bool(re.search(r'(?i)\bfor (?:deep[- ]|shallow[- ])?(?:fat )?frying|to fry|deep[- ]fry', line.text)) or bool(weight and weight.grams >= 200 and (in_the_pan or 'fry' in self.k.recipe_methods.get(recipe, ())))


def meal_of(category, title=''):
    """'Cake recipes' -> sweet. What is in no list is dinner; without a category we do not know."""
    name = words(re.sub(r'\(.*|\b[IVX]+$', '', title).strip())
    if name and len(name) <= 3 and name[-1] in MEALS['not dinner by name']:
        return 'extra'
    if any(set(some.split()) <= set(name) for some in MEALS['not dinner with this word']):
        return 'small'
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
    m = re.match(r'(?i)\s*(?:±|ongeveer|circa|ca\.?|minimaal|voor|about)?\s*(\d+)(?:\s*(?:[–-]|à|á|a|tot|of)\s*\d+)?\s*(?:servings?|persons?|people|portions?|personen|persoon|pers\.?|porties?)?\s*$', text or '')
    return int(m[1]) or None if m else None


WORDS_FOR = {'one': '1', 'an': '1', 'a': '1', 'two': '2', 'three': '3', 'four': '4', 'five': '5', 'six': '6', 'eight': '8', 'ten': '10', 'fifteen': '15', 'twenty': '20', 'thirty': '30'}


def in_digits(text):
    """'for one hour' -> 'for 1 hour', 'half an hour' -> '30 minutes'"""
    text = dutch.time(text)
    text = re.sub(r'(?i)\ba couple(?: of)? (hours?|minutes?)\b', r'2 \1', text)
    text = re.sub(r'(?i)\b(?:several|a few) (hours?|minutes?)\b', r'3 \1', text)
    text = re.sub(r'(?i)\b(?:about )?half an? hour\b|\ba half[- ]hour\b', '30 minutes', text)
    text = re.sub(r'(?i)\b(one|an|two) (?:and a half hours?|hours? and a half)\b', lambda m: {'two': '150'}.get(m[1].lower(), '90') + ' minutes', text)
    return re.sub(rf'(?i)\b({"|".join(WORDS_FOR)})(?: more| full| additional)? (minutes?|hours?)\b', lambda m: f'{WORDS_FOR[m[1].lower()]} {m[2]}', text)


def minutes(text):
    """'bake for 25–30 minutes' -> 25, for the timer. None when the time depends on something: "20 minutes per 450 g"."""
    text = in_digits(text)
    m = re.search(r'(?<![\d./])(\d+(?:\.\d+)?)(½)?(?:\s*(?:-|–|to)\s*\d+(?:\.\d+)?½?)?\s*(minutes?|mins?|hours?|hrs?)\b(?!\s*(?:per|for each|for every|a pound|a side|on each|each|before|/))', text)
    if not m or re.search(r'\b(?:minutes?|mins?|hours?|hrs?)\s*(?:per|for each|for every|a pound|/)', text):
        return None
    return (float(m[1]) + (.5 if m[2] else 0)) * (60 if m[3].startswith('h') else 1)
