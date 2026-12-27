"""The Dutch cookbook of Wikibooks: from the wiki text to recipes in our own form. The words of the recipe stay Dutch and stay the same.

In this book the ingredients are links ([[Kookboek/Ui|ui]] or {{Kb|prei}}), so the writer already tells which ingredient a word is.
"""
import gzip
import json
import re
import shutil
import time
import types
import unicodedata
import urllib.parse

from engine import dutch
from engine.dutch import WORDS
from engine.words import Words
from .cards import ROOT, SOURCES

FILE = SOURCES/'dutch-cookbook/pages.json.gz'
OUT = ROOT/'catalogue/recipes/nl'
ENGLISH = set(dutch.UNITS.values()) | {'to', 'cup', 'measure'}

API = 'https://nl.wikibooks.org/w/api.php?'
AT_ONCE = 50                                             # pages in one question; the most that Wikimedia allows
PAUSE = 5                                                # seconds between two questions


def fetch(target):
    """Every page of the cookbook as it is now: {title: [revision, wiki text]}"""
    from .fetch import get
    pages, more = {}, {}
    while True:
        ask = dict(action='query', generator='allpages', gapprefix='Kookboek/', gapfilterredir='nonredirects', gaplimit=AT_ONCE,
                   prop='revisions', rvprop='content|ids', rvslots='main', format='json', formatversion=2, maxlag=5, **more)
        answer = json.loads(get(API + urllib.parse.urlencode(ask)))
        for p in answer.get('query', {}).get('pages', []):
            if p.get('revisions'):
                pages[p['title']] = [p['revisions'][0]['revid'], p['revisions'][0]['slots']['main']['content']]
        if 'continue' not in answer:
            break
        more = answer['continue']
        time.sleep(PAUSE)
    text = json.dumps(dict(sorted(pages.items())), ensure_ascii=False, indent=0)
    target.write_bytes(gzip.compress(text.encode('utf-8'), mtime=0))


# ---- reading the wiki text
LINK = re.compile(r'\{\{\s*Kb\s*\|([^{}]*)\}\}|\[\[([^\[\]]*)\]\]', re.I)
FOOD = r'ingredi|wat heb je nodig|^benodigdheden|^optione|^voor (?:de|het)\b'
TOOLS = r'gereedschap|overige benodigdheden|materiaal|keukengerei'
STEP = r'bereid|werkwijze|^recept|^bakken|^koken|voorbereiding|^serveren|^oven|maken$|^afwerking'


NO_FOOD = re.compile(r'(?i)^(?:\W|\d|een|grote|kleine|diepe?|scherpe?|en|of)*\s*(?:spatel|koekenpan|oven|kom|maatbeker|bakpapier|koksmes|vergiet|garde|(?:staaf|hand)?mixer|aluminiumfolie|(?:kook|braad|steel|hapjes|wok)?pan|mes(?:je)?|keukenmachine|weegschaal|bord|knoflookpers|(?:spring|taart|cake|bak)vorm|rietjes|snijplank|bakplaat|ovenschaal|rasp|zeef|lepel|vork|keukenpapier|aardappelstamper|wafelijzer|blender|satéprikkers|schaal|deegroller|theedoek)\b(?! )')


def link(m):
    """-> (the page it points to, the words that are shown), or None for a picture or a category"""
    if m[1] is not None:
        parts = [p.strip() for p in m[1].split('|')]
        page = next((p[2:].strip() for p in parts if p.startswith('p=')), None)
        shown = next((p for p in parts if '=' not in p), page or '')
        return page or shown, shown
    page, _, shown = m[2].partition('|')
    if re.match(r'(?i)\s*:?(?:bestand|afbeelding|file|image|categorie|category)\s*:', page):
        return None
    name = page.strip().removeprefix('Kookboek/').split('#')[0].strip('/ ')
    return name, shown.strip() or name


def plain(text):
    """Without the marks of the wiki. The words stay."""
    text = LINK.sub(lambda m: (link(m) or ('', ''))[1], text)
    text = re.sub(r'(?s)<ref[^>]*/>|<ref.*?</ref>|<!--.*?-->|<gallery.*?</gallery>', '', text)
    text = re.sub(r'\{\{[^{}]*\}\}|<[^>]+>|\'{2,}|\[https?://\S+ ?|(?<=\w)\]', '', text)
    return re.sub(r'\s+', ' ', text.replace('&nbsp;', ' ').replace('|', ' ')).strip(' ;:')


def sections(text):
    """[(kind, heading, its lines)]. kind: food, step or other. A small heading keeps the kind of the big one above it."""
    out, kinds, kind = [('other', '', [])], {}, 'other'
    for line in text.split('\n'):
        m = re.match(r'^(=+)\s*(.*?)\s*=+\s*$', line)
        if not m:
            out[-1][2].append(line)
            continue
        depth, title = len(m[1]), plain(m[2])
        above = next((kinds[d] for d in range(depth - 1, 0, -1) if d in kinds), 'other')
        low = title.lower()
        kind = 'other' if re.search(TOOLS, low) else 'food' if re.search(FOOD, low) and above != 'step' else 'step' if re.search(STEP, low) else above
        kinds = {d: k for d, k in kinds.items() if d < depth} | {depth: kind}
        out.append((kind, title, []))
    return out


