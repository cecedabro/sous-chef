"""The filter on Cook: what is chosen, as a web address and back, and what the page shows of it. What fits is decided in app/logic/filters.py.

The address holds only what differs from Me. So an old link or bookmark can never hide a new allergy.
The form itself sends everything that is ticked, with f=1. app.js then puts the short address in its place.
"""
import dataclasses
from dataclasses import dataclass
from urllib.parse import urlencode

from engine import cuisines
from engine.effort import LEVELS
from engine.tools import NEEDED, ONE_OF, TOOLS
from ..logic.filters import Wish

KINDS = {'dinner': 'Dinner', 'breakfast': 'Breakfast', 'small': 'Small dishes', 'bread': 'Bread', 'sweet': 'Sweet', 'drink': 'Drinks', 'extra': 'Sauces and extras', '': 'Every kind'}
HOMES = {'': 'Any', 'all': 'All in stock', 'few': 'Buy up to 3'}
DIETS = {'': 'Everything', 'no meat': 'No meat', 'vegetarian': 'Vegetarian', 'vegan': 'Vegan'}
EFFORT = {'easy': 'Easy', 'some work': 'Some work', 'project': 'A project'}
SECTIONS = {'quick': 'Quick picks', 'meal': 'Kind of dish', 'minutes': 'Time to prepare', 'diet': 'Diet', 'cuisine': 'Cuisine', 'allergies': 'Allergies', 'effort': 'Effort, tools'}
ALSO = {'new': 'quick', 'map': 'cuisine'}                                   # a page inside a section
MINUTES = (5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 60, 75, 90, 120, 180)   # small steps where most dishes are. The end of the slider is "any"
MARKS = (15, 30, 45, 60, 90)
LONGEST = 1440
ALLERGENS = {'crustacean': ('Crustaceans', 'shrimp, crab'), 'mollusc': ('Molluscs', 'mussel, squid'), 'nut': ('Nuts', ''), 'sulphite': ('Sulphites', '')}
READY = {'Ready in 30 min': ({'minutes': 30}, 'spaghetti'), 'All in stock': ({'home': 'all'}, 'egg'), 'No meat': ({'diet': 'no meat'}, 'eggplant'), 'Easy to make': ({'effort': ['easy']}, 'potato')}
ART = ('salmon', 'spinach', 'lemon', 'chicken', 'rice', 'chickpea', 'tomato', 'cheddar')
MOST_TOOLS = 10                                                             # in sight; the rest behind "more"
LANDS = {'Northern America': '1/1/span 2/span 4', 'Northern Europe': '1/5/auto/span 4', 'Eastern Asia': '1/9/span 2/span 4', 'Western Europe': '2/5/auto/span 2', 'Eastern Europe': '2/7/auto/span 2',
         'Central America': '3/1/auto/span 2', 'Caribbean': '3/3/auto/span 2', 'Southern Europe': '3/5/auto/span 3', 'Western Asia': '3/8/auto/span 2', 'South-eastern Asia': '3/10/span 2/span 3',
         'South America': '4/2/span 2/span 3', 'Northern Africa': '4/5/auto/span 3', 'Southern Asia': '4/8/auto/span 2', 'Western Africa': '5/5/auto/span 2', 'Eastern Africa': '5/7/auto/span 2',
         'Middle Africa': '6/5/auto/span 2', 'Southern Africa': '6/7/auto/span 2', 'Australia and New Zealand': '5/9/span 2/span 4'}      # row / column: about where it is on a map


