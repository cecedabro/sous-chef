"""Filters for dishes that work together, and that say what they hide.

Every filter gives yes, no or unknown for a dish. Only yes is shown. A dish that is hidden by one filter alone is counted for that filter,
apart for "no" and for "we do not know", so a page can say: "38 more would fit, but they do not say how long they take".

A new filter is two things: a field in Wish with the same name, and a method of Filters with @filter above it. The rest follows by itself.
"""
import dataclasses
from dataclasses import dataclass, field

from engine import tools
from engine.answer import NO, UNKNOWN, YES, Answer
from engine.cuisines import inside
from engine.effort import LEVELS, duration, effort
from . import kitchen

HOME = {'all': 0, 'few': 3, 'more': 8}                  # how many things you may have to buy
DIETS = (*kitchen.DIETS, 'meat')                       # meat: only dishes that have it
FROM_ME = ('allergies', 'tools')                       # always as in Me: a quick pick never holds them, so an old pick cannot hide a new allergy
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
    cuisine: tuple = ()                                 # one is enough: ('greek', 'Eastern Asia', 'Africa'), cuisines, regions and continents
    home: str = ''                                      # all, few or more
    minutes: int = 0                                    # at most this long
    effort: tuple = ()                                  # the levels you want: ('easy', 'some work')
    diet: str = ''
    tools: dict = field(default_factory=dict)           # {tool: True or False}, what Kitchen.tools() gives
    allergies: tuple = ()                               # allergens that must not be in it
    without: tuple = ()                                 # ingredients you do not like

    def __post_init__(self):
        for name in ('cuisine', 'effort', 'allergies', 'without'):
            some = getattr(self, name)
            object.__setattr__(self, name, tuple(dict.fromkeys([some] if some and isinstance(some, str) else some)))
        if self.home not in ('', *HOME) or self.diet not in ('', *DIETS) or set(self.effort) - set(LEVELS) or set(self.tools) - set(tools.TOOLS) or not isinstance(self.minutes, int):
            raise ValueError(f'this filter does not exist: {self}')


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
    unknown: int                                        # dishes that no filter says no to, but one or more does not know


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

    def standard(self, mine, **more):
        """The wish that somebody starts with: the diet, tools, allergies and dislikes of Me. more: what is different this time"""
        return Wish(**{'diet': mine.diet(), 'tools': mine.tools(), 'allergies': tuple(mine.get('allergies', [])), 'without': tuple(i for i in mine.dislikes() if i in self.k.names), **more})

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
        out = {f.name: getattr(wish, f.name) for f in dataclasses.fields(Wish) if f.name not in FROM_ME and (getattr(wish, f.name) != getattr(me, f.name) if only is None else f.name in only)}
        if 'without' in out:
            out['without'] = tuple(i for i in wish.without if i not in me.without)
        return {name: list(x) if isinstance(x, tuple) else x for name, x in out.items() if x or name != 'without'}

    def pick(self, choices, mine, now=None):
        """-> Picked: the choices of a quick pick on top of now, the wish on the screen, or else of Me. What no longer exists is left out, and named."""
        base, good, gone = now or self.standard(mine), {}, []
        for name, x in choices.items():
            if name not in ALL or name in FROM_ME:
                gone.append(name)
                continue
            for one in x if isinstance(x, list) else [x]:
                try:
                    if self.strange(Wish(**{name: (one,) if isinstance(x, list) else one})):
                        raise ValueError
                    good[name] = (*good.get(name, ()), one) if isinstance(x, list) else one
                except (ValueError, TypeError):
                    gone.append(f'{name}: {one}')
        if 'without' in good:
            good['without'] = (*base.without, *good['without'])
        return Picked(dataclasses.replace(base, **good), tuple(gone))

    def effort(self, recipe):
        """-> Effort with its level and reasons, or None when we cannot read the steps"""
        if recipe not in self._effort:
            self._effort[recipe] = effort(self.k.recipe_work.get(recipe), self.k.recipe_methods.get(recipe, ()), self.finder.minutes[recipe])
        return self._effort[recipe]

    # ---- one filter, one dish: each gives an Answer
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
        draft = len({o for l in lines for o in l.options if o not in self.k.checked})
        return Answer(YES, (f'we found no {" or ".join(wish.allergies)} in it. That is no proof: read the labels', *([f'nobody checked our allergen list for {draft} of its ingredients'] if draft else ())))

    @filter('without', 'have a line that we do not understand at all')
    def without_these(self, hit, wish):
        """Milder than an allergy: a line of which we are not sure counts for what it seems to be"""
        there = tuple(self.k.names[i] for i in wish.without if self.finder.contains(hit.id, i))
        if there:
            return Answer(NO, (f'it has {" and ".join(there)}',))
        unclear = tuple(f'we do not understand "{l.text}"' for l in self.finder.lines[hit.id] if not l.options)
        return Answer(UNKNOWN, unclear) if unclear else Answer(YES, (f'no line names {" or ".join(self.k.names[i] for i in wish.without)}',))

    def answers(self, hit, wish):
        """{filter: Answer} for one dish, only the filters that are on. For "why do I not see this dish?" """
        return {name: check(self, hit, wish) for name, (check, _) in ALL.items() if getattr(wish, name)}

    def find(self, stock, wish, **search):
        """search: what Finder.find takes, such as want, text, soon, meal and either. Allergies go in the wish. -> Found, with every hit"""
        if wrong := self.strange(wish):
            raise ValueError(f'we do not know: {", ".join(f"{name} {x}" for name, x in wrong)}')
        some = self.finder.find(stock, limit=None, **search)
        on = [name for name in ALL if getattr(wish, name)]
        hits, hidden, unknown = [], {name: {NO: 0, UNKNOWN: 0} for name in on}, 0
        for hit in some:
            against = {name: a.says for name, a in self.answers(hit, wish).items() if a.says != YES}
            if not against:
                hits.append(hit)
            elif len(against) == 1:
                (name, says), = against.items()
                hidden[name][says] += 1
            unknown += bool(against) and NO not in against.values()
        return Found(tuple(hits), len(some), {name: Hidden(n[NO], n[UNKNOWN], ALL[name][1]) for name, n in hidden.items()}, unknown)
