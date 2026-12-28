#!/usr/bin/env python3
"""Step 1 of a picture for every dish: collect a few real photos of it. No AI.

    python3 art/dish_photos.py FOLDER 10          10 dishes, a fixed random choice (100 has the same first 10)
    python3 art/dish_photos.py FOLDER 11-20       number 11 to 20 of that same order
    python3 art/dish_photos.py FOLDER own 100     100 dishes that have a photo on their own page, in that same order. Quick: no search
    python3 art/dish_photos.py FOLDER name ...    these recipes, by their id: p/pupusas nl/borsjtsj

First the photos on the recipe's own page on Wikibooks, then the main photo of its page on Wikipedia, the Commons category
with its name, and a search on Wikimedia Commons. Each dish gets a folder with its photos and `dish.json`,
which says where each photo is from, who made it and its licence. The photos are only to look at: they stay out of git and out of the app.
A dish that has its photos is skipped, so you can stop and go on. A dish without photos is tried again when the search was too busy."""
import json, random, re, sqlite3, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MOST, WIDE, SMALLEST = 5, 960, 300                               # photos per dish; pixels: how wide we ask, and the least it must be
PAUSE = 6.5                                                      # seconds between two questions: who gives no contact address may ask 10 a minute (mediawiki.org, Wikimedia APIs/Rate limits)
AGENT = {'User-Agent': 'CookbookCatalogueBot/0.1 (generic research client)'}
NOT_A_DISH = ('Spice mix recipes', 'Beverage recipes')           # later: these need another kind of picture


class Busy(Exception):
    """The wiki gave an error in place of an answer"""


last = {}                                                        # host -> when we last asked it something


def get(url, tries=4):
    host = urllib.parse.urlsplit(url).netloc
    kind, pause = ('photos', 2) if host.startswith('upload.') else ('questions', PAUSE)
    for n in range(tries):
        time.sleep(max(0, last.get(kind, 0) + pause - time.time()))
        last[kind] = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=AGENT), timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503) or n == tries - 1:
                raise
            time.sleep(int(e.headers.get('Retry-After') or 0) or 5 * 2 ** n)
        except (urllib.error.URLError, TimeoutError):
            if n == tries - 1:
                raise
            time.sleep(5 * 2 ** n)


def ask(host, **what):
    """The photos of one question to a wiki -> [{title, url, page, maker, licence}], in the order of the wiki"""
    q = dict(action='query', format='json', prop='imageinfo', iiprop='url|size|mime|extmetadata', iiurlwidth=WIDE, iiextmetadatafilter='Artist|LicenseShortName', **what)
    for wait in (5, None):
        answer = json.loads(get(f'https://{host}/w/api.php?{urllib.parse.urlencode(q)}'))
        if 'error' not in answer:
            break
        if wait is None or 'busy' not in answer['error'].get('code', ''):
            raise Busy(f'{host}: {answer["error"].get("info", "")[:120]}')        # never the same as "no photos"
        time.sleep(wait)
    pages = answer.get('query', {}).get('pages', {}).values()
    out = []
    for p in sorted(pages, key=lambda p: p.get('index', 0)):
        i = (p.get('imageinfo') or [{}])[0]
        if i.get('mime') != 'image/jpeg' or min(i['width'], i['height']) < SMALLEST:
            continue
        about = {k: re.sub(r'<[^>]+>', '', str(v.get('value', ''))).strip()[:200] for k, v in i.get('extmetadata', {}).items()}
        out.append({'title': p['title'].split(':', 1)[1], 'url': i.get('thumburl') or i['url'], 'page': i['descriptionurl'],
                    'maker': about.get('Artist', ''), 'licence': about.get('LicenseShortName', '')})
    return out


def photos(title, source_url):
    page = urllib.parse.unquote(source_url.split('/wiki/')[1]).split('#')[0].replace('_', ' ')
    host = urllib.parse.urlsplit(source_url).netloc
    own = [{**x, 'found': 'on the page of the recipe'} for x in ask(host, generator='images', titles=page, gimlimit=50, redirects=1)]
    names = [re.sub(r'\s+', ' ', x).strip(' "') for x in re.split(r'[()]', title)]                   # "Aloo Gobi" out of "Potato Curry (Aloo Gobi)"
    names = [x for x in names if len(x) > 2]
    other = []
    for x in names:                                                                                   # people sorted these by hand
        for c in (x.capitalize(), x):
            other += [{**y, 'found': f'in {c} on Commons'} for y in ask('commons.wikimedia.org', generator='categorymembers', gcmtitle=f'Category:{c}', gcmtype='file', gcmlimit=8)]
    for x in names:
        q = dict(action='query', format='json', prop='pageimages', piprop='name', titles=x[0].upper() + x[1:].lower(), redirects=1)
        for p in json.loads(get(f'https://{host[:2]}.wikipedia.org/w/api.php?{urllib.parse.urlencode(q)}')).get('query', {}).get('pages', {}).values():
            if 'pageimage' in p:
                other = [{**y, 'found': f'main photo of {p["title"]} on Wikipedia'} for y in ask('commons.wikimedia.org', titles=f'File:{p["pageimage"]}')] + other
    searched = 'not needed'
    if len(own) + len(other) < MOST:
        try:
            other += [{**x, 'found': 'searched on Commons'} for x in ask('commons.wikimedia.org', generator='search', gsrsearch=f'{names[0]} filetype:bitmap', gsrnamespace=6, gsrlimit=10)]
            searched = 'yes'
        except Busy:
            searched = 'busy, try again'
    seen, out = set(), []
    for x in own + other:
        if x['title'] not in seen:
            seen.add(x['title'])
            out.append(x)
    return out[:MOST], searched


