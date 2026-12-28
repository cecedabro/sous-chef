"""Tonight: three dishes with a reason, and one small thing to learn at the stove.

Plain rules, no AI. The dishes come from `find.py`. The lessons are in knowledge/lessons.yaml, each with its source.
"""
import collections
import random
import re
import time
from pathlib import Path

import yaml

from engine import tools
from engine.answer import NO, YES
from engine.recipe_text import servings, times
from .find import FREE

ROOT = Path(__file__).resolve().parent.parent.parent
LESSONS = yaml.safe_load((ROOT/'knowledge/lessons.yaml').read_text(encoding='utf-8'))['lessons']
QUICK = 40                              # minutes
EVENING = 75                            # for what must be used today
LONGEST = 120                           # not tonight
TO_BUY = 4                              # things that may be missing
MAIN = {'meat', 'fish', 'plant protein and pulse'}
SMALL = {'onion', 'garlic', 'shallot', 'scallion', 'ginger', 'chili-pepper', 'celery', 'red-onion'}      # in a dish, but never what it is about
FRESH = MAIN | {'vegetable', 'fruit', 'dairy and egg'}
UNTIL = re.compile(r'(?i)\b(?:until|till)\b.*\b(?:tender|done|cooked|soft|reduced|thick\w*|absorbed|evaporated)|\b(?:tot|totdat)\b.*\b(?:gaar|zacht|bruin|dik)|\bgaar\b|\b(?:cook|boil|simmer|add) (?:the |your )?(?:rice|potato(?:es)?|pasta|beans)\b')
NO_CLOCK = 20                           # minutes for a step that only says "until tender"
OVEN = re.compile(r'(?i)\b(?:bake|roast)\b(?! (?:sheet|tin|pan|dish|powder|soda))|\bin (?:the|a|de|een) (?:\w+ ){0,2}oven\b')
IN_THE_OVEN = 30                        # minutes for a step that bakes and does not say how long
REAL_PART = {'meat': 150, 'fish': 150, 'vegetable': 100, 'plant protein and pulse': 100}      # grams in the whole dish. Less does not use it up
SHORTLIST = 60                          # dishes we look at more closely
MUST_WAIT = re.compile(r'(?i)\b(?:overnight|the night before|nacht|dag van tevoren|marineer|weken|refrigerate for (?:at least )?\d+ hours|marinate for (?:at least )?\d+ hours|soak)\b')

GRILL = re.compile(r'(?i)\b(?:charcoal|wood chips|smoker|houtskool)\b')             # not on a weekday, and not for everybody


def fits(k, lesson, text, ingredients):
    """Is this step about it? Its words must be there, and in the same step something of the dish that the lesson is about."""
    if not re.search(lesson['step'], text, re.I) or re.search(lesson.get('not', r'(?!)'), text, re.I):
        return False
    needs = set(lesson.get('needs') or ())
    return not needs or any(needs & {*k.family(i), 'group:' + k.group[i]} and named(k, i, text) for i in ingredients)


def named(k, ingredient, text):
    """A chicken thigh is in "brown the thighs", and in "brown the meat" too"""
    names = {w for f in k.family(ingredient) for w in (*k.names[f].split(), k.dutch[f].split()[-1]) if len(w) > 2} | ({'meat', 'vlees'} if k.group[ingredient] == 'meat' else set())
    return bool(re.search(rf"(?i)\b(?:{'|'.join(map(re.escape, names))})(?:e?s|en)?\b", text)) if names else False


def lesson_for(k, steps, ingredients, learned=()):
    """-> (number of the step, id, lesson) that you do not know yet, or None. The earliest in the file that fits."""
    for name, lesson in LESSONS.items():
        if name in learned:
            continue
        for n, (_, text) in enumerate(steps):
            if fits(k, lesson, text, ingredients):
                return n, name, lesson
    return None


def time_of(info, steps, lines):
    """-> (minutes, is it our own estimate?). The recipe itself first, unless its own steps take clearly longer.

    Else: the times in the steps, and a minute and a half for each ingredient.
    """
    def one(text):
        return sum(times(text)) or (IN_THE_OVEN if OVEN.search(text) else NO_CLOCK if UNTIL.search(text) else 1)

    told = sum(sum(times(text)) for _, text in steps)
    if info and told <= info * 1.25:
        return info, False
    return (told if info else sum(one(text) for _, text in steps) + 1.5 * lines), True