def parse(title, text):
    """-> a recipe, or None when it is an article about something else"""
    box = dict(re.findall(r'(?m)^\s*\|\s*(\w+)\s*=[ \t]*(.*?)[ \t]*$', (re.search(r'(?s)\{\{Infobox recept(.*?)\n\}\}', text) or [''])[0]))
    foods, steps, intro = [], [], ''
    for kind, heading, lines in sections(text):
        marked = [(re.match(r'^\s*[*#:]+', x), x) for x in lines]
        if kind == 'food':
            foods += [(plain(x[m.end():]), [l for one in LINK.finditer(x) if (l := link(one))]) for m, x in marked if m and plain(x[m.end():]) and not NO_FOOD.match(plain(x[m.end():]))]
        elif kind == 'step':
            some = [plain(x[m.end():] if m else x) for m, x in marked if plain(x) and not re.match(r'^\s*(?:\{\||\|)', x)]
            steps += [(heading, s) for s in some if len(s) > 3]
        elif not intro:
            intro = next((plain(x) for m, x in marked if not m and "'''" in x and len(plain(x)) > 30), '')
    name = title.removeprefix('Kookboek/')
    if len(foods) < 2 or not steps or '/' in name:
        return None
    category = next((c for c in [box.get('Categorie', '').lower(), *(c.lower() for c in re.findall(r'\[\[Categorie:([^|\]]+)', text))] if c in WORDS['categories']), None)
    named = re.findall(r'(?:Categorie:|Kookboek/)(\w+) keuken', text)
    cuisines = list(dict.fromkeys(WORDS['cuisines'][c.lower()] for c in named if c.lower() in WORDS['cuisines']))
    return dict(title=re.sub(r' \(recept\)$', '', name), foods=foods, steps=steps, intro=intro, servings=plain(box.get('Porties', '')), time=dutch.time(plain(box.get('Tijd', ''))),
                category=WORDS['categories'].get(category, 'Main course recipes'), cuisines=cuisines or (['dutch'] if 'tamppot' in name else []))


def convert(log=None):
    """The wiki text -> catalogue/recipes/nl/<name>.md and its index. The same input always gives the same files."""
    pages = json.loads(gzip.decompress(FILE.read_bytes()))
    if OUT.exists():
        shutil.rmtree(OUT)                                                       # only files that this function made
    OUT.mkdir(parents=True)
    index = []
    for title, (revision, text) in pages.items():
        r = parse(title, text)
        if not r:
            continue
        name = slug(r['title'])
        url = 'https://nl.wikibooks.org/wiki/' + urllib.parse.quote(title.replace(' ', '_'))
        quality = 'A' if r['servings'] and len(r['steps']) >= 2 else 'B'
        head = dict(title=r['title'], language='nl', source=url, revision=revision, license='CC BY-SA 4.0', cuisines=r['cuisines'], category=r['category'], servings=r['servings'], time=r['time'], quality=quality)
        body = ['---', *(f'{k}: {json.dumps(v, ensure_ascii=False)}' for k, v in head.items() if v), '---', '', f"# {r['title']}", '']
        body += [r['intro'], ''] if r['intro'] else []
        body += ['## Ingredients', '', *(f'- {f}' for f, _ in r['foods']), '', '## Procedure', '']
        seen = ''
        for heading, step in r['steps']:
            if heading != seen and not re.search(r'(?i)^bereiding', heading):
                body += ['', f'### {heading}', '']
            seen = heading
            body.append(f'1. {step}')
        (OUT/f'{name}.md').write_text('\n'.join(body) + '\n', encoding='utf-8')
        index.append({**{k: head[k] for k in ('title', 'source', 'language', 'cuisines', 'category', 'servings', 'time', 'quality')}, 'file': f'recipes/nl/{name}.md', 'ingredients': [f for f, _ in r['foods']], 'links': [l for _, l in r['foods']]})
    (OUT/'index.jsonl').write_text(''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in index), encoding='utf-8')
    return len(index)


def slug(text):
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', text).strip('-') or 'x'


# ---- which ingredient is it?
class Reader:
    """One line of a Dutch recipe -> ([ingredients], sure / unsure / unknown). A link of the writer counts most."""

    def __init__(self, alias, names):
        self.words = Words(types.SimpleNamespace(aliases=alias, names=names))
        self.known = lambda name: self.words.find(name.lower().split(' (')[0]) if name else None

    def line(self, text, links=()):
        found = []
        for page, shown in links:
            if hit := self.known(shown) or self.known(page):                     # "wittewijnazijn" on the page Azijn: the word itself says more
                found.append(hit)
        found = list(dict.fromkeys(found))
        said = re.sub(r'\([^)]*\)', ' ', dutch.amount(text)).split(',')[0]
        if found:
            return found, 'sure' if len(found) == 1 or re.search(r'\b(?:of|en)\b|/', said) else 'unsure'
        parts = [self.one(p) for p in re.split(r'\bof\b|/| en ', said) if re.search(r'[a-z]{2}', p)]
        hits = list(dict.fromkeys(i for i, _ in parts if i))
        return hits, 'unknown' if not hits else 'sure' if all(sure for _, sure in parts) else 'unsure'

    def one(self, text):
        """The longest known name in it. Sure when only small words are left: "2 verse tomaten, in blokjes"."""
        w = [x for x in re.findall(r"[a-zà-ÿ'-]+", text.lower())]
        for size in range(min(4, len(w)), 0, -1):
            for at in range(len(w) - size, -1, -1):
                name = ' '.join(w[at:at + size])
                hit = None if name in dutch.SMALL or name in dutch.UNITS else self.known(name)
                if hit:
                    left = [x for x in w[:at] + w[at + size:] if x not in dutch.SMALL and x not in dutch.UNITS and x not in ENGLISH]
                    return hit, not left
        return None, False