def recipes(db, names, first, last):
    """The same random order each time, so 100 dishes begin with the 10 of the trial"""
    rows = {r[0]: r for r in db.execute(f"SELECT id, title, category, language, source_url, file FROM recipe WHERE source_url LIKE '%wikibooks.org/wiki/%'")}
    if names:
        if strange := [x for x in names if x not in rows]:
            sys.exit(f'no such recipe: {", ".join(strange)}')
        return [rows[x] for x in names]
    good = sorted(x for x, r in rows.items() if r[2] not in NOT_A_DISH)
    random.Random(7).shuffle(good)
    return [rows[x] for x in good[first - 1:last]]


def with_own_photo(rows, n):
    """The first n recipes with a main photo on their own page, and that photo -> [(recipe, photo)]. 50 pages in one question, so it is few questions"""
    out = []
    for k in range(0, len(rows), 100):
        if len(out) >= n:
            break
        for lang in ('en', 'nl'):
            some, host = [r for r in rows[k:k + 100] if urllib.parse.urlsplit(r[4]).netloc.startswith(lang + '.')], f'{lang}.wikibooks.org'
            for m in range(0, len(some), 50):
                page = {urllib.parse.unquote(r[4].split('/wiki/')[1]).split('#')[0].replace('_', ' '): r for r in some[m:m + 50]}
                q = dict(action='query', format='json', prop='pageimages', piprop='name', pilimit=50, titles='|'.join(page))
                answer = json.loads(get(f'https://{host}/w/api.php?{urllib.parse.urlencode(q)}'))
                photo = {p['title']: p['pageimage'].replace('_', ' ') for p in answer.get('query', {}).get('pages', {}).values() if p.get('pageimage', '').lower().endswith(('.jpg', '.jpeg'))}
                known = {x['title']: x for x in ask(host, titles='|'.join(f'File:{x}' for x in sorted(set(photo.values()))))} if photo else {}
                out += [(page[t], {**known[x], 'found': 'on the page of the recipe'}) for t, x in photo.items() if t in page and x in known]
        print(f'{len(out)} with a photo in the first {k + 100} recipes', flush=True)
    place = {r[0]: i for i, r in enumerate(rows)}
    return sorted(out, key=lambda x: place[x[0][0]])[:n]


def main(folder, *what):
    span = re.fullmatch(r'(?:(\d+)-)?(\d+)', what[0]) if len(what) == 1 else None
    db, late, ran = sqlite3.connect(f'file:{ROOT/"data/knowledge.db"}?mode=ro', uri=True), [], []
    own = what[0] == 'own' and int(what[1])
    ready = {r: photo for r, photo in with_own_photo(recipes(db, (), 1, 10 ** 6), own)} if own else {}
    some = list(ready) if own else recipes(db, () if span else what, int(span[1] or 1) if span else 0, int(span[2]) if span else 0)
    for id, title, category, language, url, file in some:
        to = Path(folder)/id.replace('/', '--')
        if (to/'dish.json').exists():
            had = json.loads((to/'dish.json').read_text(encoding='utf-8'))
            if had['photos'] or had['search'] != 'busy, try again':
                continue
        to.mkdir(parents=True, exist_ok=True)
        kept = []
        try:
            found, searched = ([ready[(id, title, category, language, url, file)]], 'not needed') if own else photos(title, url)
        except (Busy, urllib.error.URLError, TimeoutError) as e:
            late.append(id)                                      # no dish.json, so the next run tries it again
            print(f'{id}: later, {e}', flush=True)
            if late[-3:] == ran[-2:] + [id] and len(late) > 2:
                sys.exit('Three in a row: the wiki is too busy. Run this again later, it goes on from here.')
            ran.append(id)
            continue
        ran.append(id)
        for x in found:
            try:
                data = get(x['url'])
            except (urllib.error.URLError, TimeoutError) as e:
                print(f'  {id}: {x["title"]}: {e}')
                continue
            x['file'] = f'photo-{len(kept) + 1}.jpg'
            (to/x['file']).write_bytes(data)
            kept.append(x)
        half = to/'dish.part'
        half.write_text(json.dumps({'id': id, 'title': title, 'category': category, 'language': language, 'recipe': f'catalogue/{file}', 'search': searched, 'photos': kept}, indent=1, ensure_ascii=False), encoding='utf-8')
        half.replace(to/'dish.json')                             # only when all of it is there
        print(f'{id}: {len(kept)} photos, {sum(x["found"].startswith("on") for x in kept)} from its own page. Search: {searched}', flush=True)


if __name__ == '__main__':
    main(*sys.argv[1:]) if len(sys.argv) > 2 else print(__doc__)
