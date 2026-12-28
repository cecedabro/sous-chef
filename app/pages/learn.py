"""The encyclopedia: ingredients, mixes, cuisines, methods, wild plants and the articles."""
import collections
import random
import re

from fastapi import HTTPException, Request

from engine import dutch
from engine.dossier import dossier
from engine.ingredient_page import first_part
from engine.matching import key
from ..logic import goals
from ..context import ROOT
from ..logic.tonight import LESSONS
from .foods import SORTED

KINDS = {'ingredients': 'Ingredients', 'mixes': 'Spice mixes', 'cuisines': 'Cuisines', 'nutrients': 'Nutrients', 'lessons': 'Lessons', 'methods': 'Methods', 'wild': 'Wild plants', 'articles': 'Articles'}
OMEGA = {'epa-and-dha': ('omega 3', 'visvetzuren', 'fish oil')}         # how people call it
HEAT = {'dry': 'dry heat', 'wet': 'wet heat', 'none': 'no heat'}
FOLDERS = {'techniques': 'Techniques', 'guides': 'Guides', 'equipment': 'Tools', 'cuisines': 'Cuisines', 'dishes': 'Dishes'}
SHOWN = 96
# What goes with it, in the order of the page
PAIRS = {'Herbs and spices': ('herb', 'spice', 'wild plant'), 'Vegetables and fruit': ('vegetable', 'fruit', 'nut and seed'), 'Meat, fish and cheese': ('meat', 'fish', 'dairy and egg', 'plant protein and pulse')}
# Why you would reach for a taste. From docs/01-what-makes-a-great-cook.md, the part about tasting
TASTES = {'umami': 'Deeper, more savoury', 'sour': 'Fresher, when it is heavy or flat', 'salt': 'Everything clearer, and less bitter', 'sweet': 'Rounder, when it is too sour or sharp', 'bitter': 'An edge, when it is too sweet or rich', 'fat': 'Softer and fuller'}
MAY_READ = ('catalogue', 'docs', 'data/sources', 'encyclopedia', 'knowledge', 'safety')
FACE = {'vegetable': 'tomato', 'fruit': 'lemon', 'herb': 'basil', 'spice': 'star-anise', 'meat': 'beef-steak', 'fish': 'salmon', 'dairy and egg': 'cheese', 'grain, pasta and bread': 'bread',
        'plant protein and pulse': 'chickpea', 'nut and seed': 'walnut', 'oil and fat': 'olive-oil', 'sauce and condiment': 'soy-sauce', 'stock and soup': 'chicken-stock', 'baking and sweet': 'honey',
        'drink and liquid': 'red-wine', 'wild plant': 'dandelion'}


METHOD_ARTICLE = {x: f'catalogue/techniques/{f}.md' for x, f in {'bake': 'baking', 'boil': 'boiling', 'fry': 'frying', 'steam': 'steaming', 'simmer': 'simmering', 'grill': 'grilling', 'knead': 'bread-making', 'mix': 'mixing',
                  'marinate': 'marination-wikipedia', 'caramelise': 'caramelization', 'reduce': 'reduction-cooking-wikipedia', 'cut': 'knife-skills', 'melt': 'melting-chocolate'}.items()}


def body_of(text):
    """An article without the lines about its source and its own title"""
    text = re.sub(r'(?m)^Source: .+$', '', text)
    return re.sub(r'(?m)^# .+$', '', re.sub(r'^---\n.*?\n---\n', '', text, flags=re.S), count=1)


def origins_of(text):
    """The pages on the web that an article was copied from. The text on top is from the first one"""
    front = re.match(r'^---\n(.*?)\n---\n', text, re.S)
    line = front and re.search(r'^(?:sources?|url): (.+)$', front[1], re.M)
    return re.findall(r'https?://[^\s"\],]+', line[1]) if line else []


def article_of(kind, name):
    """The article in the open cookbook about a cuisine or a method, or None"""
    file = f'catalogue/cuisines/{name}.md' if kind == 'cuisines' else METHOD_ARTICLE.get(name, f'catalogue/techniques/{name}ing.md')
    return file if (ROOT/file).is_file() else None


