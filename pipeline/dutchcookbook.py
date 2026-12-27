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
from engine.matching import key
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


NO_FOOD = re.compile(r'(?i)^(?:\W|\d|een|grote|kleine|diepe?|scherpe?|en|of)*\s*(?:spatel|koekenpan|oven|kom|maatbeker|bakpapier|koksmes|vergiet|garde|(?:staaf|hand)?mixer|aluminiumfolie|(?:kook|braad|steel|hapjes|wok)?pan|mes(?:je)?|keukenmachine|weegschaal|bord|knoflookpers|(?:spring|taart|cake|bak)vorm|rietjes|snijplank|bakplaat|ovenschaal|rasp|zeef|lepel|vork|keukenpapier|aardappelstamper|wafelijzer|blender|satéprikkers|schaal|deegroller|theedoek)\b(?! )|^\W*(?:een )?pan om\b')
NO_RECIPE = {'Categorieën', 'Griekse keuken', 'Inmaken'}                          # articles with lists in them
JUNK = re.compile(r'(?i)^\W*(?:ordermethod|category|mode|namespace|count)\s*=|^\s*(?:\{\||\||!|\{\{|\}\})|^\W*[a-z]{2}:[A-Z]|^\W*\[?\[?(?:bestand|image|file|afbeelding):')
RAW_EGG = re.compile(r'(?i)\brauwe? (?:ei|eieren|eiwit|eigeel)\b')
DRINKS = {'Beverage recipes', 'Cocktail recipes'}
AND = re.compile(r'(?:,\s*(?:en\s+)?|\s+en\s+)(?=\d+\s*[a-z\[{])')               # "50 g bloem, 50 g boter en 4 dl melk" is three lines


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


def apart(line):
    """One line with several amounts -> one line for each"""
    m = re.match(r'^\s*[*#:]+\s*', line)
    return [m[0] + part for part in AND.split(line[m.end():])] if m and '(' not in line and re.match(r'\d', line[m.end():]) else [line]


def marked(line):
    """'* [[Ui]]' -> ('*', '[[Ui]]'): the mark of a list, and the rest"""
    m = re.match(r'^\s*[*#:]+', line)
    return (m[0], line[m.end():]) if m else ('', line)


def read_foods(lines):
    """[(the words, the links in them)]. Only lines of a list, and no spoons and pans."""
    out = []
    for line in (part for whole in lines for part in apart(whole)):
        mark, rest = marked(line)
        words = plain(rest)
        if mark and words and not NO_FOOD.match(words):
            out.append((words, [found for m in LINK.finditer(line) if (found := link(m))]))
    return out


def read_steps(lines):
    steps = [plain(marked(line)[1]) for line in lines if plain(line) and not JUNK.match(line)]
    return [s for s in steps if len(s) > 3]


def read_warnings(heading, lines):
    """What the writer warns for: all of a part with that name, and every line about raw egg"""
    whole = re.match(r'(?i)waarschuwing', heading)
    return [plain(marked(line)[1]) for line in lines if plain(line) and (whole or RAW_EGG.search(line))]


def read_intro(lines):
    """The first real sentence with the name in bold"""
    return next((plain(line) for line in lines if not marked(line)[0] and "'''" in line and len(plain(line)) > 30), '')


def read_box(text):
    """The info box at the top: {'Tijd': '30 minuten', 'Porties': '4 personen'}"""
    box = re.search(r'(?s)\{\{Infobox recept(.*?)\n\}\}', text)
    return dict(re.findall(r'(?m)^\s*\|\s*(\w+)\s*=[ \t]*(.*?)[ \t]*$', box[0] if box else ''))


def read_category(box, text):
    """Their category as the English cookbook calls it. The box first, then the categories at the end of the page."""
    said = [box.get('Categorie', ''), *re.findall(r'\[\[Categorie:([^|\]]+)', text)]
    return next((WORDS['categories'][c.lower()] for c in said if c.lower() in WORDS['categories']), 'Main course recipes')


def read_cuisines(name, text):
    named = [c.lower() for c in re.findall(r'(?:Categorie:|Kookboek/)(\w+) keuken', text)]
    return list(dict.fromkeys(WORDS['cuisines'][c] for c in named if c in WORDS['cuisines'])) or (['dutch'] if 'tamppot' in name else [])


def read_servings(box, text):
    in_text = re.search(r'(?i)\bvoor (\d+(?: (?:à|a|tot) \d+)? personen)', text)
    return plain(box.get('Porties', '')) or (in_text[1] if in_text else '')


