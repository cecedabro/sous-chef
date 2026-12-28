"""The filter in Learn: which food has the most iron, what is in season, what fits a diet. The same cabinet as on Cook, with other choices in it.

The address holds only what differs from Me, as on Cook, so an old link can never hide a new allergy. What fits is decided in app/logic/foods.py.
"""
import collections
import dataclasses
import re
from dataclasses import dataclass
from urllib.parse import urlencode

from fastapi import Request

from ..logic import goals
from ..logic.foods import SEASONS, Foods, FoodWish
from .filter import DIETS, MACROS, SIDES, Chooser, nice
from .recipe import FIRST, MORE

SHOWN = 50
SECTIONS = {'sort': 'The most of', 'group': 'Kind of food', 'nutrition': 'At least, at most', 'season': 'Season', 'home': 'At home', 'diet': 'Diet', 'allergies': 'Allergies', 'state': 'Raw or cooked'}
PER = {'100 g': 'Per 100 g', 'portion': 'Per normal portion'}
ORDER = {'': 'Most first', 'least': 'Least first'}
STATES = {'': 'As you buy it', 'cooked': 'Cooked'}
NUMBERS = {'': 'All foods', 'known': 'With numbers', 'unknown': 'Without numbers'}
HOME = {'': 'All foods', 'yes': 'What I have'}
SHORT = {'energy-kcal': 'Calories', 'carbohydrate': 'Carbs'}
TOP = ('iron', 'protein', 'fibre', 'calcium', 'potassium', 'vitamin-c')      # on the page itself, so that it is one tap
SORTS = {'Energy and main ones': FIRST, **MORE}
SORTED = {n for some in SORTS.values() for n in some}
SMALL = {n for some in MORE.values() for n in some if n != 'fibre'}          # a box for a number. The others have a slider too
DOUBT = {'least': 'the amount', 'most': 'the amount', 'season': 'the season', 'diet': 'if it fits the diet'}      # filters that can say "we do not know"
AMOUNT = re.compile(r'\d{1,5}(?:[.,]\d{1,3})?')


@dataclass(frozen=True)
class Choice:
    """Everything that is chosen in the filter of Learn"""
    wish: FoodWish
    q: str = ''
    sort: str = 'name'
    order: str = ''
    per: str = '100 g'


