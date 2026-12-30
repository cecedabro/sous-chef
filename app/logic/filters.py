"""Filters for dishes that work together, and that say what they hide.

Every filter gives yes, no or unknown for a dish. Only yes is shown. A dish that is hidden by one filter alone is counted for that filter,
apart for "no" and for "we do not know", so a page can say: "38 more would fit, but they do not say how long they take".

A new filter is two things: a field in Wish with the same name, and a method of Filters with @filter above it. The rest follows by itself.
Two fields are no filter, see NO_FILTER: which "we do not know" you want to see too, and what the goals need to know of you.
"""
import dataclasses
import functools
import json
import re
from dataclasses import dataclass, field
from functools import cached_property

from engine import tools
from engine.allergens import compared
from engine.answer import NO, UNKNOWN, YES, Answer
from engine.cuisines import inside
from engine.effort import LEVELS, duration, effort
from engine.portion import breakdown, load
from . import goals, kitchen
from .find import Recent

HOME = {'all': 0, 'few': 3, 'more': 8}                  # how many things you may have to buy
DIETS = (*kitchen.DIETS, 'meat')                       # meat: only dishes that have it
FROM_ME = ('allergies', 'tools')                       # always as in Me: a quick pick never holds them, so an old pick cannot hide a new allergy
NO_FILTER = ('maybe', 'you')
DENSEST = {'dessert': 300, 'soup': 250, 'main-dish': 250, 'porridge': 250}            # kcal per 100 g. More is no plate or bowl of it, but dry lasagne sheets, icing or biscuits in the wrong category
OMELETTE = re.compile(r'(?i)omelet|frittata|tortilla|scrambl|roerei')       # the portion of an egg dish is an omelette, not deviled eggs
DISHES = ('soup',)                                     # the kinds of dish you can ask for
COUNTED = ('dish', 'cuisine', 'diet', 'effort', 'tools', 'minutes', 'home', 'meal')       # the groups that counts() can count
ALL = {}                                                # name -> (method, the sentence for the dishes that we do not know), filled by @filter


def filter(name, unknown):
    """One filter. The method gets a hit and the wish, and gives an Answer. unknown: "12 more would fit, but they ..." """
    def add(method):
        ALL[name] = (method, unknown)
        return method
    return add


@dataclass(frozen=True)
class Wish:
    """What you want to see. Empty = this filter is off."""
    dish: str = ''                                      # a kind of dish, from DISHES: 'soup'
    cuisine: tuple = ()                                 # one is enough: ('greek', 'Eastern Asia', 'Africa'), cuisines, regions and continents
    home: str = ''                                      # all, few or more
    minutes: int = 0                                    # at most this long
    effort: tuple = ()                                  # the levels you want: ('easy', 'some work')
    diet: str = ''
    tools: dict = field(default_factory=dict)           # {tool: True or False}, what Kitchen.tools() gives
    allergies: tuple = ()                               # allergens that must not be in it
    without: tuple = ()                                 # ingredients you do not like
    per_serving: dict = field(default_factory=dict)     # {nutrient: (at least or None, at most or None)}, what Kitchen.per_serving() gives
    per_100: dict = field(default_factory=dict)         # the same, in 100 g of the dish: Kitchen.per_100()
    of_day: dict = field(default_factory=dict)          # {vitamin or mineral: one of goals.STEPS}
    maybe: tuple = ()                                   # filters of which you also want to see the dishes that we do not know. Never allergies
    you: dict = field(default_factory=dict)             # what Kitchen.about() gives, for the goals of a day

    def __post_init__(self):
        for name in ('cuisine', 'effort', 'allergies', 'without', 'maybe'):
            some = getattr(self, name)
            object.__setattr__(self, name, tuple(dict.fromkeys([some] if some and isinstance(some, str) else some)))
        if self.dish not in ('', *DISHES) or self.home not in ('', *HOME) or self.diet not in ('', *DIETS) or set(self.effort) - set(LEVELS) or set(self.tools) - set(tools.TOOLS) or not isinstance(self.minutes, int):
            raise ValueError(f'this filter does not exist: {self}')
        object.__setattr__(self, 'per_serving', {n: tuple(x) for n, x in self.per_serving.items() if tuple(x) != (None, None)})
        object.__setattr__(self, 'per_100', {n: tuple(x) for n, x in self.per_100.items() if tuple(x) != (None, None)})
        if set(self.per_serving) - set(kitchen.PER_SERVING) or set(self.per_100) - set(kitchen.PER_100) - set(goals.DISH['nutrients']) or set(self.of_day) - set(goals.DISH['nutrients']) or set(self.of_day.values()) - set(goals.STEPS):
            raise ValueError(f'no such nutrient or amount: {self.per_serving} {self.per_100} {self.of_day}')
        for least, most in (*self.per_serving.values(), *self.per_100.values()):
            if not all(x is None or isinstance(x, (int, float)) and x >= 0 for x in (least, most)) or None not in (least, most) and least > most:
                raise ValueError(f'from {least} to {most} cannot be right')
        if 'allergies' in self.maybe:
            raise ValueError('of an allergy we never show what we do not know')
        if set(self.maybe) - set(ALL) or set(self.you) - {'sex', 'age', 'after_menopause'}:
            raise ValueError(f'this does not exist: {self.maybe} {self.you}')