def parse(title, text):
    """-> a recipe, or None when it is an article about something else"""
    name, box = title.removeprefix('Kookboek/'), read_box(text)
    foods, steps, intro, warnings = [], [], '', []
    for kind, heading, lines in sections(text):
        if kind == 'food':
            foods += read_foods(lines)
        elif kind == 'step':
            steps += [(heading, s) for s in read_steps(lines)]
        else:
            warnings += read_warnings(heading, lines)
            intro = intro or read_intro(lines)
    if len(foods) < 2 or not steps or '/' in name or name in NO_RECIPE:
        return None
    return dict(title=re.sub(r' \(recept\)$', '', name), foods=foods, steps=steps, intro=intro, warnings=list(dict.fromkeys(warnings)), servings=read_servings(box, text),
                time=dutch.time(plain(box.get('Tijd', ''))), category=read_category(box, text), cuisines=read_cuisines(name, text))


def convert(log=None, out=OUT):
    """The wiki text -> catalogue/recipes/nl/<name>.md and its index. The same input always gives the same files."""
    pages = json.loads(gzip.decompress(FILE.read_bytes()))
    if out.exists():
        shutil.rmtree(out)                                                       # only files that this function made
    out.mkdir(parents=True)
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
        body += ['', '## Warnings', '', *(f'- {w}' for w in r['warnings'])] if r['warnings'] else []
        (out/f'{name}.md').write_text('\n'.join(body) + '\n', encoding='utf-8')
        index.append({**{k: head[k] for k in ('title', 'source', 'language', 'cuisines', 'category', 'servings', 'time', 'quality')}, 'file': f'recipes/nl/{name}.md', 'ingredients': [f for f, _ in r['foods']], 'links': [l for _, l in r['foods']]})
    (out/'index.jsonl').write_text(''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in index), encoding='utf-8')
    return len(index)


def slug(text):
    text = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', text).strip('-') or 'x'


# ---- which ingredient is it?
OR = re.compile(r'\ben/of\b|\bof\b|/| en ')


class Reader:
    """One line of a Dutch recipe -> ([ingredients], sure / unsure / unknown). A link of the writer counts most."""

    def __init__(self, alias, names):
        self.words = Words(types.SimpleNamespace(aliases=alias, names=names))
        self.known = lambda name: self.words.find(name.lower().split(' (')[0]) if name else None

    def line(self, text, links=(), drink=False):
        """drink: then "ijs" is ice and not ice cream"""
        found, how = self._line(text, links)
        if drink and 'ice-cream' in found and not re.search(r'(?i)roomijs|vanille', text):
            found = ['ice' if i == 'ice-cream' else i for i in found]
        if found == ['ground-beef'] and not re.search(r'(?i)rund|biefstuk', text):          # plain "gehakt" is often half pork
            found = ['ground-beef', 'mixed-minced-meat']
        return found, how

    def _line(self, text, links):
        found = []
        for page, shown in links:
            if hit := self.known(shown) or self.known(page):                     # "wittewijnazijn" on the page Azijn: the word itself says more
                found.append(hit)
        found = list(dict.fromkeys(found))
        whole = re.sub(r'\([^)]*\)', ' ', dutch.amount(text))
        said, *more = whole.split(',')
        if len(found) == 1:
            better, phrase = self.phrase(whole.replace(',', ' '))
            if better and better != found[0] and ' ' in phrase and any(shown.lower() in phrase for _, shown in links if len(shown) > 3):
                found = [better]                                                 # the link says salmon, the words say smoked salmon
            others = [i for part in more for piece in OR.split(part) for i, sure in [self.one(piece)] if i and sure and i != found[0]]
            if others:
                return list(dict.fromkeys(found + others)), 'unsure'             # "scampi, garnalen, mosselen"
        if found:
            return found, 'sure' if len(found) == 1 or re.search(r'\b(?:of|en)\b|/', said) else 'unsure'
        parts = [self.one(p) for p in OR.split(said) if re.search(r'[a-z]{2}', p)]
        hits = list(dict.fromkeys(i for i, _ in parts if i))
        if not hits:                                                             # "alcohol van 94%, of brandewijn"
            parts = [(i, False) for part in more for i, sure in map(self.one, OR.split(part)) if i and sure]
            hits = list(dict.fromkeys(i for i, _ in parts))
        return hits, 'unknown' if not hits else 'sure' if all(sure for _, sure in parts) else 'unsure'

    def phrase(self, text):
        """-> (ingredient, its words) for the longest known name of two words or more"""
        w = re.findall(r"[a-zà-ÿ'-]+", text.lower())
        for size in range(min(4, len(w)), 1, -1):
            for at in range(len(w) - size, -1, -1):
                name = ' '.join(w[at:at + size])
                if w[at] not in dutch.SMALL and w[at] not in dutch.UNITS and w[at + size - 1] not in dutch.SMALL and (hit := self.words._known(key(name))):
                    return hit, name
        return None, ''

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
