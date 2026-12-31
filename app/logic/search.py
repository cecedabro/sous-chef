"""Reading what somebody types in the search box of Cook. Plain code, no AI. In this order:

1. The name of a dish comes first: a title with all the words is found, and words that stand together in a title are that dish.
2. Other names of the same dish, in Dutch and English: search-words.yaml.
3. A word that is a fact becomes the filter that we already have: snel, italiaans, ontbijt, vegan.
4. A word that we do not know at all is compared with the words we do know. What must not be in a dish is never guessed.
"""
import collections
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from engine import dutch
from engine.matching import words
from engine.recipe_text import SOUP_WORDS
from . import avoid
from .filters import DIETS, DISHES, LEVELS
from .find import NOISE, WITHOUT

WORDS = yaml.safe_load(Path(__file__).with_name('search-words.yaml').read_text(encoding='utf-8'))
SOURCED = Path(__file__).resolve().parents[2]/'knowledge/search-words.yaml'       # the list of the sources chat: dishes with their names, and everyday words
FACTS = ('minutes', 'meal', 'cuisine', 'diet', 'effort', 'dish')                # what a word can say: a filter of Wish, or the meal
JOIN = {'with', 'and', 'alla', 'al', 'ai', 'met', 'en', 'con', 'de', 'the', 'a', 'an', 'la', 'le', 'in', 'van'}      # these do not part the words of a name
TOKEN = re.compile(r"[^\W\d_]+(?:'[^\W\d_]+)?")
MINUTES = re.compile(r'(?i)\b(?:(?:under|within|in|max|maximaal|onder|binnen)\s+)?(\d{1,3})\s*(?:min|mins|minutes|minuten)\b\.?')


@dataclass(frozen=True)
class Tag:
    word: str                   # as typed
    name: str                   # the filter: 'minutes', 'meal', 'cuisine', 'diet'
    value: object


@dataclass(frozen=True)
class Asked:
    """What we understood, and what we did with it. See docs/areas/engine.md"""
    typed: str
    left: str                   # what stays in the box: without the words that became a filter
    corrected: tuple = ()       # ((typed, used instead), ...)
    tags: tuple = ()
    out: tuple = ()             # ingredients that must not be in it
    allergens: tuple = ()
    unknown: tuple = ()         # words after "zonder" that we do not know
    stop: bool = False          # something sounds like "leave this out" and we do not understand it: show no dishes
    meant: str = ''             # then: the text as we think it was meant, to ask. Never searched by itself
    want: tuple = ()
    words: tuple = ()
    either: bool = False
    names: tuple = ()           # the words as the name of a dish: these titles come first
    only: bool = False          # the words stand together in a title: only that dish

    def tag(self, name):
        return next((t.value for t in self.tags if t.name == name), None)


