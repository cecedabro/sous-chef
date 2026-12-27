"""The encyclopedia: ingredients, mixes, cuisines, methods, wild plants and the articles."""
import collections
import datetime as dt
import random
import re

from fastapi import HTTPException, Request

from engine.dossier import dossier
from engine.ingredient_page import first_part
from engine.matching import key
from .. import goals
from ..context import ROOT
from ..tonight import LESSONS

KINDS = {'ingredients': 'Ingredients', 'mixes': 'Spice mixes', 'cuisines': 'Cuisines', 'methods': 'Methods', 'wild': 'Wild plants', 'articles': 'Articles'}
HEAT = {'dry': 'dry heat', 'wet': 'wet heat', 'none': 'no heat'}
FOLDERS = {'techniques': 'Techniques', 'guides': 'Guides', 'equipment': 'Tools', 'cuisines': 'Cuisines', 'dishes': 'Dishes'}
SHOWN = 96
MAY_READ = ('catalogue', 'docs', 'data/sources', 'encyclopedia', 'knowledge', 'safety')
FACE = {'vegetable': 'tomato', 'fruit': 'lemon', 'herb': 'basil', 'spice': 'star-anise', 'meat': 'beef-steak', 'fish': 'salmon', 'dairy and egg': 'cheese', 'grain, pasta and bread': 'bread',
        'plant protein and pulse': 'chickpea', 'nut and seed': 'walnut', 'oil and fat': 'olive-oil', 'sauce and condiment': 'soy-sauce', 'stock and soup': 'chicken-stock', 'baking and sweet': 'honey',
        'drink and liquid': 'red-wine', 'wild plant': 'dandelion'}


METHOD_ARTICLE = {x: f'catalogue/techniques/{f}.md' for x, f in {'bake': 'baking', 'boil': 'boiling', 'fry': 'frying', 'steam': 'steaming', 'simmer': 'simmering', 'grill': 'grilling', 'knead': 'bread-making', 'mix': 'mixing',
                  'marinate': 'marination-wikipedia', 'caramelise': 'caramelization', 'reduce': 'reduction-cooking-wikipedia', 'cut': 'knife-skills', 'melt': 'melting-chocolate'}.items()}


def body_of(text):
    """An article without the lines about its source and its own title"""
    return re.sub(r'(?m)^# .+$', '', re.sub(r'^---\n.*?\n---\n', '', text, flags=re.S), count=1)


