"""Filters for dishes that work together, and that say what they hide.

Every filter gives yes, no or unknown for a dish. Only yes is shown. A dish that is hidden by one filter alone is counted for that filter,
apart for "no" and for "we do not know", so a page can say: "38 more would fit, but they do not say how long they take".
"""
from dataclasses import dataclass, field

from engine import tools
from engine.answer import NO, UNKNOWN, YES, Answer
from engine.effort import LEVELS, duration, effort
from . import kitchen

HOME = {'all': 0, 'few': 3, 'more': 8}                  # how many things you may have to buy
DIETS = (*kitchen.DIETS, 'meat')                       # meat: only dishes that have it
WHY = {'cuisine': 'do not name a cuisine', 'home': 'have lines we do not understand, so you may have to buy more', 'minutes': 'do not say how long they take', 'effort': 'have no steps that we can read',
       'diet': 'have something in them that we are not sure of', 'tools': 'need a tool that you did not say yes or no to, or have no steps that we can read'}


@dataclass(frozen=True)
class Wish:
    """What you want to see. Empty = this filter is off."""
    cuisine: str = ''
    home: str = ''                                      # all, few or more
    minutes: int = 0                                    # at most this long
    effort: tuple = ()                                  # the levels you want: ('easy', 'some work')
    diet: str = ''
    tools: dict = field(default_factory=dict)           # {tool: True or False}, what Kitchen.tools() gives

    def __post_init__(self):
        if self.home not in ('', *HOME) or self.diet not in ('', *DIETS) or set(self.effort) - set(LEVELS) or set(self.tools) - set(tools.TOOLS):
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


class Filters:
    def __init__(self, finder):
        self.finder, self.k = finder, finder.k
        self.cuisines = {}                              # recipe -> its cuisines
        for c, some in self.k.every_cuisine.items():
            for r in some:
                self.cuisines.setdefault(r, []).append(c)
        self._effort = {}

    def standard(self, mine, **more):
        """The wish that somebody starts with: the diet and the tools of Me"""
        return Wish(**{'diet': mine.diet(), 'tools': mine.tools(), **more})

    def effort(self, recipe):
        """-> Effort with its level and reasons, or None when we cannot read the steps"""
        if recipe not in self._effort:
            self._effort[recipe] = effort(self.k.recipe_work.get(recipe), self.k.recipe_methods.get(recipe, ()), self.finder.minutes[recipe])
        return self._effort[recipe]

    # ---- one filter, one dish: each gives an Answer
    def in_cuisine(self, hit, wish):
        mine = self.cuisines.get(hit.id)
        if not mine:
            return Answer(UNKNOWN, ('the recipe names no cuisine',))
        return Answer(YES if wish.cuisine in mine else NO, (f'the recipe is {" and ".join(mine)}',))

    def at_home(self, hit, wish):
        most, buy, maybe = HOME[wish.home], len(hit.missing), len(hit.unsure)
        why = (f'{buy} to buy' + (f': {", ".join(hit.missing)}' if buy else ''), *([f'{maybe} line{"s" * (maybe != 1)} we do not understand'] if maybe else ()))
        return Answer(NO if buy > most else YES if buy + maybe <= most else UNKNOWN, why)

    def in_time(self, hit, wish):
        takes, work = self.finder.minutes[hit.id], self.k.recipe_work.get(hit.id)
        if takes:
            return Answer(YES if takes <= wish.minutes else NO, (f'{duration(takes)}, says the recipe',))
        if work and (work.longest or 0) > wish.minutes:
            return Answer(NO, (f'one step alone takes {duration(work.longest)}',))
        return Answer(UNKNOWN, ('the recipe does not say how long it takes',))

    def of_effort(self, hit, wish):
        e = self.effort(hit.id)
        return Answer(YES if e.level in wish.effort else NO, e.because) if e else Answer(UNKNOWN, ('we could not read the steps of this recipe',))

    def of_diet(self, hit, wish):
        return self.finder.suits(hit.id, wish.diet)

    def with_tools(self, hit, wish):
        return tools.enough(self.k.recipe_tools.get(hit.id), wish.tools)

    ALL = {'cuisine': in_cuisine, 'home': at_home, 'minutes': in_time, 'effort': of_effort, 'tools': with_tools, 'diet': of_diet}

    def answers(self, hit, wish):
        """{filter: Answer} for one dish, only the filters that are on. For "why do I not see this dish?" """
        return {name: check(self, hit, wish) for name, check in self.ALL.items() if getattr(wish, name)}

    def find(self, stock, wish, **search):
        """search: what Finder.find takes, such as want, text, mine, soon, meal and either. -> Found, with every hit"""
        some = self.finder.find(stock, limit=None, **search)
        on = [name for name in self.ALL if getattr(wish, name)]
        hits, hidden, unknown = [], {name: {NO: 0, UNKNOWN: 0} for name in on}, 0
        for hit in some:
            against = {name: a.says for name, a in self.answers(hit, wish).items() if a.says != YES}
            if not against:
                hits.append(hit)
            elif len(against) == 1:
                (name, says), = against.items()
                hidden[name][says] += 1
            unknown += bool(against) and NO not in against.values()
        return Found(tuple(hits), len(some), {name: Hidden(n[NO], n[UNKNOWN], WHY[name]) for name, n in hidden.items()}, unknown)