class Search:
    def __init__(self, finder, sourced=None):
        """sourced: what knowledge/search-words.yaml says, or nothing when we do not have it"""
        self.finder, self.k = finder, finder.k
        if sourced is None:
            sourced = yaml.safe_load(SOURCED.read_text(encoding='utf-8')) if SOURCED.exists() else {}
        shown = [(r, [w.removesuffix("'s").rstrip("'") for w in words(x['title'])]) for r, x in finder.info.items() if x['quality'] != 'C']
        self.titles = [(r, ' '.join(w for w in t if w not in JOIN)) for r, t in shown]
        self.count = collections.Counter(w for _, t in shown for w in set(t))
        self.pairs = {pair for _, t in self.titles for pair in zip(t.split(), t.split()[1:])}
        self.same = [[tuple(w for w in words(x) if w not in JOIN) for x in row] for row in WORDS['same']]
        self.tags = {w: (name, value) for name, some in WORDS['tags'].items() for value, typed in some.items() for w in typed}
        every = [*sourced.get('dishes', ()), *sourced.get('words', ())]
        self.facts, self.dishes = [], {}            # [(name as typed, filter, value)], {words of a name: the recipes that are that}
        for entry in every:
            if 'is' in entry:
                self.facts += [(n, key, fact) for n in entry['names'] for key, value in entry['is'].items() if key in FACTS and not SOUP_WORDS & set(words(n)) and (fact := self.fact(key, value)) is not None]
            else:
                found = self.titled(entry['titles'], entry.get('not', ()))
                for n in entry['names']:
                    self.dishes[tuple(words(n))] = self.dishes.get(tuple(words(n)), frozenset()) | found
        self.facts.sort(key=lambda x: -len(x[0]))                              # "snelle hap" before "snel"
        self.spelled = set(self.count) | {w for name, _ in self.k.aliases for w in name.split()} | {w for row in self.same for x in row for w in x} | {w for x in self.tags for w in words(x)} | {w for e in every for n in e['names'] for w in words(n)}
        self.known = self.spelled | NOISE | JOIN | SOUP_WORDS | {w for part in ('cuisines', 'diets', 'leave out', 'dishes') for x in dutch.WORDS[part] for w in words(x)} | {w for c in self.k.every_cuisine for w in words(c)} | {'zonder', 'without', 'geen', 'no', 'or', 'of', 'free', 'vrij', 'minute', 'minutes', 'minuten', 'mins'}
        self.ends = {w[-n:] for w in self.count for n in range(4, len(w) + 1)}      # soep in tomatensoep

    def fact(self, key, value):
        """cuisine and effort may be one or more, the rest is one. What we do not have is None: a word in a list may never break the page"""
        known = {'cuisine': self.k.every_cuisine, 'effort': LEVELS, 'diet': DIETS, 'dish': DISHES, 'meal': set(self.finder.meal.values())}
        if key == 'minutes':
            return value if isinstance(value, int) else None
        some = tuple(value) if isinstance(value, (list, tuple)) else (value,)
        if key in ('cuisine', 'effort'):
            return tuple(x for x in some if x in known[key]) or None
        return some[0] if len(some) == 1 and some[0] in known[key] else None

    def titled(self, titles, but):
        """The recipes with all words of one of these in their title, without those with all words of one of `but`"""
        said = lambda some: [words(x) for x in some]
        titles, but = said(titles), said(but)
        has = lambda r, some: any(x and all(self.finder.in_title(w, r) for w in x) for x in some)
        return frozenset(r for r, _ in self.titles if has(r, titles) and not has(r, but))

    # ---- spelling
    def strange(self, word):
        return len(word) >= 4 and word not in self.known and word not in self.ends and not self.finder.words.find(word)

    def guess(self, word, among=None):
        """The known word that is closest: one letter off, or two in a long word. A short word must begin the same. None = no idea"""
        most, best = 1 if len(word) <= 5 else 2, None
        for other in among or self.spelled:
            if abs(len(other) - len(word)) <= most and (len(word) > 5 or other[0] == word[0]) and other not in avoid.MARKS:
                off = distance(word, other, most)
                if off <= most and (best is None or (off, -self.count[other], other) < best):
                    best = off, -self.count[other], other
        return best and best[2]

    def spell(self, text):
        """-> (the text with the unknown words put right, what was changed)"""
        changed = []

        def one(m):
            said = words(m[0])
            if len(said) != 1 or not self.strange(said[0]) or not (other := self.guess(said[0])):
                return m[0]
            changed.append((m[0], other))
            return other
        return TOKEN.sub(one, text), tuple(changed)

    # ---- what must not be in it
    def known_word(self, word):
        said = words(word)
        return all(w in self.known or w in self.ends for w in said) or bool(self.finder.words.find(word))

    def ordinary(self, word):
        """A word that stands in many of our titles: "green". Spelled right, so never taken for a mistake in "geen"."""
        return all(self.count[w] >= 5 for w in words(word))

    def beside(self, first, second):
        """Do these two stand side by side in one of our titles?"""
        said = words(f'{first} {second}') if first and second else []
        return len(said) > 1 and all(pair in self.pairs for pair in zip(said, said[1:]))

    def doubtful(self, text, typed):
        """text: after avoid.plain. typed: as it was. -> None when what must be left out is clear, else what we think was meant ('' = no idea)"""
        rest, out, allergens, unknown = self.finder.without(text)
        marks = avoid.doubt(rest, self.known_word, self.beside, lambda a, b: distance(a, b, 1) <= 1, self.ordinary)
        food = self.finder.read(rest)[0] or any(w in avoid.LEAVE for w in TOKEN.findall(rest.lower()))
        if not (marks or food and avoid.denies(rest, self.beside) or unknown and avoid.ALONE.search(typed)) and not (WITHOUT.search(text) and rest != text.strip() and not (out or allergens or unknown)):     # "zonder i": read, and nothing came of it
            return None
        better = rest
        for a, b, now in reversed(marks):
            better = better[:a] + now + better[b:]

        def one(m):                                                                 # also the food next to it: penut -> peanut
            w = m[0].lower()
            end = next((x for x in avoid.SUFFIX if w.endswith(x) and len(w) > len(x)), '')
            food = w.removesuffix(end)
            if food in avoid.LEAVE or food in avoid.SAID or self.known_word(food) or len(food) < 3:
                return m[0]
            return (self.guess(food, avoid.LEAVE) or self.guess(food) or food) + end
        better = TOKEN.sub(one, better)
        return better if marks and better != rest and not (WITHOUT.search(better) is None and avoid.doubt(better, self.known_word, self.beside, lambda a, b: False, self.ordinary)) else ''

    # ---- the name of a dish
    def variants(self, said):
        """The words, and the same with another name for a part of them"""
        out = [said]
        for row in self.same:
            for name in row:
                for at in range(len(said) - len(name) + 1):
                    if said[at:at + len(name)] == name:
                        out += [said[:at] + other + said[at + len(name):] for other in row if other != name]
        return tuple(dict.fromkeys(out))

    def together(self, names):
        """The names that stand, two words or more, side by side in a title"""
        return [n for n in names if len(n) > 1 and any(f' {" ".join(n)} ' in f' {t} ' for _, t in self.titles)]

    # ---- all of it
    def read(self, text, exact=False):
        """text: as typed. exact: do not touch the spelling. -> Asked"""
        text_ = avoid.plain(text)
        meant = self.doubtful(text_, text)
        if meant is not None:
            return Asked(text, text, stop=True, meant=meant)
        rest, out, allergens, unknown = self.finder.without(text_)
        rest, changed = (rest, ()) if exact else self.spell(rest)
        said = tuple(w for w in words(rest) if w not in JOIN)
        named = bool(self.together(self.variants(said)))                       # "french toast" is a dish, not something French
        tags, used = [], []

        def tag(typed, name, value):
            tags.append(Tag(typed, name, value))
            used.append(typed)
        seen = rest
        for name, key, value in ([] if named else self.facts):
            if m := re.search(rf'(?i)(?<!\w){r"[\s-]+".join(map(re.escape, name.split()))}(?!\w)', seen):
                if not any(t.name == key for t in tags):
                    tag(m[0], key, value)
                    seen = seen[:m.start()] + ' ' + seen[m.end():]
        for typed in TOKEN.findall(seen):
            low = typed.lower()
            if low in dutch.WORDS['diets']:
                tag(typed, 'diet', dutch.WORDS['diets'][low])
            elif named:
                continue
            elif low in self.tags:
                tag(typed, *self.tags[low])
            elif (found := dutch.cuisine(low) or ' '.join(words(low))) in self.k.every_cuisine and not any(t.name == 'cuisine' for t in tags):
                tag(typed, 'cuisine', (found,))
        if not named and (m := MINUTES.search(rest)):
            tag(m[0], 'minutes', int(m[1]))
        left = text
        for typed in used:
            rest, left = (re.sub(rf'(?i)\b{re.escape(typed)}(?!\w)', ' ', x) for x in (rest, left))
            left = next((re.sub(rf'(?i)\b{re.escape(was)}\b', ' ', left) for was, now in changed if now == typed), left)
        want, other, either = self.finder.asked(rest)
        content = tuple(w for w in words(rest) if w not in JOIN and (w not in NOISE))
        names = () if either or not content else self.variants(content)
        soup = bool(SOUP_WORDS & set(content)) or 'soup' in other          # "tomato soup" stays every soup with tomato
        only = bool(names) and not soup and bool(self.together(names))
        said_or = self.variants(content) if content else ()                    # also with another name: "spagetti bolognaise" -> "spagetti bolognese"
        for size in range(len(content), 0, -1):                                # a dish of the list, the longest run of words first
            runs = [(x[at:at + size], x[:at] + x[at + size:]) for x in said_or for at in range(len(x) - size + 1)]
            if found := next((self.dishes[x] for x, over in runs if x in self.dishes and not (over and self.finder.read(' '.join(over))[0])), None):      # "pizza dough salami" asks for salami too
                names, only = (*names, found), only or size == len(content) > 1 and not either and not soup        # one word: its titles first, then the rest
                break
        meals = [self.finder.meal[r] for r, _ in self.titles if any(self.finder.called(r, n) for n in names)]
        if (not want or len(names) > 1) and meals and 2 * meals.count('dinner') < len(meals) and not any(t.name == 'meal' for t in tags):
            tags.append(Tag('', 'meal', ''))                                    # a dish that is mostly eaten at another time: look everywhere
        return Asked(text, ' '.join(left.split()), changed, tuple(tags), tuple(out), tuple(allergens), tuple(unknown), False, '', tuple(want), tuple(other), either, names, only)


def distance(a, b, most):
    """How many letters off: left out, added, changed, or two swapped. More than `most`: most + 1"""
    before, last = None, list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        now = [i]
        for j, y in enumerate(b, 1):
            cost = min(last[j] + 1, now[j - 1] + 1, last[j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                cost = min(cost, before[j - 2] + 1)
            now.append(cost)
        if min(now) > most:
            return most + 1
        before, last = last, now
    return last[-1]
