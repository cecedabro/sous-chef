"""Tonight: three dishes with a reason, and one small thing to learn at the stove.

Plain rules, no AI. The dishes come from `find.py`. The lessons are in knowledge/lessons.yaml, each with its source.
"""
import random
import re
from pathlib import Path

import yaml

from .find import FREE, minutes, servings

ROOT = Path(__file__).resolve().parent.parent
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
SHORTLIST = 60                          # dishes we look at more closely
MUST_WAIT = re.compile(r'(?i)\b(?:overnight|the night before|nacht|dag van tevoren|marineer|weken|refrigerate for (?:at least )?\d+ hours|marinate for (?:at least )?\d+ hours|soak)\b')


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
    """-> (minutes, is it our own estimate?). The recipe itself first. Else: the times in the steps, and a minute and a half for each ingredient."""
    if info:
        return info, False
    return sum(minutes(text) or (NO_CLOCK if UNTIL.search(text) else 1) for _, text in steps) + 1.5 * lines, True


class Tonight:
    def __init__(self, k, finder, cuisines_of):
        self.k, self.finder, self.cuisines_of = k, finder, cuisines_of
        self._seen = {}

    def look(self, recipe):
        """Time and steps of one dish, read once"""
        if recipe not in self._seen:
            page = self.finder.page(recipe)
            time, guess = time_of(self.finder.minutes[recipe], page['steps'], len(page['lines']))
            self._seen[recipe] = dict(steps=page['steps'], minutes=time, guess=guess, waits=any(MUST_WAIT.search(t) for _, t in page['steps']),
                                      ingredients=[o for l, _ in page['lines'] if l.sure for o in l.options[:1]], servings=servings(page['servings']))
        return self._seen[recipe]

    def is_dinner(self, recipe):
        """A real plate of food: enough different things, and something to eat with the knife and fork"""
        got = {i for i in self.look(recipe)['ingredients'] if i not in FREE and i not in self.k.basics}
        filling = {'meat', 'fish', 'plant protein and pulse', 'grain, pasta and bread', 'vegetable'}
        return len(got) >= 3 and len({self.k.group[i] for i in got} & filling) >= 2 and len(self.look(recipe)['steps']) >= 2

    def mains(self, recipe):
        """What the dish is about: its meat, fish or beans. Without those its vegetables, any of them. -> (ingredients, need we all of them?)"""
        found = [l.options for l in self.finder.lines[recipe] if l.options]
        for groups, every in ((MAIN, True), ({'vegetable'}, False)):
            some = [o for o in found if self.k.group[o[0]] in groups and not self.k.basics & {*self.k.family(o[0])} and o[0] not in SMALL]
            if some:
                return some, every
        return [], False

    def can_start(self, recipe, stock, home):
        """Is the main thing at home? Without the steak there is no steak; without the thyme there is a dinner."""
        some, every = self.mains(recipe)
        there = [bool(self.finder.at_home(o, home) or self.finder.maybe(o, stock)) for o in some]
        return bool(there) and (all(there) if every else any(there))

    def picks(self, kitchen, mine, soon):
        """-> up to three dicts(id, title, kind, because, hit, minutes, guess, lesson). The same all day, other ones tomorrow.

        Only dishes with the main thing at home and little to buy.
        """
        stock, today = kitchen.stock(), kitchen.today()
        home, avoid = self.finder.home(stock), self.finder.avoid(kitchen)
        done = {m['recipe'] for m in kitchen.meals(21)}
        eaten = {c for m in kitchen.meals() for c in self.cuisines_of.get(m['recipe'], ())}
        no_meat = kitchen.get('no_meat', False)

        def allowed(h):
            everything = {o for l in self.finder.lines[h.id] for o in l.options}
            return h.id not in done and len(h.unsure) < 3 and len(h.missing) <= TO_BUY and (self.finder.minutes[h.id] or 0) <= LONGEST and self.can_start(h.id, stock, home) \
                and not any(avoid(i) for i in everything) and not (no_meat and any(self.k.group[i] in ('meat', 'fish') for i in everything))

        hits = [h for h in self.finder.find(stock, mine=mine, soon=soon, limit=None, meal='dinner') if allowed(h)]
        if any(self.k.group[i] in MAIN for i in stock) and not no_meat:                                # chicken at home: then the dinner is about the chicken
            hits.sort(key=lambda h: not self.mains(h.id)[1])
        rnd, chosen, names = random.Random(today.toordinal()), [], self.k.names

        def pick(kind, some, because, n=6):
            """One of the first few that are left, so it is not the same every day"""
            some = [h for h in some if h.id not in {c['id'] for c in chosen}][:SHORTLIST]
            good = [h for h in some if self.is_dinner(h.id) and not self.look(h.id)['waits'] and self.look(h.id)['minutes'] <= LONGEST][:n]
            if good:
                h = rnd.choice(good)
                seen = self.look(h.id)
                chosen.append(dict(id=h.id, title=h.title, kind=kind, because=because(h, seen), hit=h, minutes=seen['minutes'], guess=seen['guess'],
                                   lesson=lesson_for(self.k, seen['steps'], seen['ingredients'], kitchen.learned())))

        def uses(h, i):
            return any(i in self.k.family(o) or o in self.k.family(i) for o in self.look(h.id)['ingredients'])

        days = {i: stock[i].days(today) for i in soon}
        low = [i for i, x in stock.items() if x.level == 'low' and self.k.group[i] in FRESH]
        for i in [*sorted(days, key=lambda i: (days[i], self.k.group[i] not in MAIN)), *low]:           # what goes first, comes first
            when = {0: ', today is its last day', 1: ', which must go before tomorrow is over'}.get(days[i], ', which must be used soon') if i in days else ', which is nearly gone'
            pick('Use it up', [h for h in hits if uses(h, i) and self.look(h.id)['minutes'] <= EVENING], lambda h, _: f'uses your {names[i]}{when}', 3)
            if chosen:
                break
        pick('Quick', [h for h in hits[:SHORTLIST * 2] if self.look(h.id)['minutes'] <= QUICK],
             lambda h, seen: 'on the table in about ' + f"{round(seen['minutes'] / 5) * 5:.0f} minutes" + (', our estimate' if seen['guess'] else ''))
        new = [h for h in hits if (c := self.cuisines_of.get(h.id)) and not set(c) & (eaten | {'american'})]
        pick('Something new', new, lambda h, _: f"you have not logged {a_dish(self.cuisines_of[h.id][0])} yet")
        while len(chosen) < 3:
            before = len(chosen)
            pick('Close to home', hits, lambda h, _: 'you have everything we recognise' if not h.missing else f"you only need {' and '.join(h.missing)}" if len(h.missing) < 3 else f'you have {h.have} of the things in it')
            if len(chosen) == before:
                break
        return chosen


def a_dish(cuisine):
    """indian -> an Indian dish"""
    name = cuisine.replace('-', ' ').title()
    return f"{'an' if name[0] in 'AEIOU' else 'a'} {name} dish"
