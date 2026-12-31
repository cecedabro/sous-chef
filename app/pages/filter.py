"""The filter on Cook: what is chosen, as a web address and back, and what the page shows of it. What fits is decided in app/logic/filters.py.

The address holds only what differs from Me. So an old link or bookmark can never hide a new allergy.
The form itself sends everything that is ticked, with f=1. app.js then puts the short address in its place.
"""
import dataclasses
import functools
from dataclasses import dataclass
from urllib.parse import urlencode

from engine import cuisines
from engine.effort import LEVELS
from engine.tools import NEEDED, ONE_OF, TOOLS
from ..logic import goals
from ..logic.filters import ALL, DISHES, Wish
from ..logic.kitchen import PER_100, PER_SERVING

KINDS = {'dinner': 'Dinner', 'breakfast': 'Breakfast', 'small': 'Small dishes', 'bread': 'Bread', 'sweet': 'Sweet', 'drink': 'Drinks', 'extra': 'Sauces and extras', '': 'Every kind'}
HOMES = {'': 'Any', 'all': 'All in stock', 'few': 'Buy up to 3'}
DIETS = {'': 'Everything', 'no meat': 'No meat', 'vegetarian': 'Vegetarian', 'vegan': 'Vegan'}
EFFORT = {'easy': 'Easy', 'some work': 'Some work', 'project': 'A project'}
SECTIONS = {'basics': 'Basics', 'nutrition': 'Nutrition', 'cuisine': 'Cuisine', 'allergies': 'Leave out'}
IN = {'minutes': 'basics', 'diet': 'basics', 'effort': 'basics', 'meal': 'basics', 'dish': 'basics', 'cuisine': 'cuisine', 'nutrition': 'nutrition', 'allergies': 'allergies'}      # what can be chosen -> its section
ALSO = {'new': 'basics', 'map': 'cuisine'}                                  # a page inside a section
MINUTES = (5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 75, 90, 120, 180)   # small steps where most dishes are. All the way to the left is "any", as with every slider
MARKS = (15, 30, 45, 60)
LONGEST = 1440
ALLERGENS = {'crustacean': ('Crustaceans', 'shrimp, crab'), 'mollusc': ('Molluscs', 'mussel, squid'), 'nut': ('Nuts', ''), 'sulphite': ('Sulphites', '')}
READY = {'Ready in 30 min': ({'minutes': 30}, 'spaghetti'), 'All in stock': ({'home': 'all'}, 'egg'), 'No meat': ({'diet': 'no meat'}, 'eggplant'), 'Easy to make': ({'effort': ['easy']}, 'potato'), 'Soup': ({'dish': 'soup'}, 'cream-of-mushroom-soup')}
ART = ('salmon', 'spinach', 'lemon', 'chicken', 'rice', 'chickpea', 'tomato', 'cheddar')
MACROS = {                                                                  # name, unit, what a limit usually is, the steps of the slider. Most dishes with numbers are inside them
    'energy-kcal': ('Calories', 'kcal', 'most', tuple(range(100, 1000, 50)) + tuple(range(1000, 1501, 100))),
    'protein': ('Protein', 'g', 'least', tuple(range(5, 65, 5))),
    'carbohydrate': ('Carbs', 'g', 'most', tuple(range(10, 160, 10))),
    'fat': ('Fat', 'g', 'most', tuple(range(5, 65, 5))),
    'fibre': ('Fibre', 'g', 'least', tuple(range(1, 11)) + (12, 15, 20))}
IN_100 = {                                                                  # per 100 g: the steps, and where a slider starts when you add it. Half of the dishes have 102 to 284 kcal
    'energy-kcal': (tuple(range(25, 401, 25)) + (450, 500, 600), 200), 'protein': ((2, 4, 6, 8, 10, 12, 15, 20, 25, 30), 10), 'carbohydrate': ((2, 5, 10, 15, 20, 25, 30, 40, 50, 60), 20),
    'fat': ((1, 2, 3, 5, 8, 10, 15, 20, 30, 40), 10), 'fibre': ((1, 2, 3, 4, 5, 6, 8, 10, 15), 3)}
