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
SHORTLIST = 60                          # dishes we look at more closely
MUST_WAIT = re.compile(r'(?i)\b(?:overnight|the night before|refrigerate for (?:at least )?\d+ hours|marinate for (?:at least )?\d+ hours|soak)\b')


def fits(k, lesson, ingredients):
    """Does the dish have what this lesson is about?"""
    needs = set(lesson.get('needs') or ())
    return not needs or any(needs & {*k.family(i), 'group:' + k.group[i]} for i in ingredients)


def lesson_for(k, steps, ingredients, learned=()):
    """-> (number of the step, id, lesson) that you do not know yet, or None. The earliest in the file that fits."""
    for name, lesson in LESSONS.items():
        if name in learned or not fits(k, lesson, ingredients):
            continue
        for n, (_, text) in enumerate(steps):
            if re.search(lesson['step'], text, re.I):
                return n, name, lesson
    return None


def time_of(info, steps, lines):
    """-> (minutes, is it our own estimate?). The recipe itself first. Else: the times in the steps, and a minute and a half for each ingredient."""
    if info:
        return info, False
    return sum(minutes(text) or 1 for _, text in steps) + 1.5 * lines, True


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

    def picks(self, kitchen, mine, soon):
        """-> up to three dicts(id, title, kind, because, hit, minutes, guess, lesson). The same all day, other ones tomorrow."""
        stock, today = kitchen.stock(), kitchen.today()
        avoid, done = self.finder.avoid(kitchen), {m['recipe'] for m in kitchen.meals(21)}
        eaten = {c for m in kitchen.meals() for c in self.cuisines_of.get(m['recipe'], ())}
        hits = [h for h in self.finder.find(stock, mine=mine, soon=soon, limit=400, meal='dinner') if h.id not in done and len(h.unsure) < 3]
        hits = [h for h in hits if not any(avoid(i) for i in self.look(h.id)['ingredients'])] if kitchen.get('vulnerable', False) else hits
        rnd, chosen = random.Random(today.toordinal()), []

        def pick(kind, some, because, n=6):
            """One of the first few that are left, so it is not the same every day"""
            some = [h for h in some if h.id not in {c['id'] for c in chosen}][:SHORTLIST]
            good = [h for h in some if self.is_dinner(h.id) and not self.look(h.id)['waits']][:n]
            if good:
                h = rnd.choice(good)
                seen = self.look(h.id)
                chosen.append(dict(id=h.id, title=h.title, kind=kind, because=because(h, seen), hit=h, minutes=seen['minutes'], guess=seen['guess'],
                                   lesson=lesson_for(self.k, seen['steps'], seen['ingredients'], kitchen.learned())))

        names = self.k.names
        low = {i for i, x in stock.items() if x.level == 'low'}
        using = lambda h: [i for i in self.look(h.id)['ingredients'] if i in (soon or low)]
        if soon or low:
            pick('Use it up', [h for h in hits[:SHORTLIST * 3] if using(h)],
                 lambda h, _: f"uses your {names[using(h)[0]]}{', which must be used soon' if soon else ', which is nearly gone'}")
        pick('Quick', [h for h in hits[:SHORTLIST * 2] if self.look(h.id)['minutes'] <= QUICK],
             lambda h, seen: 'on the table in about ' + f"{round(seen['minutes'] / 5) * 5:.0f} minutes" + (', our estimate' if seen['guess'] else ''))
        new = [h for h in hits if (c := self.cuisines_of.get(h.id)) and not set(c) & (eaten | {'american'})]
        pick('Something new', new, lambda h, _: f"you have not logged a {self.cuisines_of[h.id][0].replace('-', ' ').title()} dish yet")
        if len(chosen) < 3:
            pick('Close to home', hits, lambda h, _: f'you have {h.have} of the things in it')
        return chosen
