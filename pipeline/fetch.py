"""Look at the makers for a new version of a dataset, and take it over only when it is sound.

A new file first goes to a folder on its own (.staging/, not in git). It replaces the old one when
  - it can be read by our reader,
  - it has at least 95% of the foods, and of the values of each nutrient, that it had, and
  - every food that we linked by hand is still there.
Otherwise nothing changes and you read why. The card gets the new checksum and date, so git shows exactly what came in.
"""
import collections
import contextlib
import csv
import datetime as dt
import gzip, html, http.client, io, json, zipfile, re, shutil, sys, time, urllib.error, urllib.parse, urllib.request
import yaml
from . import botanicals, cards, footprint, link, openfoodfacts, season, tables
from .cards import ROOT, SOURCES

STAGING = ROOT/'.staging'
AGENT = {'User-Agent': 'CookbookCatalogueBot/0.1 (generic research client)'}      # no names of people or projects


WAIT = 5                                                         # seconds before trying again


class Trouble(Exception):
    """This source cannot be fetched now. The others still can."""


def get(url, tries=3):
    for n in range(tries):
        wait = WAIT * (n + 1)
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=120).read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise Trouble(f'{url} answers {e.code}. Has it moved? Look at the page of the source and correct its card.')
            asked = e.headers.get('Retry-After', '') if e.headers else ''      # "wait 35 seconds": then we do
            wait = max(wait, min(int(asked), 120)) if asked.isdecimal() else wait
        except (OSError, http.client.HTTPException):                        # no internet, cut off half way
            pass
        time.sleep(wait)
    raise Trouble(f'{url} does not answer. Try again later.')


def address(way):
    """The url on the card, or the first link on a page that fits: some makers give each version a new address"""
    if 'url' in way:
        return way['url']
    page = html.unescape(get(way['page']).decode('utf-8', 'replace'))
    found = re.search(way['find'], page)
    if not found:
        raise Trouble(f'No link like {way["find"]} on {way["page"]}. Look there and correct the card.')
    return found[0]


def packed(data):
    """gzip without a time in it: the same content always gives the same file"""
    return gzip.compress(data, 9, mtime=0)


def content(path):
    data = path.read_bytes()
    return gzip.decompress(data) if path.suffix == '.gz' else data


def sweden(target):
    """Their service gives one food at a time. Slow on purpose; it goes on where it stopped."""
    base = 'https://dataportal.livsmedelsverket.se/livsmedel/api/v1/livsmedel'
    half = target.with_suffix('.half')
    out = json.loads(half.read_text()) if half.exists() else {}
    foods, offset = [], 0
    while True:
        page = json.loads(get(f'{base}?offset={offset}&limit=500&sprak=2'))
        foods += page['livsmedel']
        offset += 500
        if offset >= page['_meta']['totalRecords']:
            break
    for n, f in enumerate(foods):
        code = str(f['nummer'])
        if code in out:
            continue
        values = json.loads(get(f'{base}/{code}/naringsvarden?sprak=2'))
        out[code] = {'name': f['namn'], 'latin': f.get('vetenskapligtNamn'), 'type': f['livsmedelsTyp'], 'values': swedish_values(values)}
        if n % 100 == 0:
            half.write_text(json.dumps(out, ensure_ascii=False))
            print(f'  {n} of {len(foods)}', flush=True)
        time.sleep(.25)
    target.write_bytes(packed(json.dumps(out, ensure_ascii=False, sort_keys=True).encode()))
    half.unlink(missing_ok=True)


def swedish_values(values):
    """Energy is there twice, in kJ and kcal, under one code: so the unit is part of the name"""
    return {x['euroFIRkod'] + (f':{x["enhet"]}' if x['euroFIRkod'] == 'ENERC' else ''): [x['varde'], x['enhet'], x.get('vardetypkod')] for x in values if x.get('varde') is not None}


def germany(target):
    """A zip with one very wide sheet. We keep that sheet, all rows and columns, as csv: it opens in a second instead of ten."""
    import openpyxl
    page = html.unescape(get('https://blsdb.de/download').decode('utf-8', 'replace'))
    found = re.search(r'/assets/uploads/BLS_[^"?]+\.zip', page)
    if not found:
        raise Trouble('No zip on https://blsdb.de/download. Look there and correct germany() in pipeline/fetch.py.')
    box = zipfile.ZipFile(io.BytesIO(get('https://blsdb.de' + found[0])))
    name = next(n for n in box.namelist() if 'Daten' in n and n.endswith('.xlsx'))
    sheet = openpyxl.load_workbook(io.BytesIO(box.read(name)), read_only=True).worksheets[0]
    out = io.StringIO()
    csv.writer(out, lineterminator='\n').writerows(['' if c is None else str(c) for c in row] for row in sheet.iter_rows(values_only=True))
    target.write_bytes(packed(out.getvalue().encode()))