OF_A_DAY = (1, 2, 5, 10, 15, 20, 30, 50, 75, 100)                           # a vitamin has no usual amount. So its steps are parts of a day, shown as amounts
SIDES = {'least': 'at least', 'most': 'at most'}
MOST_TOOLS = 10                                                             # in sight; the rest behind "more"
LANDS = {'Northern America': '1/1/span 2/span 4', 'Northern Europe': '1/5/auto/span 4', 'Eastern Asia': '1/9/span 2/span 4', 'Western Europe': '2/5/auto/span 2', 'Eastern Europe': '2/7/auto/span 2',
         'Central America': '3/1/auto/span 2', 'Caribbean': '3/3/auto/span 2', 'Southern Europe': '3/5/auto/span 3', 'Western Asia': '3/8/auto/span 2', 'South-eastern Asia': '3/10/span 2/span 3',
         'South America': '4/2/span 2/span 3', 'Northern Africa': '4/5/auto/span 3', 'Southern Asia': '4/8/auto/span 2', 'Western Africa': '5/5/auto/span 2', 'Eastern Africa': '5/7/auto/span 2',
         'Middle Africa': '6/5/auto/span 2', 'Southern Africa': '6/7/auto/span 2', 'Australia and New Zealand': '5/9/span 2/span 4'}      # row / column: about where it is on a map


def vitamin(n):
    """vitamin-b12 -> Vitamin B12"""
    first, _, letter = n.partition('-')
    return f'{first.capitalize()} {letter.upper()}'.strip()


def nice(name):
    """costa-rican -> Costa Rican, Southern Europe stays"""
    return name if name[:1].isupper() else name.replace('-', ' ').title()


def about(x):
    """0.4137 -> 0.41, 137.2 -> 140: a step of a slider that you can say"""
    out = float(f'{x:.2g}')
    return int(out) if out == int(out) else out


@dataclass(frozen=True)
class Choice:
    """Everything that is chosen on Cook"""
    wish: Wish
    q: str = ''
    meal: str = 'dinner'