def season_of(day):
    """The season in the Netherlands, by whole months, as the weather service counts them"""
    return ('winter', 'spring', 'summer', 'autumn')[day.month % 12 // 3]


def read_articles():
    """[(path, title, folder)] of the open cookbook in this repo"""
    out = []
    for folder, name in FOLDERS.items():
        for f in sorted((ROOT/'catalogue'/folder).glob('*.md')):
            title = re.search(r'^title: "?(.+?)"?$', f.read_text(encoding='utf-8')[:400], re.M)
            out.append((f'catalogue/{folder}/{f.name}', title[1] if title else f.stem.replace('-', ' '), name))
    return out


def add(app, c):
    k, book = c.k, c.book
    articles = read_articles()
    names_of = collections.defaultdict(list)                               # ingredient -> all its names
    for (name, _), i in k.aliases.items():
        names_of[i].append(name)
    famous = [i for i in k.names if len(k.used_in.get(i, ())) >= 15 and k.identity(i) and k.guides(i)]

    def find(kind, words, group):
        """-> [(id, title, line below, ingredient for the picture or None)]"""
        fits = lambda *texts: not words or any(words in key(t) for t in texts)
        if kind in ('ingredients', 'wild'):
            some = [i for i in k.names if (not group or k.group[i] == group) and (kind != 'wild' or i in book.wild) and (not words or any(words in n for n in names_of[i]))]
            exact = lambda i: words and words not in (key(k.names[i]), key(k.dutch[i]))
            some.sort(key=lambda i: (exact(i), -len(k.used_in.get(i, ())), k.names[i]))
            return [(i, k.names[i], k.dutch[i], i) for i in some]
        if kind == 'mixes':
            some = [(i, m) for i, m in c.mixes.items() if fits(m.title, *(k.names[x] for x in m.items))]
            return [(i, m.title, ', '.join(k.names[x] for x in list(m.items)[:5]), next(iter(m.items), None)) for i, m in sorted(some, key=lambda x: x[1].title.lower())]
        if kind == 'cuisines':
            return [(x, x.title(), f'{len(rs)} recipes', next((i for _, i, _ in book.signature(x)[:1]), None)) for x, rs in sorted(k.cuisines.items()) if fits(x)]
        if kind == 'methods':
            return [(m, m, HEAT[x['heat']], None) for m, x in sorted(c.methods.all.items()) if fits(m, *x['words'])]
        return [(path, title, folder, None) for path, title, folder in articles if fits(title)]

    @app.get('/learn')
    def learn(request: Request, q: str = '', kind: str = '', group: str = '', page: int = 1):
        words, group = key(q[:80]), group if group in FACE else ''
        if not (words or kind or group):
            today = random.Random(dt.date.today().toordinal())
            told = [i for i in famous if (x := k.identity(i)) and x.description]                # the card needs something to say
            return c.show(request, 'learn', q='', groups=FACE, group_size=collections.Counter(k.group.values()), kinds=KINDS, today=today.choice(told) if told else None,
                          sizes={'ingredients': len(k.names), 'mixes': len(c.mixes), 'cuisines': len(k.cuisines), 'methods': len(c.methods.all), 'wild': len(book.wild), 'articles': len(articles)})
        found = {x: find(x, words, group if x == 'ingredients' else '') for x in KINDS} if words else {}
        if kind not in KINDS:
            kind = next((x for x in KINDS if found.get(x)), 'ingredients')
        rows = found[kind] if words else find(kind, words, group)
        shown = SHOWN * max(1, min(page, 30))
        return c.show(request, 'list', q=q[:80], kind=kind, kinds=KINDS, group=group, groups=FACE, rows=rows[:shown], total=len(rows), hits={x: len(v) for x, v in found.items()}, more=page + 1 if len(rows) > shown else None)

    @app.get('/learn/ingredients/{i}')
    def ingredient(request: Request, i: str):
        c.known(i)
        d = dossier(book, i, goals.INTAKE['amounts'])
        rows = [r for some in d.nutrients.values() for r in some if r['percent'] and r['id'] not in goals.INTAKE['limits'] and not r['id'].startswith(('energy', 'carbohydrate'))]
        wild = book.wild.get(i)
        return c.show(request, 'ingredient', d=d, season=season_of(c.kitchen.today()), stock=c.kitchen.stock(), rich=sorted(rows, key=lambda r: -r['percent'])[:5], cards=k.cards, titles=k.titles,
                      wild=wild, wild_page=f"catalogue/wild/{book.articles[wild['article']]}" if wild and wild['article'] in book.articles else None, mine=c.mine, label=goals.INTAKE)

    @app.get('/learn/{kind}/{name}')
    def page(request: Request, kind: str, name: str):
        make = {'mixes': (c.mixes, lambda: book.mix_page(c.mixes[name])), 'cuisines': (k.cuisines, lambda: book.cuisine_page(name)), 'methods': (c.methods.all, lambda: book.method_page(name))}
        if kind not in make or name not in make[kind][0]:
            raise HTTPException(404)
        title, _, body = make[kind][1]().partition('\n')
        article = {'mixes': c.mixes[name].file if kind == 'mixes' else '', 'cuisines': f'catalogue/cuisines/{name}.md', 'methods': METHOD_ARTICLE.get(name, f'catalogue/techniques/{name}ing.md')}[kind]
        lead = first_part(body_of((ROOT/article).read_text(encoding='utf-8')), 500) if (ROOT/article).is_file() else ''
        lessons = [x for x in LESSONS.values() if kind == 'methods' and any(re.search(x['step'], w) for w in c.methods.all[name]['words']) and x['step'] != '.']
        odd = lambda r: sum(len(k.used_in[i]) < 40 for i in k.recipes[r]) // 2 + len(re.findall('(?i)condiment|sauce|snout|paste', k.titles[r]))      # things you do not find in every shop
        some = {'cuisines': lambda: k.cuisines[name], 'methods': lambda: [r for r in k.recipes if name in k.recipe_methods.get(r, ())], 'mixes': lambda: [r for r in k.recipes if c.mixes[name].title.lower() in k.titles[r].lower()]}[kind]()
        dishes = [r for r in sorted(some, key=lambda r: (c.finder.info[r]['quality'], odd(r), len(k.recipes[r]), r)) if kind == 'mixes' or (c.finder.meal[r] == 'dinner' and 5 <= len(k.recipes[r]) <= 12)][:6]
        faces = list(c.mixes[name].items)[:8] if kind == 'mixes' else [i for _, i, _ in book.signature(name, n=8)] if kind == 'cuisines' else []
        return c.show(request, 'page', title=title[2:], body=c.markdown(body), kind=kind, lead=lead, article=article, lessons=lessons, dishes=dishes, faces_of=faces, cook=f'/cook?cuisine={name}' if kind == 'cuisines' else None)

    @app.get('/read/{f:path}')
    def read(request: Request, f: str):
        """An article, or a page from docs and knowledge. Nothing else on this computer can be opened."""
        if '\0' in f or len(f) > 300:
            raise HTTPException(404)
        path = (ROOT/f).resolve()
        if not any(path.is_relative_to(ROOT/d) for d in MAY_READ) or path.suffix not in ('.md', '.yaml') or not path.is_file():
            raise HTTPException(404)
        text = path.read_text(encoding='utf-8')
        front = re.match(r'^---\n(.*?)\n---\n', text, re.S)
        url = front and re.search(r'^(?:source|url): "?(https?://\S+?)"?$', front[1], re.M)
        if path.suffix == '.yaml':
            title, body = path.stem.replace('-', ' '), f'```\n{text}\n```'
        else:
            body = text[front.end():] if front else text
            head = re.search(r'^# (.+)$', body, re.M)
            title = head[1] if head else path.stem
            body = body.replace(head[0], '', 1) if head else body
        return c.show(request, 'page', title=title, body=c.markdown(body, path.parent.relative_to(ROOT)), kind='read', faces_of=[], cook=None, url=url[1] if url else None)
