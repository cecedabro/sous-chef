"""The page of one ingredient in encyclopedia/, as Markdown. Also what the AI reads about it.

Each function makes one section: it returns its lines, or nothing when we know nothing. `page` puts them under each other.
"""
import collections
import re

from . import questions

SENSES = ('sweet', 'sour', 'bitter', 'umami', 'salt', 'fat')
# In this order on the page. A new nutrient in knowledge/nutrients.yaml is in the app at once; for the encyclopedia, add it here.
SHOW = ('energy-kcal', 'protein', 'fat', 'fat-saturated', 'carbohydrate', 'sugars', 'fibre', 'salt', 'calcium', 'iron', 'magnesium', 'potassium', 'zinc', 'iodine', 'selenium',
        'vitamin-a', 'vitamin-b1', 'vitamin-b2', 'vitamin-b3', 'vitamin-b6', 'folate', 'vitamin-b12', 'vitamin-c', 'vitamin-d', 'vitamin-e', 'vitamin-k1')


# ---- small helpers
def table(head, rows):
    line = lambda cells: '| ' + ' | '.join(str(c) for c in cells) + ' |'
    return '\n'.join([line(head), '|' + '---|' * len(head), *map(line, rows)])


def amount(value):
    """(name, 2.5, 'mg', 'below') -> below 2.5 mg"""
    _, number, unit, note = value
    if note == 'trace':
        return 'trace'
    return f"{'below ' if note == 'below' else ''}{number:g} {unit}{' (calculated)' if note == 'calculated' else ''}"


def wiki(title):
    """The title of a Wikipedia article as it stands in a link"""
    return re.sub(r'[ ()?%]', lambda m: {' ': '_', '(': '%28', ')': '%29', '?': '%3F', '%': '%25'}[m[0]], title)


def first_part(text, most=700):
    """Whole paragraphs of a long text, as many as fit. Without links and headings."""
    out = ''
    for p in re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text).split('\n\n'):
        p = p.strip()
        if not p or p.startswith('#'):
            continue
        if out and len(out) + len(p) > most:
            break
        out += ('\n\n' if out else '') + p
    return out


def card(k, source):
    """A link to the card of a source: who made it, the licence, what it cannot tell"""
    return f'[{k.sources[source][0]}](../../data/sources/{source}/source.yaml)'


def cited(reasons):
    """'source: RIVM, title (law): https://...' -> ' ([RIVM](https://...))'"""
    return ''.join(f' ([{s.split(": ")[1].split(",")[0]}]({s.rsplit(": ", 1)[1]}))' for s in reasons if s.startswith('source: '))


# ---- the sections: (book, ingredient) -> lines
def top(book, i):
    k, family = book.k, book.k.family(i)
    said = 'Family: ' + ' → '.join(k.names[x] for x in family) + '.' if len(family) > 1 else ''
    return [f'# {k.names[i]}', '', f'*{k.dutch[i]}*, {k.group[i]}. {said}']


def what_it_is(book, i):
    x = book.k.identity(i)
    if not x:
        return []
    links = [f'[{name}](https://{lang}.wikipedia.org/wiki/{wiki(title)})' for name, lang, title in (('Wikipedia', 'en', x.article_en), ('Nederlands', 'nl', x.article_nl)) if title]
    links.append(f'[Wikidata {x.wikidata}](https://www.wikidata.org/wiki/{x.wikidata})')
    said = x.description[0].upper() + x.description[1:] + '. ' if x.description else ''
    latin = f'Latin: *{x.latin}*. ' if x.latin else ''
    return ['## What it is', '', said + latin + ' · '.join(links)]


def weights(book, i):
    some = book.k.portions(i)
    return some and ['## What it weighs', '', '; '.join(f'{unit}: about {grams:g} g ({card(book.k, source)}, "{food}")' for unit, grams, food, source in some) + '.']


def diet(book, i):
    known = book.k.diet_sources(i)
    who = lambda source: 'our own allergen list and food groups, not checked by a person' if source == 'our own draft' else f'{card(book.k, source)}, made by volunteers'
    return known and ['## Diet', '', *(f'- {name}: {answer} ({who(source)})' for name, answer, source in known)]


def in_the_wild(book, i):
    if i not in book.wild:
        return []
    plant = book.wild[i]
    weed = ', a common garden weed' if plant['weed'] else ''
    return ['## In the wild', '', f"{book.article(plant['article'])}{weed}. Usually eaten: {plant['part']}. *(draft)*", '',
            '**Only eat it when you are completely sure which plant it is.** See [picking wild plants](../wild/README.md).']


def safety(book, i):
    care = book.care(i)
    return care and ['## Safety', '', *(f'- {f.text}{cited(f.because)}' for f in care)]