class Chooser:
    """Reads and writes choices. One for the whole app"""
    def __init__(self, c):
        self.c, self.k, self.filters = c, c.k, c.filters
        self.tree, self.elsewhere = cuisines.tree(c.k)
        used = {}
        for needs in c.k.recipe_tools.values():
            for tool in {n.tool for n in needs or () if n.need in (NEEDED, ONE_OF)}:
                used[tool] = used.get(tool, 0) + 1
        self.tools = sorted(used, key=lambda t: -used[t])                     # the ones that decide something, most used first

    # ---- the address
    def read(self, query, kitchen):
        """-> (Choice, the words after "I do not like" that we do not know)"""
        me, full, unknown = self.filters.standard(kitchen), 'f' in query, []
        some = lambda name, known: tuple(dict.fromkeys(x for x in query.getlist(name) if x in known))
        one = lambda name, known, other: query[name] if query.get(name) in known else other
        minutes = query.get('minutes', '').strip()
        diet = query.get('diet')
        if full:
            allergies, without = some('allergy', self.c.finder.all_allergens), some('without', self.k.names)
        else:
            allow, yes = query.getlist('allow'), query.getlist('yes')
            allergies = (*(a for a in me.allergies if a not in allow), *some('also', self.c.finder.all_allergens))
            without = (*(i for i in me.without if i not in yes), *some('no', self.k.names))
        for word in query.get('add', '')[:200].split(','):
            if word.strip():
                i = self.c.by_name(word.strip())
                without, unknown = ((*without, i), unknown) if i else (without, [*unknown, word.strip()])
        wish = Wish(per_serving=self.read_macros(query, {} if full else me.per_serving), per_100=self.read_100(query, {} if full else me.per_100), of_day=self.read_micros(query), you=me.you,
                    maybe=[n for n in ALL if n != 'allergies' and (n in query.getlist('maybe') or not full and n in me.maybe and n not in query.getlist('sure'))], cuisine=self.widest(x for x in query.getlist('cuisine') if not self.filters.strange(Wish(cuisine=(x,)))), home=one('home', HOMES, ''), dish=one('dish', DISHES, ''),
                    minutes=min(int(minutes[:6]), LONGEST) if minutes.isascii() and minutes.isdecimal() else 0, effort=some('effort', LEVELS),
                    diet='' if diet == 'any' else diet if diet in DIETS and diet else '' if full else me.diet,
                    tools=self.read_tools(query, me.tools), allergies=allergies, without=without)
        return Choice(self.tidy(wish, me), query.get('q', '')[:200], one('meal', KINDS, 'dinner')), unknown

    @staticmethod
    def read_macros(query, mine):
        """protein=30 with protein-is=least from the form, protein=least-30 from an address, protein=any = not this one"""
        out = dict(mine)
        for n, (_, _, usual, _) in MACROS.items():
            said = query.get(n, '').strip()
            side, _, number = said.partition('-') if '-' in said else (query.get(n + '-is', usual), '', said)
            if number.isascii() and number.isdecimal() and side in SIDES:
                x = min(int(number[:6]), PER_SERVING[n])
                out[n] = (x, None) if side == 'least' else (None, x)
            elif said == 'any':
                out.pop(n, None)
        return out

    @staticmethod
    def read_100(query, mine):
        """protein-100, written like protein. Also the vitamins and minerals, in their own unit: iron-100=least-1.5"""
        out = dict(mine)
        for n in (*MACROS, *goals.DISH['nutrients']):
            said = query.get(n + '-100', '').strip().replace(',', '.')
            side, _, number = said.partition('-') if '-' in said else (query.get(n + '-100-is', MACROS[n][2] if n in MACROS else 'least'), '', said)
            if number.isascii() and number.replace('.', '', 1).isdecimal() and side in SIDES:
                x = min(round(float(number[:9]), 2), PER_100.get(n, 100000))
                x = int(x) if x == int(x) else x
                if x or side == 'most':
                    out[n] = (x, None) if side == 'least' else (None, x)
            elif said == 'any':
                out.pop(n, None)
        return out

    @staticmethod
    def read_micros(query):
        steps = {str(x): x for x in goals.STEPS}
        return {n: steps[query[n]] for n in goals.DISH['nutrients'] if query.get(n) in steps}

    @staticmethod
    def tidy(wish, me):
        """"Also show what we do not know" says something only of a filter that is on. Of the others it stays as in Me"""
        return dataclasses.replace(wish, maybe=[n for n in ALL if n in (wish.maybe if getattr(wish, n) else me.maybe)])

    def read_tools(self, query, mine):
        """Which tools he has. Nothing said, here or in Me: {}, and then this filter is off"""
        if 'f' in query and 'tool' in query:
            off = set(self.tools) - set(query.getlist('tool'))
        elif 'f' in query:
            off = set(query.getlist('lack'))
        else:
            off = ({t for t, yes in mine.items() if not yes} | set(query.getlist('lack'))) - set(query.getlist('got'))
        off &= set(TOOLS)
        return {t: t not in off for t in TOOLS} if off else dict(mine) if mine and all(mine.values()) else {}

    def widest(self, some):
        """Europe and Greek -> Europe: what is inside it says nothing more"""
        some = tuple(dict.fromkeys(some))
        inside = {x: cuisines.inside(self.k, x) for x in some}
        return tuple(x for x in some if not any(y != x and inside[x] < inside[y] or inside[x] == inside[y] and some.index(y) < some.index(x) for y in some))

    def query(self, choice, kitchen):
        """[(name, value)]: only what differs from Me"""
        me = self.filters.standard(kitchen)
        w = self.tidy(choice.wish, me)
        lack, mine = ({t for t, yes in x.items() if not yes} for x in (w.tools, me.tools))
        return [*([('q', choice.q)] if choice.q else []), *([('meal', choice.meal)] if choice.meal != 'dinner' else []), *([('home', w.home)] if w.home else []), *([('dish', w.dish)] if w.dish else []),
                *([('minutes', w.minutes)] if w.minutes else []), *([('diet', w.diet or 'any')] if w.diet != me.diet else []),
                *(('cuisine', x) for x in w.cuisine), *(('effort', x) for x in w.effort),
                *((n, f'least-{lo}' if lo is not None else f'most-{hi}') for n, (lo, hi) in w.per_serving.items() if me.per_serving.get(n) != (lo, hi)), *((n, 'any') for n in me.per_serving if n not in w.per_serving),
                *((f'{n}-100', f'least-{lo}' if lo is not None else f'most-{hi}') for n, (lo, hi) in w.per_100.items() if me.per_100.get(n) != (lo, hi)), *((f'{n}-100', 'any') for n in me.per_100 if n not in w.per_100),
                *w.of_day.items(), *(('maybe', x) for x in w.maybe if x not in me.maybe), *(('sure', x) for x in me.maybe if x not in w.maybe),
                *(('also', x) for x in w.allergies if x not in me.allergies), *(('allow', x) for x in me.allergies if x not in w.allergies),
                *(('no', x) for x in w.without if x not in me.without), *(('yes', x) for x in me.without if x not in w.without),
                *(('lack', x) for x in sorted(lack - mine)), *(('got', x) for x in sorted(mine - lack))]

    def url(self, choice, kitchen, **more):
        some = [*self.query(choice, kitchen), *((n, x) for n, x in more.items() if x)]
        return '/cook' + ('?' + urlencode(some) if some else '')

    # ---- what the page shows
    def words(self, name, value):
        """One filter in a few words. '' = it is off"""
        if name == 'home':
            return HOMES.get(value, '') if value else ''
        if name == 'dish':
            return value.capitalize()
        if name == 'minutes':
            return f'Up to {value} min' if value else ''
        if name == 'diet':
            return DIETS.get(value, nice(value)) if value else ''
        if name in ('cuisine', 'effort'):
            said = [EFFORT[x] if name == 'effort' else nice(x) for x in value]
            return ', '.join(said[:2]) + (f' +{len(said) - 2}' if len(said) > 2 else '')
        if name == 'per_serving':
            some = [f'{"≥" if lo is not None else "≤"} {hi if lo is None else lo} {MACROS[n][1]}' + ('' if n == 'energy-kcal' else f' {MACROS[n][0].lower()}') for n, (lo, hi) in value.items()]
            return some[0] + (f' +{len(some) - 1}' if len(some) > 1 else '') if some else ''
        if name == 'per_100':
            some = [f'{"≥" if lo is not None else "≤"} {hi if lo is None else lo} {self.unit(n)}' + ('' if n == 'energy-kcal' else f' {self.name(n)}') for n, (lo, hi) in value.items()]
            return some[0] + (f' +{len(some) - 1}' if len(some) > 1 else '') if some else ''
        if name == 'of_day':
            some = [f'{vitamin(n)} {">100" if x == "over" else x}%' for n, x in value.items()]
            return some[0] + (f' +{len(some) - 1}' if len(some) > 1 else '') if some else ''
        if name == 'without':
            return self.first('No', [self.k.names[i] for i in value])
        return ''

    def unit(self, n):
        return self.k.nutrients[n][2]

    @staticmethod
    def name(n):
        """In the middle of a sentence: protein, iron, but vitamin C"""
        return MACROS[n][0].lower() if n in MACROS else vitamin(n)[0].lower() + vitamin(n)[1:]

    @staticmethod
    def first(word, some):
        return f'{word} {some[0]}' + (f' +{len(some) - 1}' if len(some) > 1 else '') if some else ''

    def leaves_out(self, wish):
        return self.first('No', [self.allergen(a)[0].lower() for a in wish.allergies] + [self.k.names[i] for i in wish.without])

    def doubtful(self, wish):
        """What the dishes are called that are only in sight because of "also show": 268 we cannot count"""
        return 'we cannot count' if {n for n in wish.maybe if getattr(wish, n)} <= {'per_serving', 'per_100', 'of_day'} else 'we are not sure of'

    @staticmethod
    def step(steps, now):
        """Where the slider stands: 0 = any"""
        return next((n for n, m in enumerate(steps, 1) if m >= now), len(steps)) if now else 0

    def on_card(self, hit, wish):
        """What the card of a dish says: (numbers, bars, notes). Per 100 g, as on the page of the dish. Of one serving when you filter on that, and when it is all we know"""
        s, hundred, short = self.filters.serving(hit.id, wish.you), self.filters.per_100(hit.id), []
        one = bool(wish.per_serving or wish.of_day) or not hundred.known
        shown = s.parts if one else hundred.parts
        for n in dict.fromkeys(('energy-kcal', 'protein', *(wish.per_serving if one else wish.per_100))):
            p = shown.get(n)
            if p and p.amount is not None and not (one and s.doubt and not wish.per_serving):
                short.append(f'{"" if p.complete else "at least " if one else "about "}{f"{p.amount:.0f}" if n in MACROS else about(p.amount)} {p.unit}' + ('' if n == 'energy-kcal' else f' {self.name(n)}'))
        if short:
            short[-1] += ' in one serving' if one else ' per 100 g'
        bars = [(vitamin(n), p.percent, p.complete, p.say) for n in wish.of_day if (p := s.parts.get(n))]
        notes = [f'{", ".join(why[:2])}' for name, why in self.filters.notes(hit, wish).items() if name != 'home' and why]
        return short, bars, notes

    @staticmethod
    def allergen(a):
        return ALLERGENS.get(a, (a.capitalize(), ''))

    def view(self, choice, kitchen, open='', found=None, edit='', unknown=(), look=None, counts=None):
        """Everything that templates/filter.html needs. look(wish) -> Found: for the numbers on the quick picks and behind "Also show". counts: Filters.counts, the number behind every choice"""
        w, me, filters = choice.wish, self.filters.standard(kitchen), self.filters
        to = lambda **new: self.url(dataclasses.replace(choice, wish=dataclasses.replace(w, **new)), kitchen)
        lack = [t for t, yes in w.tools.items() if not yes]
        tool = lambda t: TOOLS[t]['en'].split(' (')[0].split(', ')[0]
        says = {'meal': KINDS[choice.meal], 'dish': self.words('dish', w.dish), 'minutes': self.words('minutes', w.minutes), 'diet': self.words('diet', w.diet), 'cuisine': self.words('cuisine', w.cuisine), 'allergies': self.leaves_out(w),
                'nutrition': (self.words('per_100', w.per_100) or self.words('per_serving', w.per_serving) or self.words('of_day', w.of_day)).split(' +')[0] + (f' +{n - 1}' if (n := len(w.per_100) + len(w.per_serving) + len(w.of_day)) > 1 else ''),
                'effort': ', '.join(x for x in (self.words('effort', w.effort), self.first('no', [tool(t) for t in lack])) if x)}
        off = {'meal': self.url(dataclasses.replace(choice, meal='dinner'), kitchen), 'dish': to(dish=''), 'minutes': to(minutes=0), 'diet': to(diet=''), 'cuisine': to(cuisine=()), 'nutrition': to(per_serving={}, per_100={}, of_day={}), 'effort': to(effort=(), tools=me.tools)}
        labels = [(name, says[name], off.get(name)) for name in IN if says.get(name) and not (name == 'meal' and choice.meal == 'dinner')]
        if asleep := [a for a in me.allergies if a not in w.allergies]:            # never in silence
            labels.append(('allergies', f'{self.allergen(asleep[0])[0]}{" +" + str(len(asleep) - 1) if len(asleep) > 1 else ""} not left out now', to(allergies=tuple(dict.fromkeys((*me.allergies, *w.allergies))))))
        picks = []
        for name, (choices, picture, own) in {**{n: (*x, False) for n, x in READY.items()}, **{n: (x['choices'], x['picture'], True) for n, x in kitchen.picks().items()}}.items():
            picked = filters.pick(choices, kitchen, now=w)
            good = {x: v for x, v in choices.items() if x in {f.name for f in dataclasses.fields(Wish)}}
            on = picked.wish == w and len(picked.gone) < sum(len(v) if isinstance(v, (list, dict)) else 1 for n, v in good.items() if n != 'maybe')
            picks.append(dict(name=name, picture=picture, own=own, on=on, gone=picked.gone, dishes=(len(there.hits) - there.unsure, there.unsure, self.doubtful(picked.wish)) if look and (there := look(picked.wish)) else None, url=to(**{n: getattr(me, n) for n in good}) if on else to(maybe=picked.wish.maybe, **{n: getattr(picked.wish, n) for n in good if n != 'maybe'})))
        old = kitchen.picks().get(edit)
        keep = old['choices'] if old else filters.choices(w, kitchen)
        ticked = set().union(*(cuisines.inside(self.k, x) for x in w.cuisine)) if w.cuisine else set()
        chosen = lambda g: g.name in w.cuisine or bool(ticked) and cuisines.inside(self.k, g.name) <= ticked
        some = lambda g: bool(ticked & cuisines.inside(self.k, g.name))
        dishes = lambda g: g.dishes if not counts else c.shown - c.unsure if (c := counts['cuisine'].get(g.name)) else 0
        most = max((dishes(r) for g in self.tree for r in g.inside), default=1) or 1
        doubts = {}                                                           # filter -> (how many dishes we do not know, why, are they shown, the address that turns it around)
        for name in filters.on(w):
            shown = name in w.maybe
            other = dataclasses.replace(w, maybe=[n for n in ALL if n != 'allergies' and (n in w.maybe) != (n == name)]) if name != 'allergies' else w
            h = (look(other) if shown and look else found).hidden.get(name) if found else None
            if h and (h.unknown or shown):
                doubts[name] = (h.unknown, h.why, shown, to(maybe=other.maybe))
        need, numbers = goals.of_a_day(w.you), counts or {}
        count = lambda group, value: c.shown - c.unsure if (c := numbers.get(group, {}).get(value)) else 0 if group in numbers else None      # those that surely fit, like on the button
        steps_of = lambda n: IN_100[n][0] if n in MACROS else tuple(sorted({about(need[n].amount * x / 100) for x in OF_A_DAY}))
        start = lambda n: (None, IN_100[n][1]) if n in MACROS and MACROS[n][2] == 'most' else (IN_100[n][1] if n in MACROS else about(need[n].amount * .1), None)
        sliders = []
        for n, (lo, hi) in w.per_100.items():
            x = lo if lo is not None else hi
            sliders.append(dict(id=f'{n}-100', name=MACROS[n][0] if n in MACROS else vitamin(n), unit=self.unit(n), side='least' if lo is not None else 'most', now=x, steps=steps_of(n), step=self.step(steps_of(n), x), note=need[n].note if n in need else '',
                                url=to(per_100={m: v for m, v in w.per_100.items() if m != n})))
        add = lambda some: [(MACROS[n][0] if n in MACROS else vitamin(n), to(per_100={**w.per_100, n: start(n)})) for n in some if n not in w.per_100]
        older = [(n, lo if lo is not None else hi, 'least' if lo is not None else 'most', self.words('per_serving', {n: (lo, hi)}), to(per_serving={m: v for m, v in w.per_serving.items() if m != n})) for n, (lo, hi) in w.per_serving.items()]      # in one serving: they stay, but no new ones
        older += [(n, x, '', self.words('of_day', {n: x}) + ' of a day', to(of_day={m: v for m, v in w.of_day.items() if m != n})) for n, x in w.of_day.items()]
        return dict(
            choice=choice, wish=w, me=me, open=(at := IN.get(open, open if open in SECTIONS or open in ALSO else '')), at=ALSO.get(at, at), into=IN, count=count, counts={g: functools.partial(count, g) for g in ('diet', 'effort', 'meal', 'home')}, sections=SECTIONS, says=says, labels=labels, sure=len(found.hits) - found.unsure if found else 0, unsure=found.unsure if found else 0, doubtful=self.doubtful(w),
            reset=self.url(Choice(filters.standard(kitchen, home=w.home), choice.q, 'dinner'), kitchen), here=self.url(choice, kitchen),
            homes=HOMES, kinds=KINDS, dishes_of=[(x, x.capitalize()) for x in DISHES], diets=DIETS, efforts=EFFORT, minutes=MINUTES, marks=MARKS, step=self.step(MINUTES, w.minutes), sliders=sliders, older=older, add=add(MACROS), add_more=add(need), sides=SIDES,
            tree=self.tree, dishes=dishes, elsewhere=self.elsewhere, chosen=chosen, some=some, nice=nice, named=len(set().union(*self.k.dishes_of.values())), all_dishes=len(self.k.titles),
            lands=[(r.name, n, LANDS[r.name], round((n / most) ** .5 * 100)) for g in self.tree for r in g.inside if r.name in LANDS for n in [dishes(r)]],
            allergens=[(a, *self.allergen(a), a in w.allergies, a in me.allergies) for a in sorted(self.c.finder.all_allergens, key=lambda a: (a not in me.allergies, a))],
            without=list(dict.fromkeys((*me.without, *w.without))), unknown=self.c.unknown(list(unknown)), tools=[(t, tool(t), t not in lack) for t in self.tools], most_tools=MOST_TOOLS,
            picks=picks, art=[i for i in ART if self.c.pictures.url(i)], edit=edit if old else '', art_now=old['picture'] if old else ART[0],
            keep=[(name, self.words(name, tuple(v) if isinstance(v, list) else v) or {'diet': 'Everything', 'home': 'Any'}.get(name, 'Any')) for name, v in keep.items() if name != 'maybe'],
            doubts=doubts, asleep_doubts=[n for n in w.maybe if n not in doubts], changed={n: getattr(w, n) != getattr(me, n) for n in ('diet', 'without', 'per_100')} | {'tools': set(lack) != {t for t, yes in me.tools.items() if not yes}})