class FoodChooser:
    def __init__(self, c):
        self.c, self.k, self.foods = c, c.k, Foods(c.finder)
        self.sizes = collections.Counter(c.k.group.values())
        self.sorts = {title: [n for n in some if n in c.k.nutrients] for title, some in SORTS.items()}
        self.known = {n for some in self.sorts.values() for n in some}

    def name(self, n):
        return SHORT.get(n) or self.k.nutrients[n][0]

    # ---- the address
    def read(self, query, kitchen):
        me, full = self.foods.standard(kitchen), 'f' in query
        some = lambda name, known: tuple(dict.fromkeys(x for x in query.getlist(name) if x in known))
        one = lambda name, known, other='': query[name] if query.get(name) in known else other
        every, diet = self.c.finder.all_allergens, query.get('diet')
        allergies = some('allergy', every) if full else tuple(dict.fromkeys((*(a for a in me.allergies if a not in query.getlist('allow')), *some('also', every))))
        limits = {'least': {}, 'most': {}}
        for n in self.known:
            side, _, number = query.get(n, '').strip().rpartition('-')
            side = side or query.get(n + '-is', 'least')
            if side in SIDES and AMOUNT.fullmatch(number):
                limits[side][n] = float(number.replace(',', '.'))
        wish = FoodWish(**limits, group=some('group', self.sizes), season=one('season', SEASONS), home=query.get('home') == 'yes', allergies=allergies, numbers=one('numbers', NUMBERS), state=one('state', STATES),
                        diet='' if diet == 'any' else diet if diet in DIETS and diet else '' if full else me.diet)
        wish = dataclasses.replace(wish, maybe=tuple(n for n in DOUBT if n in query.getlist('maybe') and getattr(wish, n)))
        return Choice(wish, query.get('q', '')[:80].strip(), one('sort', self.known, 'name'), one('order', ORDER), one('per', PER, '100 g'))

    def url(self, x, kitchen, **more):
        me, w = self.foods.standard(kitchen), x.wish
        some = [*([('q', x.q)] if x.q else []), *([('sort', x.sort)] if x.sort != 'name' else []), *([('order', x.order)] if x.order else []), *([('per', x.per)] if x.per != '100 g' else []),
                *(('group', g) for g in w.group), *((n, f'{side}-{a:g}') for side in SIDES for n, a in getattr(w, side).items()), *([('season', w.season)] if w.season else []), *([('home', 'yes')] if w.home else []),
                *([('diet', w.diet or 'any')] if w.diet != me.diet else []), *(('also', a) for a in w.allergies if a not in me.allergies), *(('allow', a) for a in me.allergies if a not in w.allergies),
                *([('state', w.state)] if w.state else []), *([('numbers', w.numbers)] if w.numbers else []), *(('maybe', n) for n in w.maybe), *more.items()]
        return '/learn/find' + ('?' + urlencode(some) if some else '')

    # ---- what the page shows
    def view(self, x, kitchen, found=None, open='', part=''):
        w, me, k = x.wish, self.foods.standard(kitchen), self.k
        to = lambda **new: self.url(dataclasses.replace(x, wish=dataclasses.replace(w, **new)), kitchen)
        at = lambda **new: self.url(dataclasses.replace(x, **new), kitchen)
        first = lambda some: some[0] + (f' +{len(some) - 1}' if len(some) > 1 else '') if some else ''
        limits = [f'{"≥" if side == "least" else "≤"} {a:g} {k.nutrients[n][2]}' + ('' if n == 'energy-kcal' else f' {self.name(n).lower()}') for side in SIDES for n, a in getattr(w, side).items()]
        said = {'sort': f'{"Least" if x.order else "Most"} {self.name(x.sort).lower()}' if x.sort != 'name' else '', 'group': first([nice(g) if g != g.lower() else g.capitalize() for g in w.group]), 'nutrition': first(limits), 'season': f'In season in {w.season}' if w.season else '',
                'home': HOME['yes'] if w.home else '', 'diet': DIETS.get(w.diet, '') if w.diet else '', 'allergies': first(['No ' + Chooser.allergen(a)[0].lower() for a in w.allergies]), 'state': first([t for t in (STATES[w.state] if w.state else '', NUMBERS[w.numbers] if w.numbers else '') if t])}
        off = {'sort': at(sort='name', order=''), 'group': to(group=()), 'nutrition': to(least={}, most={}), 'season': to(season=''), 'home': to(home=False), 'diet': to(diet=''), 'state': to(state='', numbers='')}
        labels = [(n, said[n], off.get(n)) for n in SECTIONS if said[n]]
        if asleep := [a for a in me.allergies if a not in w.allergies]:            # never in silence
            labels.append(('allergies', first([Chooser.allergen(a)[0] for a in asleep]) + ' not left out now', to(allergies=tuple(dict.fromkeys((*me.allergies, *w.allergies))))))
        doubts = {}                                                                 # filter -> (of how many foods we do not know it, what we do not know, are they shown, the address that turns it around)
        for n, what in DOUBT.items():
            unknown = found.hidden.get(n, (0, 0))[1] if found and getattr(w, n) else 0
            if unknown or n in w.maybe:
                doubts[n] = (unknown, what, n in w.maybe, to(maybe=tuple(m for m in DOUBT if (m in w.maybe) != (m == n))))
        day, need = goals.of_a_day(kitchen.about()), goals.daily(kitchen.about())
        limit = lambda n: next(((side, getattr(w, side)[n]) for side in SIDES if n in getattr(w, side)), ('', None))
        macros = [dict(id=n, name=name, unit=unit, side=limit(n)[0] or usual, now=limit(n)[1], steps=steps, step=Chooser.step(steps, limit(n)[1])) for n, (name, unit, usual, steps) in MACROS.items()]
        micros = [dict(id=n, name=self.name(n), unit=k.nutrients[n][2], side=limit(n)[0] or ('most' if n in need and need[n].limit else 'least'), now=limit(n)[1], day=day.get(n)) for some in self.sorts.values() for n in some if n in SMALL]
        return dict(choice=x, wish=w, me=me, open=open if open in SECTIONS else '', sections=SECTIONS, says=said, labels=labels, doubts=doubts, here=self.url(x, kitchen), reset=self.url(Choice(self.foods.standard(kitchen), x.q), kitchen), total=found.total if found else 0,
                    sorts={title: {n: self.name(n) for n in some} for title, some in self.sorts.items()}, per=PER, orders=ORDER, top=[(self.name(n), at(sort=n)) for n in TOP], groups=sorted(self.sizes.items(), key=lambda g: -g[1]), seasons=SEASONS, seasons_known=len(k.seasons), homes=HOME, diets=DIETS, states=STATES, numbers=NUMBERS,
                    macros=macros, micros=micros, part=part if part == 'micros' else '', sides=SIDES, portion=at(per='portion'), by=self.name(x.sort).lower() if x.sort != 'name' else '',
                    allergens=[(a, *Chooser.allergen(a), a in w.allergies, a in me.allergies) for a in sorted(self.c.finder.all_allergens, key=lambda a: (a not in me.allergies, a))])


def add(app, c):
    chooser = FoodChooser(c)

    @app.get('/learn/find')
    def find(request: Request, page: int = 1, open: str = '', part: str = ''):
        x, shown = chooser.read(request.query_params, c.kitchen), SHOWN * max(1, min(page, 40))
        found = chooser.foods.find(c.kitchen.stock(), x.wish, x.sort, x.per, x.q, bool(x.order), limit=shown)
        return c.show(request, 'foods', f=chooser.view(x, c.kitchen, found, open, part), found=found, wild=any(c.k.group[h.id] == 'wild plant' for h in found.hits),
                      meant=c.words.guess(x.q) if x.q and not found.total else None, more=chooser.url(x, c.kitchen, page=max(1, page) + 1) if found.total > shown else None)