class Tonight:
    def __init__(self, k, finder, cuisines_of):
        self.k, self.finder, self.cuisines_of = k, finder, cuisines_of
        self._seen, self._mains = {}, {}

    def look(self, recipe):
        """Time and steps of one dish, read once"""
        if recipe not in self._seen:
            page = self.finder.page(recipe)
            time, guess = time_of(self.finder.minutes[recipe], page['steps'], len(page['lines']))
            weighs = collections.Counter()
            for l, w in page['lines']:
                if l.sure and w:
                    weighs.update({l.options[0]: w.grams})
            self._seen[recipe] = dict(weighs=weighs, steps=page['steps'], minutes=time, guess=guess, waits=any(MUST_WAIT.search(t) or GRILL.search(t) for t in [*(t for _, t in page['steps']), *(l.text for l, _ in page['lines'])]),
                                      ingredients=[o for l, _ in page['lines'] if l.sure for o in l.options[:1]], servings=servings(page['servings']))
        return self._seen[recipe]

    def warm(self, rest=.002):
        """Read every dinner once, right after the start, so nobody waits for it later. It takes a few seconds and lets pages go first"""
        for recipe in self.finder.info:
            self.finder.all_named(recipe)
            if self.finder.meal[recipe] == 'dinner' and self.finder.info[recipe]['quality'] != 'C':
                self.look(recipe)
                self.mains(recipe)
            time.sleep(rest)

    def is_dinner(self, recipe):
        """A real plate of food: enough different things, and something to eat with the knife and fork"""
        got = {i for i in self.look(recipe)['ingredients'] if i not in FREE and i not in self.k.basics}
        filling = {'meat', 'fish', 'plant protein and pulse', 'grain, pasta and bread', 'vegetable'}
        return len(got) >= 3 and len({self.k.group[i] for i in got} & filling) >= 2 and len(self.look(recipe)['steps']) >= 2

    def mains(self, recipe):
        """What the dish is about: its meat, fish or beans. Without those its vegetables, any of them. -> (ingredients, need we all of them?)"""
        if recipe not in self._mains:
            self._mains[recipe] = self._mains_of(recipe)
        return self._mains[recipe]

    def _mains_of(self, recipe):
        found = [l.options for l in self.finder.lines[recipe] if l.options]
        for groups, every in ((MAIN, True), ({'vegetable'}, False)):
            some = [o for o in found if self.k.group[o[0]] in groups and not self.k.basics & {*self.k.family(o[0])} and o[0] not in SMALL]
            if some:
                return some, every
        return [], False

    def can_start(self, recipe, near):
        """Is the main thing at home? Without the steak there is no steak; without the thyme there is a dinner."""
        some, every = self.mains(recipe)
        there = [any(near(o)) for o in some]
        return bool(there) and (all(there) if every else any(there))

    def picks(self, kitchen, mine, soon):
        """-> up to three dicts(id, title, kind, because, hit, minutes, guess, lesson). The same all day, other ones tomorrow or when you ask for others.

        Only dishes with the main thing at home and little to buy.
        """
        tonight = Picker(self, kitchen, mine, soon)
        tonight.use_it_up()
        tonight.quick()
        tonight.something_new()
        while len(tonight.chosen) < 3 and tonight.close_to_home():
            pass
        return tonight.chosen


