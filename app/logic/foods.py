"""Search in the ingredients: "the most iron per 100 g". Each filter answers yes, no or not known, as with the dishes in filters.py, and what is not known is counted, never hidden in silence."""
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from engine.allergens import compared
from engine.answer import NO, UNKNOWN, YES, Answer
from engine.matching import key
from .find import FREE
from .goals import BY_THE_SPOON, NOT_AS_SUCH

PORTIONS = Path(__file__).resolve().parent.parent.parent/'knowledge/portions.yaml'         # made by the sources chat. Not there: then no portion is known
SEASONS = ('spring', 'summer', 'autumn', 'winter')
STATES = {'': 'as you buy it', 'cooked': 'cooked'}
PER = ('100 g', 'portion')
SEA = {'fish', 'crustacean', 'mollusc'}
MEAT_TOO = {'xo-sauce'}                                 # from the sea, and with ham
LITTLE = 20                                             # grams. A portion of so much or less: say how little that is
WATERY = ('vegetable', 'wild plant')                    # dried they weigh next to nothing: seaweed, mushrooms


@dataclass(frozen=True)
class Portion:
    grams: float
    words: str                                          # "a teaspoon, dried"


@dataclass(frozen=True)
class FoodWish:
    """What you look for in an ingredient. Everything empty = every ingredient"""
    least: dict = field(default_factory=dict)           # {'iron': 5}: at least so much, in the unit of k.nutrients, per 100 g or per portion
    most: dict = field(default_factory=dict)
    group: tuple = ()                                   # one of these: 'vegetable', 'nut and seed' ...
    season: str = ''                                    # one of SEASONS, in the climate of the Netherlands
    home: bool = False
    diet: str = ''                                      # 'no meat', 'vegetarian' or 'vegan'
    allergies: tuple = ()
    numbers: str = ''                                   # 'known' or 'unknown': does it have nutrition numbers at all?
    state: str = ''                                     # one of STATES. No filter: it says of which food the numbers are
    maybe: tuple = ()                                   # filters of which the "not known" are shown too. Never allergies


@dataclass(frozen=True)
class FoodHit:
    id: str
    name: str
    amount: float | None                                # of the nutrient you sort on. None: not known, or you sort on the name
    unit: str
    per: str
    grams: float | None                                 # what the amount is of: 100, or the portion
    state: str                                          # raw, cooked, dried, as-sold ... Always show it: dried beans are no cooked beans
    food: str                                           # the food in the table
    source: str
    url: str | None
    close: bool                                         # not the same food but the closest one
    less: bool                                          # the table says "less than" this amount
    small: str                                          # you eat little of it: show this sentence with the number. '' = no need
    notes: tuple                                        # what else must stand with it: "check the label", or what we do not know


@dataclass(frozen=True)
class FoundFoods:
    hits: tuple                                         # not more than the limit
    total: int                                          # how many there are without the limit
    unsure: int                                         # so many of them are only there because of `maybe`. They come last
    hidden: dict                                        # filter -> (how many do not fit, how many we do not know). An ingredient can count in more than one
    unsorted: int                                       # so many hits have no number to sort on. They come after the others


