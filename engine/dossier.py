"""Everything we know about one ingredient, ready for a page: each part with its source. No sentence here is made up.

The encyclopedia (engine/encyclopedia.py) writes the same facts as text files; this gives them as data.
"""
import re
from dataclasses import dataclass, field

from . import questions
from .ingredient_page import first_part

INSTEAD = re.compile(r'(?i)\b(?:substitut|don.t have|instead of|in place of|replace[ds]? (?:by|with))')
COMPARE = ('energy-kcal', 'protein', 'fat', 'carbohydrate', 'fibre')
TOPICS = {'choose-and-keep': 'Choosing and keeping', 'season': 'Season', 'use': 'How to use it', 'prepare': 'Preparing', 'what-it-is': 'What it is like'}
GROUPS = {'energy': 'The big parts', 'main': 'The big parts', 'fat': 'Kinds of fat', 'sugar': 'Kinds of sugar', 'mineral': 'Minerals', 'vitamin': 'Vitamins', 'other': 'Other'}


@dataclass
class Dossier:
    id: str
    name: str
    dutch: str
    group: str
    family: list                          # [(id, name)], from near to far
    kinds: list                           # [(id, name)]: what is a kind of this
    identity: object | None
    care: list                            # Finding: text and because
    allergens: list                       # [(allergen, level, a source says so too)]
    diet: dict
    edible: tuple | None                  # what is left after peeling
    weights: list                         # [(unit, grams, food, source)]
    tastes: list                          # Taste
    goes_with: list                       # [(id, name, because)]
    threes: list                          # [((a, b, c), in how many recipes)]
    mixes: list
    cuisines: list                        # [(cuisine, in how many recipes, of how many)]
    guides: dict                          # title -> (text, url)
    swaps: list                           # [(id, name, sentence, url)]
    replaces: list
    instead: list                         # [(text, url)]: paragraphs of the cookbook about what to use when you do not have it
    nutrition: object | None
    nutrients: dict = field(default_factory=dict)      # group -> [row]
    tables: list = field(default_factory=list)
    footprints: list = field(default_factory=list)
    elsewhere: list = field(default_factory=list)
    recipes: list = field(default_factory=list)        # ids, the simplest first
    claims: list = field(default_factory=list)
    seasons: list = field(default_factory=list)        # spring, summer ...; empty = not known
    substances: list = field(default_factory=list)     # [(part, substances)]: on the list of EFSA, no verdict


def nutrient_rows(k, nutrition, daily):
    """group -> [dict(id, name, amount, unit, note, percent)]. percent: of the daily amount on EU food labels"""
    out = {}
    if not nutrition:
        return out
    for n, (name, _, unit, group) in k.nutrients.items():
        if n not in nutrition.values or n == 'energy-kj':
            continue
        _, amount, _, note = nutrition.values[n]
        percent = 100 * amount / daily[n][0] if n in daily else None
        out.setdefault(GROUPS.get(group, group.capitalize()), []).append(dict(id=n, name=name, amount=amount, unit=unit, note=note, percent=percent))
    return out


def dossier(book, i, daily):
    """book: the Encyclopedia. daily: the amounts of knowledge/daily-intake.yaml"""
    k, name = book.k, book.k.names
    sure = k.confirmed(i)
    nutrition = k.nutrition(i)
    guides = k.guides(i)
    return Dossier(
        id=i, name=name[i], dutch=k.dutch[i], group=k.group[i],
        family=[(x, name[x]) for x in k.family(i)[1:]],
        kinds=[(x, name[x]) for x in k.kinds_of(i)],
        identity=k.identity(i),
        care=book.care(i),
        allergens=[(a, level, a in sure) for a, level in k.allergens(i)],
        diet=k.diet(i),
        weights=k.portions(i),
        edible=k.edible(i),
        tastes=k.tastes(i),
        goes_with=[(book.by_name(f.text), f.text, f.because) for f in questions.goes_with(k, i, 40)] if i in k.used_in else [],
        threes=[(three, n) for three, n in book.groups_of_three(k.used_in.get(i, ()), n=40) if i in three][:6],
        mixes=sorted(book.in_mix.get(i, ()), key=lambda m: m.title),
        cuisines=[(c, n, total) for _, c, n, total in book.cuisines_of(i)],
        guides={title: (first_part(guides[t][0], 900), guides[t][1]) for t, title in TOPICS.items() if t in guides},
        swaps=[(x, name[x], text, url) for x, text, url in k.swaps(i)],
        replaces=[(x, name[x], text, url) for x, text, url in k.replaces(i)],
        instead=[(p, url) for text, url in guides.values() for p in text.split('\n\n') if INSTEAD.search(p)][:2],
        nutrition=nutrition,
        nutrients=nutrient_rows(k, nutrition, daily),
        tables=k.tables_say(i, COMPARE),
        footprints=k.footprints(i),
        elsewhere=k.elsewhere(i),
        recipes=sorted(k.used_in.get(i, ()), key=lambda r: (len(k.recipes[r]), r)),
        claims=k.claims(i),
        seasons=[s for s in ('spring', 'summer', 'autumn', 'winter') if s in k.seasons.get(i, ())],
        substances=k.botanical(i),
    )