def taste(book, i):
    by_state = collections.defaultdict(dict)
    for x in book.k.tastes(i):
        by_state[x.state].setdefault(x.sense, x.score)
    if not by_state:
        return []
    rows = [(state, *(f'{scores[s]:.0f}' if s in scores else '' for s in SENSES)) for state, scores in by_state.items()]
    return ['## Taste', '', table(('How', *SENSES), rows), '', '0 to 100, by a trained Dutch panel ([Dutch taste database](../../data/sources/dutch-taste-database/source.yaml)). Empty = not tested.']


def goes_with(book, i):
    good = questions.goes_with(book.k, i, 12) if i in book.k.used_in else []
    return good and ['## Goes with', '', *(f'- **{book.ing(book.by_name(f.text))}**: ' + '; '.join(f.because) for f in good)]


def in_threes(book, i):
    some = [(three, n) for three, n in book.groups_of_three(book.k.used_in.get(i, ()), n=40) if i in three][:6]
    return some and ['## In threes', '', *(f"- {' + '.join(book.ing(x) for x in three)}: {n} recipes" for three, n in some)]


def in_mixes(book, i):
    some = sorted(book.in_mix.get(i, ()), key=lambda m: m.title)
    return some and ['## In spice mixes and flavour bases', '', ', '.join(book.mix(m) for m in some[:40])]


def guide(topic, title):
    def section(book, i):
        guides = book.k.guides(i)
        if topic not in guides:
            return []
        text, url = guides[topic]
        return [f'## {title}', '', first_part(text), '', f'From the [Wikibooks Cookbook]({url}), CC BY-SA 4.0.']
    return section


def in_season(book, i):
    some = book.k.seasons.get(i)
    order = ('spring', 'summer', 'autumn', 'winter')
    return some and ['## In season in the Netherlands', '', f"{', '.join(s for s in order if s in some)}. Source: {card(book.k, 'eu-season-calendar')}, for the climate with the Netherlands in it."]


def swaps(book, i):
    some = book.k.swaps(i)
    return some and ['## Instead of it', '', *(f'- **{book.ing(other)}**: "{text}" ([Wikibooks]({url}))' for other, text, url in some)]


def cuisines(book, i):
    some = book.cuisines_of(i)
    return some and ['## Cuisines that use it most', '', *(f'- [{c}](../cuisines/{c}.md): in {hit} of {total} recipes' for _, c, hit, total in some)]


def nutrition(book, i):
    n, head = book.k.nutrition(i), ['## Nutrition per 100 g', '']
    if not n:
        return [*head, 'Not known: no clear match in our nutrition tables.']
    double = {'sodium': 'salt', 'alpha-tocopherol': 'vitamin-e'}                       # the same thing under another name
    rows = [(n.values[x][0], amount(n.values[x])) for x in SHOW if x in n.values and double.get(x) not in n.values]
    return [*head, f'{n.food} ({n.state}; {n.note}).', '', table(('What', 'Amount'), rows), '',
            f'Source: {card(book.k, n.source)}, food {n.code.split(":")[-1]}. A nutrient that is not listed is not known.',
            *(['', 'That table has no number for these, so they come from another one: ' + '; '.join(f'{n.values[x][0]}: {f.food} ({card(book.k, f.source)})' + (', the closest food' if f.match == 'close' else '') for x, f in n.filled.items() if x in SHOW) + '.'] if set(n.filled) & set(SHOW) else [])]


def footprint(book, i):
    some = book.k.footprints(i)
    lines = (f"- {f['co2']:.1f} kg CO2 equivalents per kilo, up to the {f['stage']}: {card(book.k, f['source_id'])}, \"{f['name_en']}\"" for f in some)
    return some and ['## Footprint', '', *lines, '', 'Averages with wide margins. RIVM asks not to use them to compare one food with another.']


def elsewhere(book, i):
    some = book.k.elsewhere(i)
    return some and ['## The same in other databases', '', ' · '.join(f'[{name} {value}]({url.replace(" ", "%20")})' for name, value, url in some)]


def recipes(book, i):
    k, used = book.k, book.k.used_in.get(i, ())
    simple = sorted(used, key=lambda r: (len(k.recipes[r]), r))[:8]
    return simple and [f'## Recipes ({len(used)})', '', *(f'- {book.recipe(r)}' for r in simple)]


SECTIONS = (what_it_is, weights, diet, in_the_wild, safety, taste, goes_with, in_threes, in_mixes, guide('choose-and-keep', 'Choosing and keeping'), in_season,
            guide('season', 'What the cookbook says about the season'), swaps, cuisines, nutrition, footprint, elsewhere, recipes)


def page(book, i):
    out = top(book, i)
    for section in SECTIONS:
        if lines := section(book, i):
            out += ['', *lines]
    return '\n'.join(out)