@dataclass(frozen=True)
class Hidden:
    """What one filter hides while all the others say yes"""
    no: int                                             # it does not fit
    unknown: int                                        # it may fit: we do not know
    why: str                                            # the sentence for the unknown ones


@dataclass(frozen=True)
class Found:
    hits: tuple                                         # Hits, the best first
    looked_at: int                                      # dishes that the search found before the filters
    hidden: dict                                        # filter -> Hidden, only for the filters that are on
    unknown: int                                        # dishes that are not shown, that no filter says no to, but one or more does not know
    unsure: int                                         # how many of the hits are there only because of Wish.maybe


@dataclass(frozen=True)
class Count:
    """How many dishes a wish gives"""
    shown: int                                          # as many as find gives
    unsure: int                                         # of those: only there because of Wish.maybe


@dataclass(frozen=True)
class Part:
    """One nutrient in one serving"""
    name: str
    amount: float | None                                # None: of none of its foods. With missing: this or more
    unit: str
    complete: bool
    missing: tuple                                      # the foods without a number
    goal: float | None                                  # what you need in a day. None: no goal in this filter
    percent: int | None                                 # of that goal
    note: str                                           # always show it with this nutrient
    say: str                                            # when it is more than a whole day


@dataclass(frozen=True)
class NormalPortion:
    """What is in one normal portion of a dish that does not say for how many people it is. A help to compare, not the serving of this recipe"""
    words: str                                          # 'a bowl of soup'
    grams: int
    dish: int                                           # what the whole dish weighs, about, before water evaporates
    parts: dict                                         # nutrient -> Part, without goal and percent
    says: str = 'A normal portion of this kind of dish, from the Norwegian food table. The recipe does not say how big a portion is. The weight of the dish is roughly counted, and water that cooks away is not taken off.'      # always show it
    url: str = 'https://www.matvaretabellen.no/en/'


@dataclass(frozen=True)
class Serving:
    known: bool
    because: tuple
    servings: int | None
    parts: dict                                         # nutrient -> Part
    doubt: str = ''                                     # why this portion is not a normal plate. '' = nothing strange. Show it with the numbers


@dataclass(frozen=True)
class Per100:
    """What is in 100 g of the dish. The standard way to show it: it does not depend on for how many people the recipe says it is"""
    known: bool
    because: tuple                                      # not known: why. Known: what is not in it
    grams: int | None                                   # the whole dish, about
    parts: dict                                         # nutrient -> Part. goal and percent are of a day, for these 100 g. {} = not known. With missing: about this, it can be more or less, because what is missing has a weight too
    may_miss: int = 0                                   # grams that can be missing in the weight of the dish at most. 0 = everything that matters is weighed
    says: str = 'In 100 g of all ingredients together, as they go in, with the water that pasta or rice takes up. Water that cooks away is not taken off, so 100 g on your plate can have a little more.'      # always show it


