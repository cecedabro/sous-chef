"""The pages. Start: .venv/bin/python -m app"""
import asyncio, collections, os, re
from pathlib import Path
from urllib.parse import quote, urlsplit

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from markdown_it import MarkdownIt
from markupsafe import Markup

from engine import baking, cooking, ideas, questions, recipe as recipes
from engine.encyclopedia import Encyclopedia
from engine.knowledge import Knowledge
from engine.matching import key
from engine.methods import Methods
from engine.safety import Safety
from . import goals, nudges
from .find import Finder, minutes, servings
from .helper import Helper, Off, config
from .kitchen import LEVELS, PLACES, Kitchen

HERE = Path(__file__).resolve().parent; ROOT = HERE.parent
HOSTS = {'127.0.0.1', 'localhost'} | set(os.environ.get('SOUS_CHEF_HOSTS', '').split())          # the names this app answers to
PLACE = {'fridge': 'fridge', 'freezer': 'freezer'}          # where the ingredient list says it is kept; the rest goes in the cupboard
KINDS = ('ingredients', 'mixes', 'cuisines', 'methods')

def create(kitchen=None, send=None):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None); k = Knowledge(); methods = Methods(); safety = Safety(k); finder = Finder(k); kitchen = kitchen or Kitchen()
    book = Encyclopedia(k, safety, methods); md = MarkdownIt('commonmark', {'html': False}).enable('table'); pages = Jinja2Templates(HERE/'templates'); busy = asyncio.Lock()
    cuisine = collections.defaultdict(list)
    for c, rs in k.cuisines.items():
        for r in rs: cuisine[r].append(c)
    mixes = {m.id.replace('/', '-'): m for m in k.mixes.values()}; exact = {f.stem: recipes.load(f.stem, k.names, methods) for f in sorted(recipes.FOLDER.glob('*.yaml'))}
    allergens = sorted({a for i in k.names for a, _ in k.allergens(i)})
    def cite(why):
        """The reasons as short text; a long source becomes a link with its name."""
        out = Markup('')
        for n, w in enumerate(why):
            m = re.match(r'source: (.+?)(?: \((?:.*?)\))?: (https?://\S+)$', w)
            out += (Markup('; ') if n else Markup('')) + (Markup('<a href="{}" target="_blank" rel="noreferrer noopener">{}</a>').format(m[2], m[1].split(' (')[0]) if m else w)
        return out
    pages.env.filters['cite'] = cite
    pictures = {f.stem for f in (HERE/'static/items').glob('*.webp')}
    app.state.kitchen, app.state.finder, app.state.k = kitchen, finder, k
    app.mount('/static', StaticFiles(directory=HERE/'static'), name='static')

    @app.middleware('http')
    async def only_here(request: Request, call_next):
        """No other website may read or change your kitchen through your browser."""
        if request.url.path == '/healthz': return PlainTextResponse('ok')          # for the server; says nothing about you
        if urlsplit('//' + request.headers.get('host', '')).hostname not in HOSTS: return PlainTextResponse('Not under this name.', 403)
        origin = request.headers.get('origin')
        if request.method != 'GET' and (urlsplit(origin or '').netloc != request.headers['host']): return PlainTextResponse('This did not come from the app itself.', 403)
        r = await call_next(request)
        r.headers['Content-Security-Policy'] = "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; form-action 'self'; base-uri 'none'"
        r.headers['X-Content-Type-Options'] = 'nosniff'; r.headers['Referrer-Policy'] = 'same-origin'; return r

    def show(request, template, status=200, /, **more):
        return pages.TemplateResponse(request, template + '.html', dict(k=k, names=k.names, pictures=pictures, here=request.url.path, undo=request.query_params.get('undo'), said=request.query_params.get('said', '')[:120], ai=config() is not None or send is not None, **more), status_code=status)
    def go(to, said='', undo=None):
        to = to if re.match(r'/(?![/\\])', to) else '/'; path, _, tail = to.partition('?')
        keep = '&'.join(x for x in tail.split('&') if x and not x.startswith(('said=', 'undo='))); more = '&'.join(x for x in (keep, f'said={quote(said)}' if said else '', f'undo={undo}' if undo else '') if x)
        return RedirectResponse(path + ('?' + more if more else ''), 303)
    def known(i):
        if i not in k.names: raise HTTPException(404)
        return i
    def soon():
        t = kitchen.today(); return {i for i, x in kitchen.stock().items() if x.days(t) is not None and x.days(t) <= 3}
    def of_name(name): n = key(name); return k.aliases.get((n, 'nl')) or k.aliases.get((n, 'en')) or (name if name in k.names else None)

    # ---- kitchen
    @app.get('/')
    def home(request: Request):
        stock = kitchen.stock(); t = kitchen.today(); shelves = {p: collections.defaultdict(list) for p in PLACES}
        for i, x in stock.items(): shelves[x.place][shelf(k.group[i]) if x.place != 'freezer' else 'Frozen'].append((x, x.days(t)))
        for p in shelves: shelves[p] = [(n, sorted(v, key=lambda y: (y[1] is None, y[1] or 0, k.names[y[0].ingredient]))) for n, v in sorted(shelves[p].items(), key=lambda y: SHELVES.index(y[0]))]
        nudge = None if kitchen.get('nudge_off') == t.isoformat() else nudges.of_the_day(k, finder, kitchen, cuisine)
        low = [i for i, x in stock.items() if x.level == 'low']
        return show(request, 'kitchen', shelves=shelves, count=len(stock), nudge=nudge, low=low, last=next(iter(kitchen.meals(3)), None))
    @app.post('/stock')
    def put(ingredient: str = Form(''), name: str = Form(''), level: str = Form('have'), place: str = Form(''), date: str = Form(''), date_kind: str = Form('best_before'), back: str = Form('/')):
        many = [ingredient] if ingredient else [n.strip() for n in re.split(r'[,\n]', name) if n.strip()][:60]; found = [(n, of_name(n)) for n in many]; bad = [n for n, i in found if not i]
        if level not in LEVELS or (place and place not in PLACES) or date_kind not in ('use_by', 'best_before'): raise HTTPException(400)
        batch = None; stock = kitchen.stock()
        for _, i in found:
            if i:
                try: batch = kitchen.put(i, level, place or (stock[i].place if i in stock else PLACE.get(k.storage[i], 'cupboard')), date or (stock[i].date if i in stock and level != 'have' else None), date_kind, batch)
                except ValueError: raise HTTPException(400, 'That is not a date')
        done = [k.names[i] for _, i in found if i]; said = (f"{', '.join(done[:6])}{' and more' if len(done) > 6 else ''}: {level}" if done else '') + (f"{'. ' if done else ''}I do not know: {', '.join(bad)[:70]}" if bad else '')
        return go(back, said, batch)
    @app.post('/undo')
    def undo(batch: int = Form(...), back: str = Form('/')): kitchen.undo(batch); return go(back, 'Undone')
    @app.post('/nudge')
    def nudge(kind: str = Form(...), never: str = Form('')):
        kitchen.set('nudge_off', kitchen.today().isoformat())
        if never and kind in nudges.KINDS: no = kitchen.get('not_for_me', {}); no[kind] = no.get(kind, 0) + 1; kitchen.set('not_for_me', no)
        return go('/', 'Fine, less of that' if never else 'Gone for today')
    @app.get('/suggest')
    def suggest(q: str = ''):
        q = key(q)
        if len(q) < 2: return JSONResponse([])
        got = {}
        for (n, lang), i in k.aliases.items():
            if q in n and i not in got: got[i] = (not n.startswith(q), -len(k.used_in.get(i, ())), n)
        return JSONResponse([{'id': i, 'name': k.names[i], 'dutch': k.dutch[i], 'group': k.group[i]} for i in sorted(got, key=got.get)[:8]])

    # ---- cook
    @app.get('/cook')
    def cook(request: Request, q: str = '', most: str = ''):
        mine = kitchen.get('allergies', []); want = finder.named(q); stock = kitchen.stock(); n = int(most) if most.isdigit() else None
        hits = finder.find(stock, want, '' if want else q, mine, soon(), 24, n) if q or stock else []
        return show(request, 'cook', q=q[:200], want=want, hits=hits, stock=stock, most=most, mine=mine, exact=exact, cuisine=cuisine)
    @app.post('/ask')
    async def ask(question: str = Form(...)):
        if busy.locked(): return JSONResponse({'off': 'The AI is still working on your last question.'})
        async with busy:
            try: out = await Helper(k, finder, safety, methods, kitchen, send).ask(question)
            except Off as e: return JSONResponse({'off': str(e)})
        n = kitchen.save_idea(question[:1000], out['proposal']) if out['proposal'] else None
        return JSONResponse({'answer': out['answer'], 'removed': out['removed'], 'cards': [{'id': c, 'title': k.titles[c]} for c in out['cards']], 'idea': {'id': n, 'title': out['proposal']['title'], 'why': out['proposal']['why']} if n else None})
    @app.get('/idea/{n}')
    def idea(request: Request, n: int):
        d = kitchen.idea(n)
        if not d: raise HTTPException(404)
        return show(request, 'idea', d=d, title={s['id']: s['id'].replace('-', ' ') for s in d['steps']})
    @app.get('/surprise/{i}')
    def surprise(request: Request, i: str, n: int = 1):
        known(i); return show(request, 'surprise', i=i, n=n, x=ideas.surprise(k, i, n) if i in k.used_in else None)

    # ---- one recipe
    @app.get('/recipe/{r:path}')
    def recipe(request: Request, r: str):
        if r not in finder.info: raise HTTPException(404)
        p = finder.page(r); stock = kitchen.stock(); fam = finder.home(stock); mine = kitchen.get('allergies', []); lines = []
        for l, w in p['lines']:
            h = finder.at_home(l.options, fam) if l.sure else None; m = finder.maybe(l.options, stock) if l.sure and not h else None
            state = 'unsure' if not l.sure or not l.options else 'free' if finder_free(l) else stock[h].level if h else 'maybe' if m else 'missing'
            lines.append(dict(text=l.text, state=state, options=l.options, home=h, maybe=m, grams=w))
        food, counted, total = goals.of_recipe(k, p['lines']); weak = kitchen.get('vulnerable', False)
        care = safety_of(p, weak); sv = servings(p['servings'])
        look = [(x, food[x], n) for x, (_, _, n) in goals.INTAKE['amounts'].items() if x in food][:7]
        return show(request, 'recipe', p=p, lines=lines, care=care, bad=finder.allergens(r, mine), mine=mine, food=look, counted=counted, total=total, sv=sv, minutes=minutes, cuisines=cuisine.get(r, []), exact=next((n for n, e in exact.items() if e.source == r), None))
    def safety_of(p, weak):
        out = {}
        for l, _ in p['lines']:
            for i in l.options[:1] if l.sure else ():
                got = safety.core_temperature(i, weak)
                if got: out[f"{k.names[i]}: {got[0]} °C in the middle"] = safety.cite(got[1])
                for kind in ('boil_dried', 'raw_fish'):
                    for x in safety.find(kind, i):
                        if kind == 'raw_fish': out[f"{k.names[i]}, if you eat it raw or half raw: freeze it first, {x['freeze']}"] = safety.cite(x)
                        elif re.search(r'\bdr(?:y|ied)\b', l.text, re.I): out[f"dried {k.names[i]}: soak {x['soak_hours']} hours, new water, boil {x['boil_minutes']} minutes"] = safety.cite(x)
                if weak:
                    for x in safety.find('vulnerable', i): out[f"{k.names[i]}: not {x['avoid']}"] = safety.cite(x)
        return out
    @app.post('/cooked')
    async def cooked(request: Request):
        f = await request.form(); r = f.get('recipe', '')
        if r not in finder.info: raise HTTPException(404)
        p = finder.page(r)
        try: eaten, sv = float(f.get('eaten') or 1), float(f.get('servings') or 0)
        except ValueError: raise HTTPException(400)
        if not (0 < eaten < 50 and 0 <= sv < 500): raise HTTPException(400)
        batch, _ = kitchen.cooked(r, p['title'], [(l.options[0], w.grams if w else None) for l, w in p['lines'] if l.sure and l.options], [i for i in f.getlist('used') if i in k.names], eaten, sv or None)
        return go('/', f"Logged: {p['title']}", batch)
    @app.post('/rate')
    def rate(meal: int = Form(...), rating: int = Form(...)): kitchen.rate(meal, rating); return go('/week', 'Saved')

    # ---- bread and other exact recipes
    @app.get('/exact/{name}')
    def exact_page(request: Request, name: str, ready: str = ''):
        r = exact.get(name)
        if not r: raise HTTPException(404)
        moments, unknown = baking.plan(r); at = None
        if re.fullmatch(r'[0-2]\d:[0-5]\d', ready): h, m = map(int, ready.split(':')); at = h * 60 + m - moments_end(moments)
        return show(request, 'exact', later=max(m.longest for m in moments) - moments_end(moments), r=r, name=name, d=baking.dough(k, r), moments=moments, unknown=unknown, at=at, ready=ready, clock=clock, safe=safety.check(r, kitchen.get('vulnerable', False)), advice=cooking.check(k, r), beside=questions.at_the_same_time(r))

    # ---- learn
    @app.get('/learn')
    def learn(request: Request, q: str = '', kind: str = 'ingredients', group: str = ''):
        kind = kind if kind in KINDS + ('wild',) else 'ingredients'; w = key(q); hit = lambda *t: not w or any(w in key(x) for x in t)
        if kind in ('ingredients', 'wild'):
            by = collections.defaultdict(list)
            if w: 
                for (n, _), i in k.aliases.items(): by[i].append(n)
            rows = [(i, k.names[i], k.dutch[i], k.group[i]) for i in k.names if (not group or k.group[i] == group) and (kind != 'wild' or i in book.wild) and (not w or any(w in n for n in by[i]))]
            rows.sort(key=lambda x: (w and key(x[1]) != w and key(x[2]) != w, -len(k.used_in.get(x[0], ())), x[1]))
        elif kind == 'mixes': rows = sorted(((i, m.title, ', '.join(k.names[x] for x in list(m.items)[:6]), 'with amounts' if any(m.items.values()) else 'names only') for i, m in mixes.items() if hit(m.title, *(k.names[x] for x in m.items))), key=lambda x: x[1].lower())
        elif kind == 'cuisines': rows = [(c, c.title(), f'{len(r)} recipes', '') for c, r in sorted(k.cuisines.items()) if hit(c)]
        else: rows = [(m, m, {'dry': 'dry heat', 'wet': 'wet heat', 'none': 'no heat'}[x['heat']], '') for m, x in sorted(methods.all.items()) if hit(m, *x['words'])]
        return show(request, 'learn', rows=rows[:120], total=len(rows), kind=kind, q=q[:80], group=group, groups=sorted(set(k.group.values())))
    @app.get('/learn/{kind}/{name}')
    def page(request: Request, kind: str, name: str):
        if kind == 'ingredients' and name in k.names: text = book.ingredient(name)
        elif kind == 'mixes' and name in mixes: text = book.mix_page(mixes[name])
        elif kind == 'cuisines' and name in k.cuisines: text = book.cuisine_page(name)
        elif kind == 'methods' and name in methods.all: text = book.method_page(name)
        else: raise HTTPException(404)
        title, _, body = text.partition('\n'); stock = kitchen.stock()
        return show(request, 'page', title=title[2:], body=Markup(links(md.render(body))), kind=kind, name=name, item=name if kind == 'ingredients' else None, stock=stock)
    @app.get('/read/{f:path}')
    def read(request: Request, f: str):
        """An article of the catalogue, or a page from docs and knowledge. Nothing else on this computer can be opened."""
        p = (ROOT/f).resolve()
        if not any(p.is_relative_to(ROOT/d) for d in ('catalogue', 'docs', 'data/sources', 'encyclopedia', 'knowledge')) or p.suffix not in ('.md', '.yaml') or not p.is_file(): raise HTTPException(404)
        text = p.read_text(encoding='utf-8'); front = re.match(r'^---\n(.*?)\n---\n', text, re.S); url = front and re.search(r'^(?:source|url): "?(https?://\S+?)"?$', front[1], re.M)
        if p.suffix == '.yaml': body = f'```\n{text}\n```'; title = p.parent.name.replace('-', ' ')
        else:
            body = text[front.end():] if front else text; m = re.search(r'^# (.+)$', body, re.M); title = m[1] if m else p.stem; body = body.replace(m[0], '', 1) if m else body
        return show(request, 'page', title=title, body=Markup(links(md.render(body), p.parent.relative_to(ROOT))), kind='read', name='', item=None, stock={}, url=url[1] if url else None)

    # ---- week and settings
    @app.get('/week')
    def week(request: Request):
        w = goals.week(k, kitchen); low = sorted((r for r in w['rows'] if not r['limit'] and not r['id'].startswith('energy')), key=lambda r: r['percent'])[:4] if w['meals'] >= nudges.ENOUGH else []
        return show(request, 'week', w=w, meals=kitchen.meals(28), low=[(r, goals.rich_in(k, r['id'], 5, kitchen.stock())) for r in low], source=goals.INTAKE, enough=nudges.ENOUGH, known={r for r in finder.info})
    @app.get('/me')
    def me(request: Request): return show(request, 'me', allergens=allergens, mine=kitchen.get('allergies', []), weak=kitchen.get('vulnerable', False), no=kitchen.get('not_for_me', {}), kinds=nudges.KINDS)
    @app.post('/me')
    async def save(request: Request):
        f = await request.form(); kitchen.set('allergies', [a for a in f.getlist('allergy') if a in allergens]); kitchen.set('vulnerable', bool(f.get('vulnerable')))
        if f.get('all_nudges'): kitchen.set('not_for_me', {})
        return go('/me', 'Saved')

    @app.exception_handler(404)
    def lost(request: Request, _): return show(request, 'lost', 404)
    return app

