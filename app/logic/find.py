"""Find a dish in the catalogue. Plain code, no AI: it counts what you have and what is missing."""
import collections
import dataclasses
import re
import threading
from dataclasses import dataclass
from functools import cached_property

from engine import dutch
from engine.allergens import ANIMAL
from engine.answer import NO, UNKNOWN, YES, Answer
from engine.homemade import Homemade
from engine.knowledge import DB
from engine.matching import words
from engine.portion import Line, weigh
from engine.recipe_text import MEALS, SOUPS_ANYWAY, SOUP_WORDS, is_soup, meal_of, read_recipe, read_warnings, total_minutes
from engine.safety import Safety
from engine.words import Words

FREE = {'water', 'ice', 'salt', 'black-pepper'}          # everybody has these: never "you only need salt"
EASY = re.compile(r'-(?:juice|zest|crumbs?|paste|yolk|white)$|^(?:ground|grated|minced|chopped|sliced|crushed|toasted|cooked|boiled|mashed)-')      # what you make at the counter from the whole thing
QUALITY = {'A': 0, 'B': 1, 'C': 2}                      # how well we could read the recipe
NOISE = set(MEALS['words that say nothing'])
WITHOUT = re.compile(r'(?i)\b(?:zonder|without|geen|no)\s+(.+?)(?=\s+(?:met|with|maar|but)\s|$)|\b(\S+)(?:vrije?|[- ]free)\b')          # "kip zonder ui", "glutenvrij"
ANY_MEAT = {'raw-meat', 'mixed-meat'}                    # what "vlees" and "meat" are in our list
PORK = re.compile(r'(?i)(?<!turkey )(?<!beef )(?<!chicken )(?<!lamb )\b(?:pork|varkens?\w*|sausages?|\w*worst(?:jes)?|bacon|lard|ham|hamblokjes|spek\w*|chorizo|pancetta|prosciutto|guanciale|salami|pepperoni|bratwurst|hot ?dogs?|gehakt)\b')      # a sausage that does not say which meat may be pork
DISH_WORDS = {'ramen': 'ramen-noodle'}                 # typed alone this is the dish, not only the noodles in it
EITHER = re.compile(r'\b(?:or|of)\b', re.I)             # "kip of zalm"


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


class Recent:
    """Keeps the last answers, for a slider that asks nearly the same again and again"""
    def __init__(self, size):
        self.size, self.some, self.lock = size, collections.OrderedDict(), threading.Lock()

    def get(self, key, make):
        with self.lock:
            if key in self.some:
                self.some.move_to_end(key)
                return self.some[key]
        out = make()
        with self.lock:
            self.some[key] = out
            while len(self.some) > self.size:
                self.some.popitem(last=False)
        return out