def nice(name):
    """costa-rican -> Costa Rican, Southern Europe stays"""
    return name if name[:1].isupper() else name.replace('-', ' ').title()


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
        wish = Wish(cuisine=self.widest(x for x in query.getlist('cuisine') if not self.filters.strange(Wish(cuisine=(x,)))), home=one('home', HOMES, ''),
                    minutes=min(int(minutes[:6]), LONGEST) if minutes.isascii() and minutes.isdecimal() else 0, effort=some('effort', LEVELS),
                    diet='' if diet == 'any' else diet if diet in DIETS and diet else '' if full else me.diet,
                    tools=self.read_tools(query, me.tools), allergies=allergies, without=without)
        return Choice(wish, query.get('q', '')[:200], one('meal', KINDS, 'dinner')), unknown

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
        w, me = choice.wish, self.filters.standard(kitchen)
        lack, mine = ({t for t, yes in x.items() if not yes} for x in (w.tools, me.tools))
        return [*([('q', choice.q)] if choice.q else []), *([('meal', choice.meal)] if choice.meal != 'dinner' else []), *([('home', w.home)] if w.home else []),
                *([('minutes', w.minutes)] if w.minutes else []), *([('diet', w.diet or 'any')] if w.diet != me.diet else []),
                *(('cuisine', x) for x in w.cuisine), *(('effort', x) for x in w.effort),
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
        if name == 'minutes':
            return f'Up to {value} min' if value else ''
        if name == 'diet':
            return DIETS.get(value, nice(value)) if value else ''
        if name in ('cuisine', 'effort'):
            said = [EFFORT[x] if name == 'effort' else nice(x) for x in value]
            return ', '.join(said[:2]) + (f' +{len(said) - 2}' if len(said) > 2 else '')
        if name == 'without':
            return self.first('No', [self.k.names[i] for i in value])
        return ''

    @staticmethod
    def first(word, some):
        return f'{word} {some[0]}' + (f' +{len(some) - 1}' if len(some) > 1 else '') if some else ''

    def leaves_out(self, wish):
        return self.first('No', [self.allergen(a)[0].lower() for a in wish.allergies] + [self.k.names[i] for i in wish.without])

    @staticmethod
    def allergen(a):
        return ALLERGENS.get(a, (a.capitalize(), ''))

    def view(self, choice, kitchen, open='', found=None, edit='', unknown=()):
        """Everything that templates/filter.html needs"""
        w, me, filters = choice.wish, self.filters.standard(kitchen), self.filters
        to = lambda **new: self.url(dataclasses.replace(choice, wish=dataclasses.replace(w, **new)), kitchen)
        lack = [t for t, yes in w.tools.items() if not yes]
        tool = lambda t: TOOLS[t]['en'].split(' (')[0].split(', ')[0]
        says = {'meal': KINDS[choice.meal], 'minutes': self.words('minutes', w.minutes), 'diet': self.words('diet', w.diet), 'cuisine': self.words('cuisine', w.cuisine), 'allergies': self.leaves_out(w),
                'effort': ', '.join(x for x in (self.words('effort', w.effort), self.first('no', [tool(t) for t in lack])) if x)}
        off = {'meal': self.url(dataclasses.replace(choice, meal='dinner'), kitchen), 'minutes': to(minutes=0), 'diet': to(diet=''), 'cuisine': to(cuisine=()), 'effort': to(effort=(), tools=me.tools)}
        labels = [(name, says[name], off.get(name)) for name in SECTIONS if says.get(name) and not (name == 'meal' and choice.meal == 'dinner')]
        if asleep := [a for a in me.allergies if a not in w.allergies]:            # never in silence
            labels.append(('allergies', f'{self.allergen(asleep[0])[0]}{" +" + str(len(asleep) - 1) if len(asleep) > 1 else ""} not left out now', to(allergies=tuple(dict.fromkeys((*me.allergies, *w.allergies))))))
        picks = []
        for name, (choices, picture, own) in {**{n: (*x, False) for n, x in READY.items()}, **{n: (x['choices'], x['picture'], True) for n, x in kitchen.picks().items()}}.items():
            picked = filters.pick(choices, kitchen, now=w)
            good = {x: v for x, v in choices.items() if x in {f.name for f in dataclasses.fields(Wish)}}
            on = picked.wish == w and len(picked.gone) < sum(len(v) if isinstance(v, list) else 1 for v in good.values())
            picks.append(dict(name=name, picture=picture, own=own, on=on, gone=picked.gone, url=to(**{n: getattr(me, n) for n in good}) if on else to(**{n: getattr(picked.wish, n) for n in good})))
        old = kitchen.picks().get(edit)
        keep = old['choices'] if old else filters.choices(w, kitchen)
        ticked = set().union(*(cuisines.inside(self.k, x) for x in w.cuisine)) if w.cuisine else set()
        chosen = lambda g: g.name in w.cuisine or bool(ticked) and cuisines.inside(self.k, g.name) <= ticked
        some = lambda g: bool(ticked & cuisines.inside(self.k, g.name))
        most = max((r.dishes for g in self.tree for r in g.inside), default=1)
        hidden = found.hidden if found else {}
        return dict(
            choice=choice, wish=w, me=me, open=open if open in SECTIONS or open in ALSO else '', at=ALSO.get(open, open), sections=SECTIONS, says=says, labels=labels, total=len(found.hits) if found else 0,
            reset=self.url(Choice(filters.standard(kitchen, home=w.home), choice.q, 'dinner'), kitchen), here=self.url(choice, kitchen),
            homes=HOMES, kinds=KINDS, diets=DIETS, efforts=EFFORT, minutes=MINUTES, marks=MARKS, step=next((n for n, m in enumerate(MINUTES) if w.minutes and m >= w.minutes), len(MINUTES)),
            tree=self.tree, elsewhere=self.elsewhere, chosen=chosen, some=some, nice=nice, named=len(set().union(*self.k.dishes_of.values())), all_dishes=len(self.k.titles),
            lands=[(r.name, r.dishes, LANDS[r.name], round((r.dishes / most) ** .5 * 100)) for g in self.tree for r in g.inside if r.name in LANDS],
            allergens=[(a, *self.allergen(a), a in w.allergies, a in me.allergies) for a in sorted(self.c.finder.all_allergens, key=lambda a: (a not in me.allergies, a))],
            without=list(dict.fromkeys((*me.without, *w.without))), unknown=self.c.unknown(list(unknown)), tools=[(t, tool(t), t not in lack) for t in self.tools], most_tools=MOST_TOOLS,
            picks=picks, art=[i for i in ART if self.c.pictures.url(i)], edit=edit if old else '', art_now=old['picture'] if old else ART[0],
            keep=[(name, self.words(name, tuple(v) if isinstance(v, list) else v) or {'diet': 'Everything', 'home': 'Any'}.get(name, 'Any')) for name, v in keep.items()],
            hidden=hidden, changed={n: getattr(w, n) != getattr(me, n) for n in ('diet', 'without')} | {'tools': set(lack) != {t for t, yes in me.tools.items() if not yes}})
