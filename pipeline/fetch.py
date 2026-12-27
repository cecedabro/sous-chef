"""Look at the makers for a new version of a dataset, and take it over only when it is sound.

A new file first goes to a folder on its own (.staging/, not in git). It replaces the old one when
  - it can be read by our reader,
  - it has at least 95% of the foods it had, and
  - every food that we linked by hand is still there.
Otherwise nothing changes and you read why. The card gets the new checksum and date, so git shows exactly what came in.
"""
import datetime as dt
import gzip, html, json, re, shutil, sys, time, urllib.error, urllib.parse, urllib.request
import yaml
from . import cards, link, tables
from .cards import ROOT, SOURCES

STAGING = ROOT/'.staging'
AGENT = {'User-Agent': 'CookbookCatalogueBot/0.1 (generic research client)'}      # no names of people or projects


def get(url, tries=4):
    for n in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=120).read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise SystemExit(f'{url} answers {e.code}. Has it moved? Look at the page of the source and correct its card.')
        except (urllib.error.URLError, TimeoutError):
            pass
        time.sleep(10 * (n + 1))
    raise SystemExit(f'{url} does not answer. Try again later.')


def address(way):
    """The url on the card, or the first link on a page that fits: some makers give each version a new address"""
    if 'url' in way:
        return way['url']
    page = html.unescape(get(way['page']).decode('utf-8', 'replace'))
    found = re.search(way['find'], page)
    if not found:
        raise SystemExit(f'No link like {way["find"]} on {way["page"]}. Look there and correct the card.')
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


def wikidata(target):
    from . import wikidata as w
    w.fetch(target)


STEPS = {'sweden': sweden, 'wikidata': wikidata}


def sound(source, folder):
    """What is wrong with the new files of a food table? Empty = take it."""
    if source not in tables.READERS:
        return []
    before = {f.code for f in tables.READERS[source]()}
    real, tables.SOURCES = tables.SOURCES, folder.parent
    try:
        after = {f.code for f in tables.READERS[source]()}
    except Exception as e:                                       # any error means: the layout changed
        return [f'our reader cannot read it: {type(e).__name__}: {e}']
    finally:
        tables.SOURCES = real
    out = []
    if len(after) < .95 * len(before):
        out.append(f'it has {len(after)} foods, the old one {len(before)}')
    lost = sorted({f'{c} ({i})' for i, _, c, _ in link.by_hand(source)} - {f'{c} ({i})' for i, _, c, _ in link.by_hand(source) if c in after})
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
        if not (old/way['file']).exists() or content(target) != content(old/way['file']):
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
    return f'took over a new version of {", ".join(changed)}'


def main(names=(), take=True):
    all_cards = {f.parent.name: yaml.safe_load(f.read_text(encoding='utf-8')) for f in sorted(SOURCES.glob('*/source.yaml'))}
    if unknown := set(names) - set(all_cards):
        sys.exit(f'I do not know {", ".join(sorted(unknown))}. There are: {", ".join(all_cards)}')
    for source in names or all_cards:
        print(f'{source}: {update(source, all_cards[source], take)}', flush=True)