def season_calendar(target):
    page = get('https://agriculture.ec.europa.eu/farming/crops/fruit-and-vegetables/calendar_en').decode('utf-8', 'replace')
    try:
        calendar = season.parse(page)
    except ValueError as e:
        raise Trouble(f'The page of the season calendar looks different: {e}')
    target.write_text(json.dumps(calendar, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')


def wikidata(target):
    from . import wikidata as w
    w.fetch(target)


def dutch_cookbook(target):
    from . import dutchcookbook
    dutchcookbook.fetch(target)


FOOTPRINTS = {'rivm-footprint': footprint.rivm, 'agribalyse': footprint.agribalyse}
STEPS = {'sweden': sweden, 'germany': germany, 'season': season_calendar, 'wikidata': wikidata, 'dutch-cookbook': dutch_cookbook}


@contextlib.contextmanager
def reading_from(parent):
    """For a moment our readers look in this folder, and not in data/sources"""
    readers = tables, footprint, openfoodfacts, botanicals, season
    real = [r.SOURCES for r in readers]
    try:
        for r in readers:
            r.SOURCES = parent
        yield
    finally:
        for r, folder in zip(readers, real):
            r.SOURCES = folder


def in_food_table(source):
    foods = list(tables.READERS[source]())
    weights = {'weights of a piece or a spoon': n for n in [sum(len(f.weighs) for f in foods)] if n}
    return {'foods': len(foods), **weights, **{f'values of {n}': c for n, c in collections.Counter(n for f in foods for n in f.values).items()}}


def in_open_food_facts():
    tree = openfoodfacts.Taxonomy()
    return {'ingredients': len(tree.entries), **{f'ingredients with {what}': sum(bool(e.get(f'{what}:en')) for e in tree.entries.values()) for what in ('allergens', 'vegan', 'vegetarian')}}


def in_botanicals():
    plants = botanicals.read()
    return {'plants': len(plants), 'plants with their part known': sum(any(part != 'not said which part' for part in parts) for parts in plants.values())}


def in_season_calendar():
    calendar = json.loads((season.SOURCES/season.FILE).read_text(encoding='utf-8'))
    ours = next(c for c in calendar.values() if 'Netherlands' in c['countries'])
    return {'words in our climate': sum(len(words) for kind in season.KINDS for words in ours[kind].values())}


def in_flavorgraph(folder):
    names = {r['node_id'] for r in csv.DictReader((folder/'nodes_191120.csv').open(encoding='utf-8')) if r['node_type'] == 'ingredient' and r['name']}
    rows = csv.DictReader((folder/'edges_191120.csv').open(encoding='utf-8'))
    return {'pairs with a score': sum(r['edge_type'] == 'ingr-ingr' and float(r['score'] or 0) > 0 and {r['id_1'], r['id_2']} <= names for r in rows)}


def in_wikidata(folder):
    items = json.loads((folder/'items.json').read_text(encoding='utf-8')).values()
    return {'items': len(items), **{f'items with {what}': sum(bool(x[what]) for x in items) for what in ('en', 'nl', 'description', 'latin', 'ids')}}


def in_dutch_cookbook(folder):
    from . import dutchcookbook
    pages = json.loads(content(folder/dutchcookbook.FILE.name))
    return {'recipes': sum(bool(dutchcookbook.parse(title, text)) for title, (_, text) in pages.items())}


READ = {'open-food-facts': in_open_food_facts, 'efsa-botanicals': in_botanicals, 'eu-season-calendar': in_season_calendar}      # with our own reader
LOOK = {'flavorgraph': in_flavorgraph, 'wikidata': in_wikidata, 'dutch-cookbook': in_dutch_cookbook}


def measure(source, folder):
    """How much do WE get out of the files of a source: {what: how many}. Fails when our reader cannot read them.

    Counting lines is not enough: a file with other column names has as many lines, and gives us nothing.
    """
    with reading_from(folder.parent):
        if source in tables.READERS:
            return in_food_table(source)
        if source in FOOTPRINTS:
            return {'foods': len(list(FOOTPRINTS[source]()))}
        if source in READ:
            return READ[source]()
        if source in LOOK:
            return LOOK[source](folder)
    out = {}
    for f in folder.iterdir():
        if f.name in ('source.yaml', 'README.md'):
            continue
        data = content(f)
        if data.lstrip()[:15].lower().startswith((b'<!doctype', b'<html')):
            raise ValueError(f'{f.name} is a web page')
        out[f'lines in {f.name}'] = data.count(b'\n')
    return out


def sound(source, folder):
    """What is wrong with the new files? Empty = take them. They may not have lost more than 5% of anything."""
    before = measure(source, SOURCES/source)
    try:
        after = measure(source, folder)
    except Exception as e:                                       # any error means: the layout changed, or it is no data at all
        return [f'our reader cannot read it: {type(e).__name__}: {e}']
    out = [f'{after.get(what, 0):,} {what}, the old one has {n:,}' for what, n in before.items() if after.get(what, 0) < .95 * n]
    if source in tables.READERS:
        with reading_from(folder.parent):
            codes = {f.code for f in tables.READERS[source]()}
        lost = sorted({f'{c} ({i})' for i, _, c, _ in link.by_hand(source) if c not in codes})
        if lost:
            out.append(f'{len(lost)} foods that we linked by hand are gone: {", ".join(lost[:10])}')
    return out


def update(source, card, take=True):
    """-> one line that says what happened"""
    ways = card.get('fetch')
    if not isinstance(ways, list):
        return f'by hand: {ways.get("by hand") if isinstance(ways, dict) else "the texts come from tools/fetch_sources.py"}'
    old, new = SOURCES/source, STAGING/source
    shutil.rmtree(new, ignore_errors=True) if not any('step' in w for w in ways) else None
    new.mkdir(parents=True, exist_ok=True)
    for f in old.iterdir():                                      # the reader needs the whole folder
        if f.name != 'source.yaml' and f.name not in {w['file'] for w in ways}:
            shutil.copy2(f, new/f.name)
    changed = []
    for way in ways:
        target = new/way['file']
        if 'step' in way:
            STEPS[way['step']](target)
        else:
            data = get(address(way))
            target.write_bytes(packed(data) if way.get('gzip') else data)
        if not (old/way['file']).exists() or content(target) != content(old/way['file']) or cards.checksum(old/way['file']) != card['files'].get(way['file']):
            changed.append(way['file'])
    if not changed:
        shutil.rmtree(new)
        return 'nothing new'
    wrong = sound(source, new)
    if wrong:
        return f'NEW VERSION NOT TAKEN: {"; ".join(wrong)}. It is in {new.relative_to(ROOT)} for you to look at'
    if not take:
        return f'new version of {", ".join(changed)}. Take it with: python3 -m pipeline fetch {source}'
    path = old/'source.yaml'
    text = path.read_text(encoding='utf-8')
    for name in changed:
        shutil.move(new/name, old/name)
        line = f'  {name}: {cards.checksum(old/name)}'
        text, hits = re.subn(rf'(?m)^  {re.escape(name)}: [0-9a-f]+$', line, text)
        if not hits:
            text = text.rstrip() + '\n' + line + '\n'
    path.write_text(re.sub(r'(?m)^retrieved: .*$', f'retrieved: {dt.date.today()}', text), encoding='utf-8')
    shutil.rmtree(new)
    return f'took over a new version of {", ".join(changed)}. Look at `version:` on its card (now: {card.get("version", "none")}) and at the attribution in data/README.md'


def main(names=(), take=True):
    all_cards = {f.parent.name: yaml.safe_load(f.read_text(encoding='utf-8')) for f in sorted(SOURCES.glob('*/source.yaml'))}
    if unknown := set(names) - set(all_cards):
        sys.exit(f'I do not know {", ".join(sorted(unknown))}. There are: {", ".join(all_cards)}')
    failed = []
    for source in names or all_cards:
        try:
            said = update(source, all_cards[source], take)
        except Trouble as e:
            said = f'FAILED: {e}'
        except Exception as e:                                   # a web page where data should be, a column that is gone
            said = f'FAILED: the answer has another form than before ({type(e).__name__}: {e}). Has the source changed?'
        if said.startswith(('FAILED', 'NEW VERSION NOT')):
            failed.append(source)
        fixed = all_cards[source].get('fixed')
        print(f'{source}: {said}{f". This address is always the same version; look for a newer one at {all_cards[source]["url"]}" if fixed else ""}', flush=True)
    print(result(failed))
    return failed


def result(failed):
    return f'\nNot renewed: {", ".join(failed)}. We keep what we had, so everything still works.' if failed else '\nEvery source was read.'