class Finder:
    def __init__(self, k, safety=None):
        self.k, self.safety = k, safety or Safety(k)
        self.info = k.recipe_info()
        self.lines = collections.defaultdict(list)      # recipe -> its lines
        for recipe, _, text, sure, options in k.recipe_lines():
            self.lines[recipe].append(Line(text, sure, options))
        self.title_words = {i: {v for w in words(x['title']) for v in (w, w.removesuffix("'s").rstrip("'"))} for i, x in self.info.items()}      # also shepherds for Shepherd's
        self.meal = {i: meal_of(x['category'], x['title']) for i, x in self.info.items()}
        self.soups = {i for i, x in self.info.items() if is_soup(x['category'], x['title'])}
        self._title_has = {}                            # recipe -> the ingredients that its title names, each with its family
        self.minutes = {i: total_minutes(x['time']) for i, x in self.info.items()}
        self.words = Words(k)
        self._diets = {}                                # (recipe, diet) -> Answer
        self.allergens_in = {i: tuple(dict.fromkeys(a for a, _ in k.allergens(i))) for i in k.names}
        self.all_allergens = {a for some in self.allergens_in.values() for a in some}
        self._like = {}                                 # ingredient -> everything that is a kind of it, or made from it
        self._leave_out = {}                            # ingredient -> not for somebody who is vulnerable?
        self._near, self._compared = Recent(4), Recent(4)                                      # what is in the kitchen -> what fits which line, and each recipe next to it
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

    def asked(self, text):
        """Like read, for the search box: 'tomatensoep' and 'tomato soup' -> ([tomato], ['soup'], False), so every soup with tomato

        Not for the lines of a recipe: there "a can of tomato soup" is one thing."""
        def apart(m):                                                      # kippensoep -> kippen soup, only when we know what is in front
            found, rest, _ = self.read(m[1])
            return f'{m[1]} soup' if found and not rest else m[0]
        text = re.sub(r'(?i)\b(\w{2,}?)-?(?:soep|soup)(?:en|s)?\b', apart, text)
        dishes = [w for w in DISH_WORDS if re.search(rf'(?i)\b{w}\b(?![\s-]*noodle)', text)]
        soup = SOUP_WORDS & set(words(text))
        names = [n for n in SOUPS_ANYWAY if re.search(rf'(?i)\b{n}\b', text)]          # "scotch broth" is no whisky with stock
        for w in (*SOUP_WORDS, *dishes, *names):
            text = re.sub(rf'(?i)\b{w}\b', ' ', text)
        found, rest, either = self.read(text)
        return found, [*rest, *(w for n in names for w in n.split()), *dishes, *(['soup'] if soup else [])], either

    def title_has(self, recipe):
        if recipe not in self._title_has:
            found = self.asked(self.info[recipe]['title'])[0]
            self._title_has[recipe] = {f for i in found for f in self.k.family(i)}
        return self._title_has[recipe]

    def without(self, text):
        """'kip zonder ui en noten' -> ('kip', [onion], [nut], []): what is left to look for, what must not be in it, and the words we do not know"""
        ingredients, allergens, unknown = [], [], []

        def take(m):
            text, tail = self.first_only(m[1]) if m[1] else (m[2], '')
            said = [w for w in re.split(r'[\s,]+', text.lower()) if w in dutch.WORDS['leave out']]
            found, rest, _ = self.read(' '.join(w for w in re.split(r'[\s,]+', text) if w.lower() not in said))
            if not found and not said and not (m[1] and re.match(r'(?i)zonder|without|geen', m[0])):
                return m[0]                                                # "no bake cheesecake", "smoke-free"
            allergens.extend(dutch.WORDS['leave out'][w] for w in said)
            ingredients.extend(found)
            unknown.extend(rest)
            return f' {tail} '
        return WITHOUT.sub(take, text).strip(), list(dict.fromkeys(ingredients)), list(dict.fromkeys(allergens)), unknown

    def first_only(self, text):
        """'ui kip' -> ('ui', 'kip'): without the onion, with the chicken. 'ui en kip' and 'noten pinda' stay whole: of allergies we rather leave out too much."""
        *before, last = re.split(r'(,|\b(?:en|of|and|or)\b)', text)
        said = last.split()
        for size in range(len(said) - 1, 0, -1):
            found, rest, _ = self.read(' '.join(said[:size]))
            allergen = size == 1 and said[0].lower() in dutch.WORDS['leave out']
            if (allergen or len(found) == 1 and not rest) and not any(w.lower() in dutch.WORDS['leave out'] for w in said[size:]):
                return ''.join(before) + ' ' + ' '.join(said[:size]), ' '.join(said[size:])
        return text, ''

    def is_meat(self, ingredient):
        """Also what is made from it: chicken stock, lard"""
        k = self.k
        line = k.family(ingredient)
        return any(k.group[x] == 'meat' for y in line for x in (y, *k.made_from.get(y, ())))

    def has_any(self, recipe, ingredients):
        """Is one of these, or a kind of it, in the recipe, or named in it? Strict: one choice of two counts."""
        if ANY_MEAT & set(ingredients) and ('meat' in self.k.recipe_words.get(recipe, ()) or any(map(self.is_meat, self.all_named(recipe)))):
            return True
        if 'pork' in ingredients and PORK.search(' '.join([self.info[recipe]['title'], *(l.text for l in self.lines[recipe])])):
            return True
        return any(self.comes_from(there, i) for there in self.all_named(recipe) for i in ingredients)

    def contains(self, recipe, i):
        """has_any for one ingredient, quick enough to ask of every recipe"""
        if i == 'pork' or i in ANY_MEAT:
            return self.has_any(recipe, [i])
        if i not in self._like:
            self._like[i] = {there for there in self.k.names if self.comes_from(there, i)}
        return not self._like[i].isdisjoint(self.all_named(recipe))

    def comes_from(self, there, i):
        """Is it a kind of i, made from i, or named after it? Garlic powder has garlic, and chicken stock has chicken. Coconut milk has no milk."""
        k = self.k
        line = k.family(there)
        if i in line or any(i in k.family(y) for x in line for y in k.made_from.get(x, ())):
            return True
        return k.group[i] != 'dairy and egg' and there != 'sweet-potato' and bool(re.search(rf'\b{re.escape(k.names[i])}\b', k.names[there]))

    @cached_property
    def homemade(self):
        """From an ingredient to the recipes for it: homemade.ways('pizza-dough', on=recipe)"""
        return Homemade(self.k)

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

    def nearest(self, stock):
        """-> a function: options of a line -> (what you have of it, or else what may do). It remembers its answers as long as the same things are in the kitchen"""
        known, home, order = self._near.get(tuple(stock), dict), self.home(stock), list(stock)
        fits = collections.defaultdict(list)                               # cheese -> [the places in your kitchen of cheddar and brie]
        for n, i in enumerate(order):
            for f in home[i]:
                fits[f].append(n)

        def near(options):
            if options not in known:
                some = sorted({n for o in options for n in fits.get(o, ())})
                mine = self.at_home(options, {order[n]: home[order[n]] for n in some}) if some else None
                known[options] = mine, None if mine else self.maybe(options, stock)
            return known[options]
        return near

    # ---- what you must not have
    def avoid(self, kitchen):
        """-> a function: may we never propose this ingredient to this person?"""
        mine, weak = set(kitchen.get('allergies', [])), kitchen.get('vulnerable', False)
        def never(i):
            if weak and i not in self._leave_out:
                self._leave_out[i] = self.safety.leave_out(i)
            return not mine.isdisjoint(self.allergens_in[i]) or weak and self._leave_out[i]
        return never

    def allergens(self, recipe, mine):
        """[(ingredient, allergen)] that this recipe has or may have. Empty is no proof that it is safe.

        Strict on purpose: every choice in "tahini or peanut butter" counts, "often contains" counts, and so does an ingredient
        that is only named in the title or in a line we did not understand.
        """
        if not mine:
            return ()
        self.all_named(recipe)
        spoken = self.k.recipe_words.get(recipe, ())
        return tuple(('a word in the recipe', a) for a in sorted(spoken) if a in mine) + tuple((self.k.names[i], a) for i in self._named[recipe] for a in self.allergens_in[i] if a in mine)

    def all_named(self, recipe):
        """Every ingredient of the recipe, every choice, and what its title and its unclear lines name"""
        if recipe not in self._named:
            texts = [self.info[recipe]['title'], *(l.text for l in self.lines[recipe])]
            ids = [o for l in self.lines[recipe] for o in l.options] + [i for t in texts for i in self.read(t, plurals=self.info[recipe]['language'] == 'nl')[0]]
            self._named[recipe] = tuple(dict.fromkeys(ids))
        return self._named[recipe]

    def fits(self, recipe, diet):
        """vegan or vegetarian, as far as we can see: every line understood, and every choice known to fit. One doubt = no."""
        if self.k.recipe_words.get(recipe, set()) & ({'meat', 'fish', 'crustacean', 'mollusc'} if diet == 'vegetarian' else ANIMAL):      # "serve with sausage" in the steps
            return False
        return all(l.sure and l.options and all(self.k.diet(o).get(diet) == 'yes' for o in l.options) for l in self.lines[recipe] if not FREE & set(l.options))

    def suits(self, recipe, diet):
        """-> Answer. diet: 'no meat' (fish is fine), 'vegetarian', 'vegan', or 'meat' for a dish that has it. Stricter than a label: one line we do not understand is unknown."""
        if (recipe, diet) not in self._diets:
            self._diets[recipe, diet] = self._suits(recipe, diet)
        return self._diets[recipe, diet]

    def _suits(self, recipe, diet):
        lines = [l for l in self.lines[recipe] if not FREE & set(l.options)]
        unclear = tuple(f'we do not understand "{l.text}"' for l in lines if not (l.sure and l.options))
        if diet in ('no meat', 'meat'):
            if self.has_any(recipe, ANY_MEAT):
                return Answer(YES if diet == 'meat' else NO, ('it has meat, or its words name meat',))
            return Answer(UNKNOWN, unclear) if unclear else Answer(NO if diet == 'meat' else YES, ('no line and no word names meat',))
        if self.fits(recipe, diet):
            return Answer(YES, (f'every line is known to be {diet}',))
        if spoken := self.k.recipe_words.get(recipe, set()) & ({'meat', 'fish', 'crustacean', 'mollusc'} if diet == 'vegetarian' else ANIMAL):
            return Answer(NO, (f'its words name {", ".join(sorted(spoken))}',))
        never = tuple(f'"{l.text}" is not {diet}' for l in lines if l.sure and l.options and all(self.k.diet(o).get(diet) == 'no' for o in l.options))
        return Answer(NO, never) if never else Answer(UNKNOWN, unclear or (f'we do not know of every ingredient if it is {diet}',))

    # ---- the search itself
    def compare(self, recipe, near):
        """-> (Hit without what must be used soon, what it uses of yours), or (None, ()) when we understand too little of the recipe. near: from nearest()"""
        needed = [l for l in self.lines[recipe] if l.sure and not FREE & set(l.options)]
        if len(needed) < 2:
            return None, ()
        have, missing, almost, used = 0, [], [], []
        for line in needed:
            mine, other = near(line.options)
            if mine:
                have += 1
                used.append(mine)
            elif other:
                almost.append(f'{self.k.names[line.options[0]]}: you have {self.k.names[other]}')
            else:
                missing.append(' or '.join(self.k.names[o] for o in line.options))
        once = lambda some: tuple(dict.fromkeys(some))
        return Hit(recipe, self.info[recipe]['title'], have, once(missing), once(almost), tuple(l.text for l in self.lines[recipe] if not l.sure), ()), once(used)

    def wanted(self, recipe, want, either):
        """Does it use the ingredients you ask for? A kind of it is fine."""
        there = {f for l in self.lines[recipe] if l.sure for o in l.options for f in self.k.family(o)}
        return (any if either else all)(w in there for w in want)

    def find(self, stock, want=(), text='', mine=(), soon=(), limit=24, most_missing=None, either=False, meal='', minutes=None, names=(), named_only=False):
        """Best first: has what you ask for, least missing, uses what must go soon, best quality.

        want: ingredients. text: words of the title. meal: 'dinner', 'sweet' ... minutes: at most this long, where the recipe says it.
        names: names of a dish, each a tuple of words. A title with all words of one comes first, also without what you want. named_only: nothing else
        """
        near, compared, asked, out = self.nearest(stock), self._compared.get(tuple(stock), dict), set(words(text)), []
        titled = {}
        soup = bool(SOUP_WORDS & asked)                                     # a soup that is called after the food comes first
        named = lambda r: (any if either else all)(w in self.title_has(r) for w in want)
        for r, info in self.info.items():
            if info['quality'] == 'C' or (meal and self.meal[r] != meal):
                continue
            by_name = next((n for n, name in enumerate(names) if self.called(r, name)), None)      # 0: the words as typed
            by_name, place = by_name is not None, by_name
            if not by_name and (named_only or not all(self.in_title(w, r) for w in asked)):
                continue
            if minutes and not (self.minutes[r] and self.minutes[r] <= minutes):
                continue
            if want and not (by_name or self.wanted(r, want, either) or soup and named(r)):
                continue
            if r not in compared:
                compared[r] = self.compare(r, near)
            hit, uses = compared[r]
            if not hit or (most_missing is not None and len(hit.missing) > most_missing) or self.allergens(r, mine):
                continue
            if by_name:
                titled[r] = 0 if place == 0 else 1                         # as typed before another name for it
            must = tuple(i for i in uses if i in soon)
            out.append(dataclasses.replace(hit, soon=must) if must else hit)
        dishes = DISH_WORDS.keys() & asked                                  # "ramen": the dish itself before what only has its noodles
        first = (lambda r: not dishes <= self.title_words[r]) if dishes else (lambda r: not named(r)) if soup and want else (lambda r: False)
        return sorted(out, key=lambda h: (titled.get(h.id, 2), first(h.id), self.order(h)))[:limit]

    def called(self, recipe, name):
        """name: words that must all be in the title, or the recipes of a dish from the list of app/logic/search.py"""
        return recipe in name if isinstance(name, frozenset) else all(self.in_title(w, recipe) for w in name)

    def in_title(self, word, recipe):
        """A word of the title. In Dutch also the end of one: soep in tomatensoep. And what an English cook calls it: soup.

        "soup" and "soep" are every soup, also one with another name."""
        if word in SOUP_WORDS:
            return recipe in self.soups
        if word in DISH_WORDS and self.contains(recipe, DISH_WORDS[word]):
            return True
        there = self.title_words[recipe]
        if word in there or dutch.WORDS['dishes'].get(word) in there:
            return True
        return self.info[recipe]['language'] == 'nl' and len(word) >= 4 and any(w.endswith(word) for w in there)

    def order(self, hit):
        """Low = first. A missing thing weighs most; a line we did not understand is half a missing thing."""
        points = len(hit.missing) + len(hit.almost) / 4 + len(hit.unsure) / 2 - len(hit.soon) - .2 * min(hit.have, 8)
        return points, QUALITY[self.info[hit.id]['quality']], hit.title

    def page(self, recipe):
        """Everything of one recipe: the original text and what we understand of it"""
        info = self.info[recipe]
        text = (DB.parent.parent/'catalogue'/info['file']).read_text(encoding='utf-8')
        intro, steps = read_recipe(text)
        lines, frying = weigh(self.k, recipe, self.lines[recipe], steps)
        return {**info, 'intro': intro, 'steps': steps, 'warnings': read_warnings(text), 'lines': lines, 'frying': frying}