class Picker:
    """Choosing the dishes of one evening. Each kind adds at most one dish to `chosen`."""

    def __init__(self, dishes, kitchen, mine, soon):
        self.dishes, self.finder, self.k, self.kitchen, self.soon = dishes, dishes.finder, dishes.k, kitchen, soon
        self.stock, self.today, self.chosen = kitchen.stock(), kitchen.today(), []
        self.near, self.avoid, self.no_meat = self.finder.nearest(self.stock), self.finder.avoid(kitchen), kitchen.get('no_meat', False)
        self.diet, self.tools, self.dislikes = kitchen.diet(), kitchen.tools(), [i for i in kitchen.dislikes() if i in self.k.names]
        shown = kitchen.get('shown', {})
        shown = set(shown['dishes']) if shown.get('day') == self.today.isoformat() else set()          # you asked for others
        self.done = {m['recipe'] for m in kitchen.meals(21)} | shown | set(kitchen.get('never_dish', []))
        self.dice = random.Random(self.today.toordinal() + len(shown))
        self.hits = [h for h in self.finder.find(self.stock, mine=mine, soon=soon, limit=None, meal='dinner') if self.allowed(h)]
        self.main_first = any(self.k.group[i] in MAIN for i in self.stock) and not self.no_meat and not self.diet        # chicken at home: then the dinner is about the chicken
        if self.main_first:
            self.hits.sort(key=lambda h: not dishes.mains(h.id)[1])
        self.hits.sort(key=lambda h: bool(self.frozen(h)))                                             # what still has to thaw comes last

    def frozen(self, h):
        """The meat and fish of this dish that is still in the freezer"""
        some, _ = self.dishes.mains(h.id)
        mine = [a or b for a, b in map(self.near, some)]
        return list(dict.fromkeys(i for i in mine if i and self.stock[i].place == 'freezer' and self.k.group[i] in ('meat', 'fish')))

    def allowed(self, h):
        if h.id in self.done or len(h.unsure) >= 3 or len(h.missing) > TO_BUY or (self.finder.minutes[h.id] or 0) > LONGEST:
            return False
        everything = {o for l in self.finder.lines[h.id] for o in l.options}
        if any(self.avoid(i) for i in everything) or self.no_meat and any(self.k.group[i] in ('meat', 'fish') for i in everything):
            return False
        if self.diet and self.finder.suits(h.id, self.diet).says != YES or self.tools and tools.enough(self.k.recipe_tools.get(h.id), self.tools).says == NO:
            return False
        if any(self.finder.contains(h.id, i) for i in self.dislikes):
            return False
        return self.dishes.can_start(h.id, self.near)

    def pick(self, kind, some, because, n=6):
        """One of the first few that are left, so it is not the same every day. -> did we find one?"""
        look = self.dishes.look
        left = [h for h in some if h.id not in {c['id'] for c in self.chosen}][:SHORTLIST]
        good = [h for h in left if self.dishes.is_dinner(h.id) and not look(h.id)['waits'] and look(h.id)['minutes'] <= LONGEST][:n]
        if not good:
            return False
        h = self.dice.choice(good)
        seen = look(h.id)
        self.chosen.append(dict(id=h.id, title=h.title, kind=kind, because=because(h), hit=h, thaw=[self.k.names[i] for i in self.frozen(h)], minutes=seen['minutes'], guess=seen['guess'],
                                lesson=lesson_for(self.k, seen['steps'], seen['ingredients'], self.kitchen.learned())))
        return True

    def uses(self, h, i):
        """Is a real part of it eaten in this dish? A spoon of salmon in a yam cake does not count."""
        seen, family = self.dishes.look(h.id), self.k.family
        for o in seen['ingredients']:
            if i not in family(o) and o not in family(i):
                continue
            if o in seen['weighs']:
                enough = seen['weighs'][o] >= REAL_PART.get(self.k.group[o], 0)
            else:
                enough = i in family(o)                          # no weight: then it must name it, not just "fish"
            if enough:
                return True
        return False

    def use_it_up(self):
        """What must be eaten first. Meat and fish before the rest; then what is nearly gone."""
        days = {i: self.stock[i].days(self.today) for i in self.soon}
        low = [i for i, x in self.stock.items() if x.level == 'low' and self.k.group[i] in FRESH]
        for i in [*sorted(days, key=lambda i: (days[i], self.k.group[i] not in MAIN)), *low]:
            when = {0: ', today is its last day', 1: ', which must go before tomorrow is over'}.get(days[i], ', which must be used soon') if i in days else ', which is nearly gone'
            some = [h for h in self.hits if self.uses(h, i) and self.dishes.look(h.id)['minutes'] <= EVENING]
            if self.pick('Use it up', some, lambda h: f'uses your {self.k.names[i]}{when}', 3):
                return

    def quick(self):
        def because(h):
            seen = self.dishes.look(h.id)
            return f"on the table in about {round(seen['minutes'] / 5) * 5:.0f} minutes" + (', our estimate' if seen['guess'] else '')
        self.pick('Quick', [h for h in self.hits[:SHORTLIST * 2] if self.dishes.look(h.id)['minutes'] <= QUICK], because)

    def something_new(self):
        """A cuisine that you did not log yet"""
        cuisines = self.dishes.cuisines_of
        eaten = {c for m in self.kitchen.meals() for c in cuisines.get(m['recipe'], ())} | {'american'}
        new = [h for h in self.hits if (c := cuisines.get(h.id)) and not set(c) & eaten]
        self.pick('Something new', sorted(new, key=lambda h: (bool(self.frozen(h)), self.main_first and not self.dishes.mains(h.id)[1], len(h.missing))), lambda h: f'you have not logged {a_dish(cuisines[h.id][0])} yet')

    def close_to_home(self):
        def because(h):
            if not h.missing:
                return 'you have everything we recognise'
            return f"you only need {' and '.join(h.missing)}" if len(h.missing) < 3 else f'you have {h.have} of the things in it'
        return self.pick('Close to home', [h for h in self.hits if h.have >= len(h.missing)], because)


def a_dish(cuisine):
    """indian -> an Indian dish"""
    name = cuisine.replace('-', ' ').title()
    return f"{'an' if name[0] in 'AEIOU' else 'a'} {name} dish"