@dataclass(frozen=True)
class Breakdown:
    """Where one number of a dish comes from. The amounts of `gives` add up to `total`"""
    name: str
    unit: str
    total: float | None                                 # None: of none of its foods
    per: str                                            # '100 g', 'serving', or 'dish': the whole dish, because the recipe does not say for how many people it is
    servings: int | None
    complete: bool                                      # False: the real total is this or more
    gives: tuple                                        # engine.portion.Gives, the most first
    without: tuple                                      # the foods without a number, by name
    says: str = 'An estimate from the ingredients, roughly counted for how they are cooked where we know it. Not measured, and not medical advice.'      # always show it


@dataclass(frozen=True)
class Picked:
    """A quick pick, opened"""
    wish: Wish
    gone: tuple                                         # what was in it and does not exist any more: "cuisine: atlantis"


class Filters:
    def __init__(self, finder):
        self.finder, self.k = finder, finder.k
        self.cuisines = {}                              # recipe -> its cuisines
        for c, some in self.k.every_cuisine.items():
            for r in some:
                self.cuisines.setdefault(r, []).append(c)
        self._effort, self._inside = {}, {}             # what we worked out before
        self._searches, self._said, self._bits = Recent(8), Recent(100), Recent(400)

    def standard(self, mine, **more):
        """The wish that somebody starts with: what Me says. more: what is different this time

        A standard for one serving would hide most dishes, because we cannot count them. So those stay, and notes() says it."""
        return Wish(**{'per_serving': mine.per_serving(), 'per_100': mine.per_100(), 'maybe': ('per_serving', 'per_100'), 'you': mine.about(), 'diet': mine.diet(), 'tools': mine.tools(), 'allergies': tuple(mine.get('allergies', [])), 'without': tuple(i for i in mine.dislikes() if i in self.k.names), **more})

    # ---- does it exist?
    def strange(self, wish):
        """[(filter, word)] that this app does not know"""
        known = {'cuisine': self.k.dishes_of.keys() | self.k.world.keys() | {g for rows in self.k.places.values() for r in rows for g in r[3:5]},
                 'allergies': self.finder.all_allergens, 'without': self.k.names.keys()}
        return [(name, x) for name, some in known.items() for x in getattr(wish, name) if x not in some]

    # ---- quick picks
    def choices(self, wish, mine, only=None):
        """What to keep of this wish: {filter: value}, for Kitchen.save_pick. Never allergies or tools; those always come from Me.

        only: the filters he ticked, kept also when they are the same as in Me. Not said: everything that differs from Me."""
        me = self.standard(mine)
        out = {f.name: getattr(wish, f.name) for f in dataclasses.fields(Wish) if f.name not in FROM_ME + NO_FILTER and (getattr(wish, f.name) != getattr(me, f.name) if only is None else f.name in only)}
        if 'without' in out:
            out['without'] = tuple(i for i in wish.without if i not in me.without)
        out = {name: list(x) if isinstance(x, tuple) else {n: list(v) if isinstance(v, tuple) else v for n, v in x.items()} if isinstance(x, dict) else x for name, x in out.items() if x or name != 'without'}
        return {**out, 'maybe': some} if (some := [name for name in wish.maybe if name in out]) else out

    def pick(self, choices, mine, now=None):
        """-> Picked: the choices of a quick pick on top of now, the wish on the screen, or else of Me. What no longer exists is left out, and named."""
        base, good, gone = now or self.standard(mine), {}, []
        for name, x in choices.items():
            if name == 'maybe':
                continue
            if name not in ALL or name in FROM_ME:
                gone.append(name)
                continue
            if x == {}:                                                         # "any" is a choice too
                good[name] = {}
            for one in x.items() if isinstance(x, dict) else x if isinstance(x, list) else [x]:
                part = dict([one]) if isinstance(x, dict) else (one,) if isinstance(x, list) else one
                try:
                    if self.strange(Wish(**{name: part})):
                        raise ValueError
                    good[name] = {**good.get(name, {}), **part} if isinstance(x, dict) else (*good.get(name, ()), one) if isinstance(x, list) else one
                except (ValueError, TypeError):
                    gone.append(f'{name}: {one[0] if isinstance(x, dict) else one}')
        good['maybe'] = tuple(n for n in ALL if n in (choices.get('maybe', ()) if n in good else base.maybe) and n != 'allergies')
        if 'without' in good:
            good['without'] = (*base.without, *good['without'])
        return Picked(dataclasses.replace(base, **good), tuple(gone))

    def effort(self, recipe):
        """-> Effort with its level and reasons, or None when we cannot read the steps"""
        if recipe not in self._effort:
            self._effort[recipe] = effort(self.k.recipe_work.get(recipe), self.k.recipe_methods.get(recipe, ()), self.finder.minutes[recipe])
        return self._effort[recipe]

    # ---- one filter, one dish: each gives an Answer
    @filter('dish', 'are of no kind that we know')
    def of_dish(self, hit, wish):
        soup = hit.id in self.finder.soups
        return Answer(YES if soup else NO, ('it is a soup' if soup else 'it is no soup',))

    @filter('cuisine', 'do not name a cuisine')
    def in_cuisine(self, hit, wish):
        mine = self.cuisines.get(hit.id)
        if not mine:
            return Answer(UNKNOWN, ('the recipe names no cuisine',))
        return Answer(YES if self.wanted_cuisines(wish.cuisine) & set(mine) else NO, (f'the recipe is {" and ".join(mine)}',))

    def wanted_cuisines(self, some):
        if some not in self._inside:
            self._inside[some] = set().union(*(inside(self.k, x) for x in some))
        return self._inside[some]

    @filter('home', 'have lines we do not understand, so you may have to buy more')
    def at_home(self, hit, wish):
        most, buy, maybe = HOME[wish.home], len(hit.missing), len(hit.unsure)
        why = (f'{buy} to buy' + (f': {", ".join(hit.missing)}' if buy else ''), *([f'{maybe} line{"s" * (maybe != 1)} we do not understand'] if maybe else ()))
        return Answer(NO if buy > most else YES if buy + maybe <= most else UNKNOWN, why)

    @filter('minutes', 'do not say how long they take')
    def in_time(self, hit, wish):
        takes, work = self.finder.minutes[hit.id], self.k.recipe_work.get(hit.id)
        if takes:
            return Answer(YES if takes <= wish.minutes else NO, (f'{duration(takes)}, says the recipe',))
        if work and (work.longest or 0) > wish.minutes:
            return Answer(NO, (f'one step alone takes {duration(work.longest)}',))
        return Answer(UNKNOWN, ('the recipe does not say how long it takes',))

    @filter('effort', 'have no steps that we can read')
    def of_effort(self, hit, wish):
        e = self.effort(hit.id)
        return Answer(YES if e.level in wish.effort else NO, e.because) if e else Answer(UNKNOWN, ('we could not read the steps of this recipe',))

    @filter('diet', 'have something in them that we are not sure of')
    def of_diet(self, hit, wish):
        return self.finder.suits(hit.id, wish.diet)

    @filter('tools', 'need a tool that you did not say yes or no to, or have no steps that we can read')
    def with_tools(self, hit, wish):
        return tools.enough(self.k.recipe_tools.get(hit.id), wish.tools)

    @filter('allergies', 'have a line that we do not understand, so your allergy may be in it')
    def of_allergies(self, hit, wish):
        """yes = we found nothing. That is never "free from", and the reason says so."""
        found = self.finder.allergens(hit.id, wish.allergies)
        if found:
            return Answer(NO, tuple(dict.fromkeys(f'{thing}: {allergen}' for thing, allergen in found)))
        lines = self.finder.lines[hit.id]
        unclear = tuple(f'we do not understand "{l.text}"' for l in lines if not (l.sure and l.options))
        if unclear or not lines:
            return Answer(UNKNOWN, unclear or ('we cannot read its ingredients',))
        label, nobody = self.check_the_label(hit.id), [i for i in self.finder.all_named(hit.id) if i not in self.k.checked]
        draft = sum(compared(self.k, i) is None for i in nobody)
        return Answer(YES, (f'we found no {" or ".join(wish.allergies)} in it. That is no proof: read the labels', *([f'check the label: {", ".join(label)}'] if label else ()),
                            *(['no person checked our allergen list' + (f', and {draft} of its ingredients we did not compare with a source' if draft else '')] if nobody else ())))

    def check_the_label(self, recipe):
        """What is made in a factory and differs per brand: we know of no such allergen in it, but there may be one"""
        return tuple(self.k.names[i] for i in self.finder.all_named(recipe) if compared(self.k, i) == 'label')

    @filter('without', 'have a line that we do not understand at all')
    def without_these(self, hit, wish):
        """Milder than an allergy: a line of which we are not sure counts for what it seems to be"""
        there = tuple(self.k.names[i] for i in wish.without if self.finder.contains(hit.id, i))
        if there:
            return Answer(NO, (f'it has {" and ".join(there)}',))
        unclear = tuple(f'we do not understand "{l.text}"' for l in self.finder.lines[hit.id] if not l.options)
        return Answer(UNKNOWN, unclear) if unclear else Answer(YES, (f'no line names {" or ".join(self.k.names[i] for i in wish.without)}',))

    @filter('per_serving', 'cannot be counted: the recipe does not say for how many people it is, or an amount is missing')
    def in_a_serving(self, hit, wish):
        c = self.k.recipe_servings[hit.id]
        if c.why or c.doubt:
            return Answer(UNKNOWN, (c.why or c.doubt,))
        answers = []
        for n, (least, most) in wish.per_serving.items():
            (amount, missing), (name, _, unit, _) = c.amounts[n], self.k.nutrients[n]
            got = None if amount is None else int(amount + .5)
            answers.append(self.compare(name, got, f'{got} {unit} in one serving', missing, least, most))
        return together(answers)

    @filter('per_100', 'cannot be counted per 100 g: we do not know what the dish weighs, or an amount is missing')
    def in_100_g(self, hit, wish):
        c, answers = self.k.recipe_servings[hit.id], []
        for n, (least, most) in wish.per_100.items():
            found, (name, _, unit, _) = c.in_100(n), self.k.nutrients[n]
            if not found:
                return Answer(UNKNOWN, (c.weighed.why if c.per else c.why,))
            amount, missing, surely = found
            digits = 0 if n == 'energy-kcal' else 1 if n in kitchen.PER_100 else 2                 # what a page shows
            got, sure = (None if x is None else round(x, digits) for x in (amount, surely))
            if missing and got is not None:                         # what is missing has a weight too, so only the least is certain
                got = sure
            answers.append(self.compare(name, got, f'{got:g} {unit} in 100 g' if got is not None else '', missing, least, most))
        return together(answers)

    @filter('of_day', 'have a food without a number for it, or cannot be counted')
    def of_a_day(self, hit, wish):
        c, need = self.k.recipe_servings[hit.id], goals.of_a_day(wish.you)
        if c.why or c.doubt:
            return Answer(UNKNOWN, (c.why or c.doubt,))
        answers = []
        for n, step in wish.of_day.items():
            amount, missing = c.amounts[n]
            got = None if amount is None else goals.percent(amount, need[n].amount)
            answers.append(self.compare(need[n].name, got, f'{got}% of a day in one serving', missing, 101 if step == 'over' else step, None))
        return together(answers)

    def compare(self, name, got, words, missing, least, most):
        """A number with a food missing is this or more: enough to be sure that it is above something, never that it is below"""
        if got is None:
            return Answer(UNKNOWN, (f'{name}: not known',))
        if most is not None and got > most:
            return Answer(NO, (f'{name}: {"at least " if missing else ""}{words}',))
        if missing and (most is not None or got < least):
            return Answer(UNKNOWN, (f'{name}: at least {words}, no number for {", ".join(missing)}',))
        return Answer(NO if least is not None and got < least else YES, (f'{name}: {"at least " if missing else ""}{words}',))

    def serving(self, recipe, you=None):
        """What one serving has, next to a day. you: Kitchen.about(). -> Serving"""
        c, need = self.k.recipe_servings[recipe], goals.of_a_day(you)
        if c.why:
            return Serving(False, (c.why,), c.servings, {})
        parts = {}
        for n, (amount, missing) in c.amounts.items():
            name, _, unit, _ = self.k.nutrients[n]
            goal = need.get(n)
            parts[n] = Part(name, amount, unit, amount is not None and not missing, missing, goal and goal.amount, goals.percent(amount, goal.amount) if goal and amount is not None else None,
                            goal.note if goal else '', goals.too_much(n, c.amounts, goal.amount) if goal else '')
        out = len(c.left_out)
        return Serving(True, (f'an estimate, with what cooking takes away where we know it, for {c.servings} {"person" if c.servings == 1 else "people"}', *([f'{out} of its {c.lines} lines {"is" if out == 1 else "are"} not in it: {"; ".join(c.left_out)}'] if out else ())), c.servings, parts, c.doubt)

    def per_100(self, recipe, you=None):
        """100 g of the dish, also when the recipe does not say for how many people it is. you: Kitchen.about() -> Per100"""
        c, need = self.k.recipe_servings[recipe], goals.daily(you)
        if not c.per or not c.weighed.grams:
            return Per100(False, (c.weighed.why if c.per else c.why,), None, {})
        parts = {}
        for n in self.k.nutrients:
            (amount, missing, _), goal = c.in_100(n), need.get(n)
            parts[n] = Part(self.k.nutrients[n][0], amount, self.k.nutrients[n][2], amount is not None and not missing, missing, goal and goal.amount,
                            goals.percent(amount, goal.amount) if goal and amount is not None else None, goals.DISH['notes'].get(n, ''), '')
        out = len(c.left_out)
        return Per100(True, (f'{out} of its {c.lines} lines {"is" if out == 1 else "are"} not in it: {"; ".join(c.left_out)}',) if out else (), round(c.weighed.grams), parts, round(c.weighed.unweighed))

    def whole_dish(self, recipe):
        """{nutrient: Part} of the whole dish, only for a recipe that does not say for how many people it is; else {}. No goal and no percent: a pan of soup is not somebody's day"""
        return {n: Part(self.k.nutrients[n][0], amount, self.k.nutrients[n][2], amount is not None and not missing, missing, None, None, '', '') for n, (amount, missing) in self.k.recipe_servings[recipe].whole.items()}

    @cached_property
    def portion_of(self):
        """category -> (kind of dish, words, grams)"""
        return {c: (kind, d['words'], d['grams']) for kind, d in load('portions.yaml')['dishes'].items() for c in d['categories']}

    def normal_portion(self, recipe):
        """One bowl of the soup -> NormalPortion. None: the recipe says for how many people it is, we have no portion for this kind of dish, or we do not know what the dish weighs"""
        c, info = self.k.recipe_servings[recipe], self.finder.info[recipe]
        whole, dish = c.whole, c.weighed.grams
        kind, words, grams = self.portion_of.get(info['category'], ('', '', 0))
        if not whole or not kind or kind == 'egg-dish' and not OMELETTE.search(info['title']):
            return None
        kcal = whole['energy-kcal'][0]
        if not dish or dish < grams or not kcal or kcal / dish * 100 > DENSEST.get(kind, 900):
            return None
        parts = {n: Part(p.name, p.amount and p.amount * grams / dish, p.unit, p.complete, p.missing, None, None, '', '') for n, p in self.whole_dish(recipe).items()}
        return NormalPortion(words, grams, round(dish), parts)

    def breakdown(self, recipe, nutrient, per=''):
        """Which food gives how much of this number. per: '100 g', or not said: one serving, or the whole dish when we know no serving. -> Breakdown, or None when the dish has no numbers"""
        c = self.k.recipe_servings[recipe]
        if not c.per or per == '100 g' and not c.weighed.grams:
            return None
        total, missing = c.in_100(nutrient)[:2] if per == '100 g' else (c.amounts or c.whole)[nutrient]
        name, _, unit, _ = self.k.nutrients[nutrient]
        gives = breakdown(self.k, self.finder.page(recipe)['lines'], nutrient, c.weighed.grams / 100 if per == '100 g' else c.servings) if total is not None else ()
        return Breakdown(name, unit, total, per or c.per, c.servings, total is not None and not missing, gives, missing)

    # ---- all together
    def on(self, wish):
        """The filters that are on, by name"""
        return [name for name in ALL if getattr(wish, name)]

    def answers(self, hit, wish):
        """{filter: Answer} for one dish, only the filters that are on. For "why do I not see this dish?" """
        return {name: ALL[name][0](self, hit, wish) for name in self.on(wish)}

    def notes(self, hit, wish):
        """{filter: sentences} that must stand on the card of a dish that find gave: what we do not know of it, and which labels to read"""
        out = {name: a.because for name, a in self.answers(hit, wish).items() if a.says == UNKNOWN}
        if wish.allergies and (label := self.check_the_label(hit.id)):
            out['allergies'] = (f'check the label: {", ".join(label)}',)
        return out

    def look(self, stock, wish, search):
        """-> (every hit of the search, {filter: what it says of each hit}). Both are kept, so another wish only costs the filters that changed."""
        if wrong := self.strange(wish):
            raise ValueError(f'we do not know: {", ".join(f"{name} {x}" for name, x in wrong)}')
        asked = tuple(stock), as_key(search)
        hits = self._searches.get(asked, lambda: tuple(self.finder.find(dict.fromkeys(stock), limit=None, **search)))
        same = asked if search.get('most_missing') is not None else as_key(search)              # what is in the search, does not change with your kitchen
        return hits, {name: self._said.get((asked if name == 'home' else same, name, as_key(getattr(wish, name)), as_key(wish.you) if name == 'of_day' else ''),
                                           lambda name=name: {h.id: ALL[name][0](self, h, wish).says for h in hits}) for name in self.on(wish)}

    def find(self, stock, wish, **search):
        """search: what Finder.find takes, such as want, text, soon, meal and either. Allergies go in the wish. -> Found, with every hit"""
        some, said = self.look(stock, wish, search)
        hits, hidden, unknown, unsure = [], {name: {NO: 0, UNKNOWN: 0} for name in said}, 0, 0
        for hit in some:
            against = {name: says[hit.id] for name, says in said.items() if says[hit.id] != YES}
            hides = {name: x for name, x in against.items() if x == NO or name not in wish.maybe}
            if not hides:
                hits.append(hit)
                unsure += bool(against)
            elif len(hides) == 1:
                (name, says), = hides.items()
                hidden[name][says] += 1
            unknown += bool(hides) and NO not in hides.values()
        return Found(tuple(hits), len(some), {name: Hidden(n[NO], n[UNKNOWN], ALL[name][1]) for name, n in hidden.items()}, unknown, unsure)

    def count(self, stock, wishes, **search):
        """[Count] for many wishes at once: every quick pick, or each step of a slider"""
        found = [self.find(stock, wish, **search) for wish in wishes]
        return [Count(len(f.hits), f.unsure) for f in found]


    # ---- the number behind every choice
    def counts(self, stock, wish, only=COUNTED, steps=(), **search):
        """{group: {value: Count}}: how many dishes you get with this choice, all other groups as they are, and what is chosen now in its own group off. The same numbers as count().

        '' in each group is the number with that group off. tools is the one exception: the number without that tool, your other tools as they are.
        only: the groups to count. steps: those of the slider for the time, in minutes. search: as in find. Every dish is one bit in a number, and what a filter says of all dishes is kept, so one choice more costs next to nothing.
        """
        if set(only) - set(COUNTED):
            raise ValueError(f'we cannot count {", ".join(sorted(set(only) - set(COUNTED)))}')
        if wrong := self.strange(wish):
            raise ValueError(f'we do not know: {", ".join(f"{name} {x}" for name, x in wrong)}')
        out = {}
        for group in only:
            asked = {**search, 'meal': ''} if group == 'meal' else search
            bits = lambda name, one: self.home_bits(stock, asked, one) if name == 'home' else self.bits(name, one, wish.you)
            shown = sure = self.found_bits(stock, asked)
            for name in self.on(wish):
                if name != group:
                    yes, unknown = bits(name, getattr(wish, name))
                    shown, sure = shown & (yes | unknown if name in wish.maybe else yes), sure & yes
            count = lambda yes, unknown=0: Count((n := (shown & (yes | unknown if group in wish.maybe else yes)).bit_count()), n - (sure & yes).bit_count())
            if group == 'meal':
                some = {m: (x, 0) for m, x in self.meal_bits.items()}
            elif group == 'cuisine':
                some = self.cuisine_bits
            else:
                values = {'dish': DISHES, 'diet': DIETS, 'effort': LEVELS, 'home': HOME, 'minutes': steps, 'tools': tools.TOOLS}[group]
                some = {v: bits(group, {**(wish.tools or dict.fromkeys(tools.TOOLS, True)), v: False} if group == 'tools' else (v,) if group == 'effort' else v) for v in values}
            out[group] = {'': count(-1), **{v: count(*x) for v, x in some.items()}}
        return out

    @cached_property
    def place(self):
        """recipe -> its bit"""
        return {r: n for n, r in enumerate(self.finder.info)}

    def pack(self, recipes):
        """These dishes as one number, a bit for each"""
        out = bytearray(len(self.place) // 8 + 1)
        for r in recipes:
            out[self.place[r] >> 3] |= 1 << (self.place[r] & 7)
        return int.from_bytes(out, 'little')

    def found_bits(self, stock, search):
        """The dishes that this search finds. Your kitchen changes only their order, except with most_missing"""
        key = as_key([list(stock) if search.get('most_missing') is not None else '', search])
        return self._bits.get(('found', key), lambda: self.pack(h.id for h in self.look(stock, Wish(), search)[0]))

    def home_bits(self, stock, search, home):
        def make():
            wish = Wish(home=home)
            says = {h.id: self.at_home(h, wish).says for h in self.look(stock, Wish(), search)[0]}
            return tuple(self.pack(r for r, x in says.items() if x == wanted) for wanted in (YES, UNKNOWN))
        return self._bits.get(('home', home, as_key([list(stock), search])), make)

    def warm(self, steps=()):
        """Work out once what each choice says of every dish, about a second. In the background when the app starts, so nobody waits for it"""
        self.counts([], Wish(), only=[x for x in COUNTED if x != 'home'], steps=steps)

    def bits(self, name, value, you):
        """(the dishes with yes, the dishes that we do not know) of one filter, for all our dishes. Not for home: that depends on the kitchen"""
        def make():
            wish = Wish(**{name: value, 'you': you})
            says = {r: ALL[name][0](self, Only(r), wish).says for r in self.place}
            return tuple(self.pack(r for r, x in says.items() if x == wanted) for wanted in (YES, UNKNOWN))
        return self._bits.get((name, as_key([value, you if name == 'of_day' else ''])), make)

    @cached_property
    def meal_bits(self):
        return {m: self.pack(r for r, x in self.finder.meal.items() if x == m) for m in sorted(set(self.finder.meal.values()))}

    @cached_property
    def cuisine_bits(self):
        """{cuisine, region or continent: (yes, unknown)}"""
        own = {c: self.pack(r for r in some if r in self.place) for c, some in self.k.every_cuisine.items()}
        nameless = self.pack(r for r in self.place if r not in self.cuisines)
        names = {*self.k.dishes_of, *self.k.world, *(x for rows in self.k.places.values() for row in rows for x in row[3:5])}
        together = lambda some: functools.reduce(lambda a, b: a | b, some, 0)
        return {name: (together(own.get(c, 0) for c in inside(self.k, name)), nameless) for name in names}


@dataclass(frozen=True)
class Only:
    """A dish without a kitchen: enough for every filter but home"""
    id: str


def together(answers):
    """More wishes in one filter: one no is no, else one unknown is unknown. The reasons are of those that decide."""
    says = next((x for x in (NO, UNKNOWN) if any(a.says == x for a in answers)), YES)
    return Answer(says, tuple(b for a in answers if a.says == says for b in a.because))


def as_key(x):
    """The same for the same choices, also when they come in another order"""
    return json.dumps(x, sort_keys=True, default=list)