class Foods:
    def __init__(self, finder, portions=PORTIONS):
        self.finder, self.k = finder, finder.k
        self.kinds = yaml.safe_load(portions.read_text(encoding='utf-8'))['foods'] if portions.exists() else []

    def standard(self, kitchen, **more):
        """The wish that somebody starts with: the allergies and the diet from Me"""
        return FoodWish(**{'allergies': tuple(kitchen.get('allergies', [])), 'diet': kitchen.diet(), **more})

    # ---- one ingredient
    def portion(self, ingredient, state=''):
        """What one person normally eats of it, or None when we do not know. state: that of the numbers; dry pasta weighs less than cooked"""
        if state == 'dried' and self.k.group[ingredient] in WATERY:
            return None                                 # a portion of vegetables is 150 g fresh, and nobody eats so much of it dried
        family = self.k.family(ingredient)
        for x in self.kinds:
            if (set(family) & set(x.get('for', ())) or self.k.group[ingredient] in x.get('groups', ())) and not set(family) & set(x.get('not', ())):
                grams = x.get('as_sold') or x.get('cooked' if state in ('cooked', 'tinned') else 'raw')
                return Portion(grams, x['words']) if grams and not (grams > LITTLE and ingredient in BY_THE_SPOON) else None      # nobody eats 150 g of lemongrass
        return None

    def numbers(self, ingredient, state=''):
        """Its own nutrition, or None. A red onion with the numbers of an onion has none of its own: else one food would fill the whole list"""
        n = self.k.nutrition(ingredient, state or None)
        return n if n and not n.note.startswith('borrowed') and (not state or n.state == state) else None

    def amount(self, ingredient, nutrient, per='100 g', state=''):
        """-> (amount, is it "less than"?, None) or (None, False, why we do not know it)"""
        n = self.numbers(ingredient, state)
        if not n or nutrient not in n.values:
            return None, False, f'no number for {self.k.nutrients[nutrient][0].lower()}' + (f', {STATES[state]}' if state else '')
        value, less = n.values[nutrient][1], n.values[nutrient][3] == 'below'
        if per == '100 g':
            return value, less, None
        p = self.portion(ingredient, n.state)
        return (value * p.grams / 100, less, None) if p else (None, False, 'we do not know what a normal portion of it is')

    def small(self, ingredient, state=''):
        """The sentence for food of which you eat little, or ''. 100 g of dried thyme is nobody's dinner"""
        p = self.portion(ingredient, state)
        if p and p.grams <= LITTLE:
            return f'you eat little of it: {p.words} is {p.grams:g} g'
        light = state == 'dried' and self.k.group[ingredient] in WATERY
        return 'you eat little of it at a time' if not p and (light or self.k.group[ingredient] in NOT_AS_SUCH or ingredient in BY_THE_SPOON) else ''

    # ---- the filters
    def answers(self, ingredient, wish, stock=(), per='100 g', home=None):
        """{filter: Answer}, only the filters that are on"""
        k, out = self.k, {}
        for side, limits in (('least', wish.least), ('most', wish.most)):
            said = [self.within(ingredient, n, x, side, per, wish.state) for n, x in limits.items()]
            if said:
                worst = next((a for says in (NO, UNKNOWN) for a in said if a.says == says), said[0])
                out[side] = Answer(worst.says, tuple(r for a in said if a.says == worst.says for r in a.because))
        if wish.group:
            out['group'] = Answer(YES if k.group[ingredient] in wish.group else NO, (k.group[ingredient],))
        if wish.season:
            when = k.seasons.get(ingredient)
            out['season'] = Answer(YES if wish.season in when else NO, (f'in season in {" and ".join(s for s in SEASONS if s in when)}',)) if when else Answer(UNKNOWN, ('we do not know its season',))
        if wish.home:
            there = ingredient in FREE or self.finder.at_home((ingredient,), self.finder.home(stock) if home is None else home)
            out['home'] = Answer(YES if there else NO, ('at home' if there else 'not at home',))
        if wish.diet:
            out['diet'] = self.of_diet(ingredient, wish.diet)
        if wish.allergies:
            has = [a for a in self.finder.allergens_in[ingredient] if a in wish.allergies]
            why = ('check the label',) if compared(k, ingredient) == 'label' else ()
            out['allergies'] = Answer(NO, tuple(has)) if has else Answer(YES, why)                 # yes = we found nothing. The page says once that this is no proof
        if wish.numbers:
            out['numbers'] = Answer(YES if bool(self.numbers(ingredient, wish.state)) == (wish.numbers == 'known') else NO, ())
        return out

    def within(self, ingredient, nutrient, limit, side, per, state):
        got, less, why = self.amount(ingredient, nutrient, per, state)
        if why:
            return Answer(UNKNOWN, (why,))
        name, _, unit, _ = self.k.nutrients[nutrient]
        said = (f'{name}: {"less than " if less else ""}{got:g} {unit}',)
        if side == 'most':
            return Answer(YES if got <= limit else UNKNOWN if less else NO, said)
        return Answer(NO if got < limit else UNKNOWN if less else YES, said)

    def of_diet(self, ingredient, diet):
        if diet == 'no meat':
            return self.without_meat(ingredient)
        says = self.k.diet(ingredient).get(diet)
        return Answer({'yes': YES, 'no': NO}.get(says, UNKNOWN), () if says == 'yes' else (f'it is not {diet}',) if says == 'no' else (f'we do not know if it is {diet}',))

    def without_meat(self, ingredient):
        """Fish is fine. What is not vegetarian and does not come from the sea is made from meat: chicken stock, lard, gelatin"""
        vegetarian, sea = self.k.diet(ingredient).get('vegetarian'), SEA & set(self.finder.allergens_in[ingredient])
        if self.finder.is_meat(ingredient) or ingredient in MEAT_TOO or vegetarian == 'no' and not sea and self.k.group[ingredient] not in ('fish', 'dairy and egg'):
            return Answer(NO, ('it is meat, or made from it',))
        if vegetarian == 'yes' or self.k.group[ingredient] == 'fish' or vegetarian == 'no' and sea:
            return Answer(YES)
        return Answer(UNKNOWN, ('we do not know if there is meat in it',))

    # ---- the search
    def find(self, stock=(), wish=FoodWish(), sort='name', per='100 g', text='', least_first=False, limit=None):
        """-> FoundFoods. sort: 'name', or a nutrient, the most first. text: a part of the name, in English or Dutch"""
        self.check(wish, sort, per)
        k, asked, home, hidden, sure, unsure = self.k, key(text), self.finder.home(stock), {}, [], []
        for i in k.names:
            if asked and asked not in key(k.names[i]) and asked not in key(k.dutch[i]):
                continue
            said = self.answers(i, wish, stock, per, home)
            for name, a in said.items():
                if a.says != YES:
                    no, unknown = hidden.get(name, (0, 0))
                    hidden[name] = (no + (a.says == NO), unknown + (a.says == UNKNOWN))
            doubts = [name for name, a in said.items() if a.says == UNKNOWN]
            if any(a.says == NO for a in said.values()) or any(name not in wish.maybe or name == 'allergies' for name in doubts):
                continue
            notes = tuple(r for name in (*doubts, *(['allergies'] if 'allergies' in said else [])) for r in said[name].because)
            (unsure if doubts else sure).append(self.hit(i, sort, per, wish.state, notes))
        order = lambda h: (h.amount is None, (h.amount or 0) * (1 if least_first else -1) if not h.less or least_first else 0, h.name)
        for some in (sure, unsure):
            some.sort(key=order)
        return FoundFoods((*sure, *unsure)[:limit], len(sure) + len(unsure), len(unsure), hidden, sum(h.amount is None for h in (*sure, *unsure)) if sort != 'name' else 0)

    def count(self, stock=(), wish=FoodWish(), per='100 g', text=''):
        """How many ingredients fit, for the button "Show 41 foods" """
        return self.find(stock, wish, per=per, text=text, limit=0).total

    def hit(self, i, sort, per, state, notes):
        k, n = self.k, self.numbers(i, state)
        amount, less, why = self.amount(i, sort, per, state) if sort != 'name' else (None, False, None)
        p = self.portion(i, n.state) if n and per == 'portion' else None
        f = n and n.filled.get(sort)                                               # this one number comes from another table: name that one
        return FoodHit(i, k.names[i], amount, k.nutrients[sort][2] if sort != 'name' else '', per, 100 if per == '100 g' else p and p.grams, n.state if n else '', f.food if f else n.food if n else '',
                       f.source if f else n.source if n else '', f.url if f else k.food_url(n.code) if n else None, bool(n and n.note != 'same food' or f and f.match == 'close'), less,
                       self.small(i, n.state if n else ''), tuple(dict.fromkeys((*notes, *((why,) if why else ())))))

    def check(self, wish, sort, per):
        """A wrong word must not give an empty list"""
        k = self.k
        wrong = [n for n in (*wish.least, *wish.most, *(() if sort == 'name' else (sort,))) if n not in k.nutrients] + [g for g in wish.group if g not in set(k.group.values())] + [a for a in wish.allergies if a not in self.finder.all_allergens]
        wrong += [x for x, known in ((wish.season, ('', *SEASONS)), (wish.diet, ('', 'no meat', 'vegetarian', 'vegan')), (wish.numbers, ('', 'known', 'unknown')), (wish.state, STATES), (per, PER)) if x not in known]
        if wrong:
            raise ValueError(f'we do not know {", ".join(map(str, wrong))}')