SHELVES = ['Meat and fish', 'Dairy and egg', 'Vegetables and fruit', 'Herbs and spices', 'Pasta, rice, bread, beans', 'Sauces, oil, stock', 'Baking and sweet', 'Drinks', 'Frozen', 'Other']
def shelf(group):
    return {'meat': 'Meat and fish', 'fish': 'Meat and fish', 'dairy and egg': 'Dairy and egg', 'vegetable': 'Vegetables and fruit', 'fruit': 'Vegetables and fruit', 'wild plant': 'Vegetables and fruit', 'herb': 'Herbs and spices', 'spice': 'Herbs and spices', 'grain, pasta and bread': 'Pasta, rice, bread, beans',
            'plant protein and pulse': 'Pasta, rice, bread, beans', 'nut and seed': 'Pasta, rice, bread, beans', 'oil and fat': 'Sauces, oil, stock', 'sauce and condiment': 'Sauces, oil, stock', 'stock and soup': 'Sauces, oil, stock', 'baking and sweet': 'Baking and sweet', 'drink and liquid': 'Drinks'}.get(group, 'Other')
def finder_free(line): return bool({'water', 'ice'} & set(line.options))
def moments_end(moments): return max(m.end for m in moments)
def clock(minute): d, m = divmod(round(minute), 1440); return f"{m // 60:02d}:{m % 60:02d}" + (' the day before' if d < 0 else '')

def links(html, folder=Path('encyclopedia/x')):
    """The files link to each other; the pages do the same. Links to the outside open in a new tab."""
    def one(m):
        u = m[1]
        if re.match(r'https?://', u): return f'href="{u}" target="_blank" rel="noreferrer noopener"'
        if u.startswith('#') or re.match(r'\w+:', u): return m[0]
        parts = []
        for x in (*folder.parts, *u.split('#')[0].split('/')): parts = parts[:-1] if x == '..' else parts if x in ('.', '') else [*parts, x]
        p = '/'.join(parts)
        if r := re.fullmatch(r'encyclopedia/(ingredients|mixes|cuisines|methods)/(.+)\.md', p): return f'href="/learn/{r[1]}/{r[2]}"'
        if r := re.fullmatch(r'catalogue/recipes/(.+)\.md', p): return f'href="/recipe/{r[1]}"'
        return f'href="/read/{p}"'
    return re.sub(r'href="([^"]*)"', one, html)