def dutch_cuisine(words):
    """'italiaans' -> {'italian'}"""
    return {ours for theirs, ours in dutch.WORDS['cuisines'].items() if words and theirs.startswith(words)} | {dutch.cuisine(words)}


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
    famous = [i for i in k.names if i not in k.basics and len(k.used_in.get(i, ())) >= 15 and k.identity(i) and k.guides(i)]

    def find(kind, words, group):
        """-> [(id, title, line below, ingredient for the picture or None)]"""
        fits = lambda *texts: not words or any(words in key(t) for t in texts)
        if kind in ('ingredients', 'wild'):
            some = [i for i in k.names if (not group or k.group[i] == group) and (kind != 'wild' or i in book.wild) and (not words or any(words in n for n in names_of[i]))]
            exact = lambda i: words and (words not in (key(k.names[i]), key(k.dutch[i])), not any(re.search(rf'\b{re.escape(words)}\b', n) for n in names_of[i]))
            some.sort(key=lambda i: (exact(i), -len(k.used_in.get(i, ())), k.names[i]))
            return [(i, k.names[i], k.dutch[i], i) for i in some]
        if kind == 'mixes':
            some = [(i, m) for i, m in c.mixes.items() if fits(m.title, *(n for x in m.items for n in names_of[x]))]
            return [(i, m.title, ', '.join(k.names[x] for x in list(m.items)[:5]), next(iter(m.items), None)) for i, m in sorted(some, key=lambda x: (not fits(x[1].title), x[1].title.lower()))]
        if kind == 'cuisines':
            ours = [(x, x.title(), f'{len(rs)} recipes', next((i for _, i, _ in book.signature(x)[:1]), None)) for x, rs in sorted(k.cuisines.items()) if fits(x) or x in dutch_cuisine(words)]
            known = {x: [i for i, _, _ in book.known_for(x, 3)] for x in k.world if x not in k.cuisines and (fits(x.replace('-', ' ')) or x in dutch_cuisine(words))}
            cooked = collections.Counter(x for m in c.kitchen.meals() for x in c.cuisines_of.get(m['recipe'], ()))
            rows = ours + [(x, x.replace('-', ' ').title(), ', '.join(k.names[i] for i in some), some[0] if some else None) for x, some in known.items()]
            return [(x, name, f'You cooked it {cooked[x]} time{"s" if cooked[x] > 1 else ""}' if cooked[x] else below, face) for x, name, below, face in rows]
        if kind == 'nutrients':
            return [(n, name, f'{amount:g} {unit} a day', None) for n, (amount, unit, name, _, _) in goals.advice(c.kitchen).items() if fits(name, *k.nutrients.get(n, ())[:2], *OMEGA.get(n, ()))]
        if kind == 'methods':
            return [(m, m, HEAT[x['heat']], None) for m, x in sorted(c.methods.all.items()) if m in told_methods and fits(m, *x['words']) or words and words.endswith('en') and m in dutch.methods(words)]
        if kind == 'lessons':
            return [(i, x['title'], x['why'], None) for i, x in LESSONS.items() if fits(x['title'], x['do'], x['why'])]
        return [(path, title, folder, None) for path, title, folder in articles if fits(title)]

    told_methods = {m for m in c.methods.all if article_of('methods', m) or any(m in x['methods'] for x in LESSONS.values())}

    def with_mix(m):
        """The dishes with this mix: those with the ingredient of that name, else those with its name in the title"""
        i = book.as_ingredient(m)
        return k.used_in.get(i) or [r for r in k.recipes if m.title.lower() in k.titles[r].lower()]

    def of_today(day):
        """Another ingredient every day, one that is in season when we know it. -> (ingredient, a sentence about it, three that go together)"""
        now = season_of(day)
        good = [i for i in famous if about(i) and (i not in k.seasons or now in k.seasons[i])]
        if not good:
            return None, '', None
        random.Random(1).shuffle(good)                                     # always the same order, so nothing comes back before the rest had its turn
        i = good[day.toordinal() % len(good)]
        threes = [three for three, _ in book.groups_of_three(k.used_in[i], n=40) if i in three]
        return i, about(i), threes[0] if threes else None

    def of_this_week(day):
        """Another cuisine every week -> (its id, title, what it is known for)"""
        some = [x for x in k.world if len(book.known_for(x)) >= 5]
        random.Random(2).shuffle(some)
        x = some[day.toordinal() // 7 % len(some)]
        return x, k.world[x][0], [i for i, _, _ in book.known_for(x, 5)]

    def about(i):
        """One sentence that says something: from the cookbook, else from Wikidata"""
        guide = next((text for topic, (text, _) in k.guides(i).items() if topic == 'what-it-is'), '')
        first = re.match(r'(.{30,190}?[.!])(?=\s|$)', re.sub(r'\[([^\]]*)\]\([^)]*\)|[*_]', lambda m: m[1] or '', guide).strip().replace('\n', ' '))
        return first[1] if first else (k.identity(i).description or '').capitalize()

    @app.get('/learn/taste')
    def taste(request: Request):
        rows = {}
        for sense in TASTES:
            best = {}
            for i in k.names:
                for t in k.tastes(i):
                    if t.sense == sense and t.score > best.get(i, 0):
                        best[i] = t.score
            rows[sense] = sorted(best.items(), key=lambda x: -x[1])[:12]
        return c.show(request, 'taste', rows=rows, tastes=TASTES, tasted=sum(bool(k.tastes(i)) for i in k.names))

    @app.get('/learn')
    def learn(request: Request, q: str = '', kind: str = '', group: str = '', page: int = 1):
        words, group = key(re.sub(r'(?i)^\s*(?:what|wat) (?:goes|gaat|past) (?:with|goed bij|bij|met)\s+', '', q[:80]).strip(' ?')), group if group in FACE else ''
        if not (words or kind or group):
            i, text, three = of_today(c.kitchen.today())
            return c.show(request, 'learn', q='', groups=FACE, group_size=collections.Counter(k.group.values()), kinds=KINDS, today=i, text=text, three=three, week=of_this_week(c.kitchen.today()), home=c.finder.home(c.kitchen.stock()),
                          sizes={'lessons': len(LESSONS), 'ingredients': len(k.names), 'mixes': len(c.mixes), 'cuisines': len({*k.cuisines, *k.world}), 'nutrients': len(find('nutrients', '', '')), 'methods': len(told_methods), 'wild': len(book.wild), 'articles': len(articles)})
        found = {x: find(x, words, group if x == 'ingredients' else '') for x in KINDS} if words else {}
        if words and (i := c.by_name(q)) and not group:                        # sperziebonen, uien: the same as in the kitchen
            found['ingredients'] = [(i, k.names[i], k.dutch[i], i), *(r for r in found['ingredients'] if r[0] != i)]
            found['methods'] = [r for r in found['methods'] if words == key(r[0])]
        if kind not in KINDS:
            kind = 'nutrients' if found.get('nutrients') and not c.by_name(q) else next((x for x in KINDS if found.get(x)), 'ingredients')
        rows = found[kind] if words else find(kind, words, group)
        meant = c.words.guess(q[:80]) if words and not any(found.values()) else None
        pairs = book.mix_pairs(8) if kind == 'mixes' and not words else []
        shown = SHOWN * max(1, min(page, 30))
        return c.show(request, 'list', q=q[:80], kind=kind, kinds=KINDS, group=group, groups=FACE, rows=rows[:shown], meant=meant, pairs=pairs, lessons=LESSONS, learned=c.kitchen.learned(), total=len(rows), hits={x: len(v) for x, v in found.items()}, more=page + 1 if len(rows) > shown else None)

    @app.get('/learn/ingredients/{i}')
    def ingredient(request: Request, i: str):
        c.known(i)
        day = goals.daily(c.kitchen.about())
        d = dossier(book, i, day)
        rows = [r for some in d.nutrients.values() for r in some if r['percent'] and not day[r['id']].limit and not r['id'].startswith(('energy', 'carbohydrate'))]
        wild = book.wild.get(i)
        pairs = collections.defaultdict(list)
        for x, n, why in d.goes_with:
            pairs[next((title for title, groups in PAIRS.items() if k.group[x] in groups), 'Also')].append((x, n, why))
        lessons = [x for x in LESSONS.values() if i in x['needs']]
        return c.show(request, 'ingredient', d=d, pairs={title: pairs[title][:6] for title in [*PAIRS, 'Also'] if pairs[title]}, lessons=lessons, own_mixes=book.mixes_named(i), nobody_eats_100g=d.group in ('herb', 'spice'), season=season_of(c.kitchen.today()), stock=c.kitchen.stock(), rich=sorted(rows, key=lambda r: -r['percent'])[:5], cards=k.cards, titles=k.titles,
                      wild=wild, wild_page=f"catalogue/wild/{book.articles[wild['article']]}" if wild and wild['article'] in book.articles else None, mine=c.mine, day=day, says=dict.fromkeys((day[r['id']].who, day[r['id']].url) for some in d.nutrients.values() for r in some if r['percent'] is not None))

    @app.get('/learn/nutrients/{n}')
    def nutrient(request: Request, n: str):
        """What gives me iron? At home, in a dinner, and in the shop"""
        goal = goals.advice(c.kitchen).get(n)
        if not goal:
            raise HTTPException(404)
        stock, avoid, limit = c.kitchen.stock(), c.finder.avoid(c.kitchen), goals.daily(c.kitchen.about())[n].limit
        some = goals.foods_with(k, n, avoid)
        amount = lambda x: f'{x:.3g} {goal[1]}'
        dishes, seen = [], set()
        for _, i, _ in [] if limit else [*[x for x in some[:60] if x[1] in stock][:3], *some[:12]]:
            hit = next((h for h in c.finder.find(stock, [i], mine=c.mine, meal='dinner', limit=30) if h.id not in seen and len(h.missing) <= 8 and c.may_show(h.id) and c.tonight.is_dinner(h.id) and any(i in o for o in c.tonight.mains(h.id)[0])), None)
            if hit and len(dishes) < 3:
                seen.add(hit.id)
                dishes.append((hit, i))
        return c.show(request, 'nutrient', find=f'/learn/find?sort={n}' if n in SORTED else '', name=goal[2], goal=goal, limit=limit, dishes=dishes, home=[(i, amount(x)) for x, i, _ in some if i in stock and x >= goal[0] * .05][:8],
                      rows=[(i, amount(x), 100 * x / goal[0], food.food, food.source) for x, i, food in some[:20]])

    @app.get('/learn/{kind}/{name}')
    def page(request: Request, kind: str, name: str):
        make = {'mixes': (c.mixes, lambda: book.mix_page(c.mixes[name])), 'cuisines': ({**k.world, **k.cuisines}, lambda: book.cuisine_page(name) if name in k.cuisines else book.world_page(name)), 'methods': (c.methods.all, lambda: book.method_page(name))}
        if kind not in make or name not in make[kind][0]:
            raise HTTPException(404)
        title, _, body = make[kind][1]().partition('\n')
        article = c.mixes[name].file if kind == 'mixes' else article_of(kind, name) or ''
        lead = first_part(body_of((ROOT/article).read_text(encoding='utf-8')), 500) if article and c.mixes.get(name, None) is None or article.startswith('catalogue/mixes') else ''
        lessons = [x for x in LESSONS.values() if kind == 'methods' and name in x['methods']]
        odd = lambda r: sum(len(k.used_in[i]) < 40 for i in k.recipes[r]) // 2 + len(re.findall('(?i)condiment|sauce|snout|paste', k.titles[r]))      # things you do not find in every shop
        some = {'cuisines': lambda: k.every_cuisine.get(name, ()), 'methods': lambda: [r for r in k.recipes if name in k.recipe_methods.get(r, ())], 'mixes': lambda: with_mix(c.mixes[name])}[kind]()
        dishes = [r for r in sorted(some, key=lambda r: (c.finder.info[r]['quality'], odd(r), len(k.recipes[r]), r)) if c.may_show(r) and c.finder.meal[r] == 'dinner' and 5 <= len(k.recipes[r]) <= 12][:6]
        faces = list(c.mixes[name].items)[:8] if kind == 'mixes' else ([i for _, i, _ in book.signature(name, n=8)] if name in k.cuisines else [i for i, _, _ in book.known_for(name)]) if kind == 'cuisines' else []
        like = [(r, some) for r, some in book.dishes_like(name, 60) if c.finder.meal[r] == 'dinner' and c.may_show(r)][:6] if kind == 'cuisines' and name not in k.cuisines else []
        mix = c.mixes[name] if kind == 'mixes' else None
        return c.show(request, 'page', title=title[2:], body=c.markdown(body), kind=kind, mix=mix, home=c.finder.home(c.kitchen.stock()) if mix else (),
                      parts=sorted(mix.items.items(), key=lambda x: -(x[1] or 0)) if mix and any(mix.items.values()) else [], bought=book.as_ingredient(mix) if mix else None,
                      lead=lead, article=article, origin=next(iter(origins_of((ROOT/article).read_text(encoding='utf-8'))), None) if lead else None, lessons=lessons, dishes=dishes, faces_of=faces, jar=bool(mix and c.for_a_jar(mix)), like=like, from_article=kind == 'cuisines' and name not in k.cuisines, cook=f'/cook?cuisine={name}' if kind == 'cuisines' and name in k.every_cuisine else None)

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
        if path.suffix == '.yaml':
            title, body = path.stem.replace('-', ' '), f'```\n{text}\n```'
        else:
            body = text[front.end():] if front else text
            head = re.search(r'^# (.+)$', body, re.M)
            title = head[1] if head else path.stem
            body = body.replace(head[0], '', 1) if head else body
        return c.show(request, 'page', title=title, body=c.markdown(body, path.parent.relative_to(ROOT)), kind='read', faces_of=[], cook=None, url=origins[0] if len(origins := origins_of(text)) == 1 else None)          # with more, each part of the text names its own
