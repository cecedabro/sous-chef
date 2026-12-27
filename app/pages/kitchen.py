"""The kitchen: what is at home, where, and until when."""
import collections
import re

from fastapi import Form, HTTPException, Request
from fastapi.responses import JSONResponse

from engine.matching import key
from .. import nudges
from ..kitchen import LEVELS, PLACES

NOT_COLD = {'potato', 'sweet-potato', 'onion', 'garlic', 'tomato', 'banana', 'avocado', 'pineapple', 'mango', 'melon', 'pumpkin', 'lemon', 'lime', 'orange', 'grapefruit', 'mandarin',
            'cucumber', 'zucchini', 'eggplant', 'bell-pepper'}              # Voedingscentrum: these keep better outside the fridge
SHELVES = {
    'Meat and fish': ('meat', 'fish'),
    'Dairy and egg': ('dairy and egg',),
    'Vegetables and fruit': ('vegetable', 'fruit', 'wild plant'),
    'Herbs and spices': ('herb', 'spice'),
    'Pasta, rice, bread, beans': ('grain, pasta and bread', 'plant protein and pulse', 'nut and seed'),
    'Sauces, oil, stock': ('oil and fat', 'sauce and condiment', 'stock and soup'),
    'Baking and sweet': ('baking and sweet',),
    'Drinks': ('drink and liquid',),
}
SHELF = {group: shelf for shelf, groups in SHELVES.items() for group in groups}
START = ('salt', 'black-pepper', 'olive-oil', 'butter', 'egg', 'milk', 'onion', 'garlic', 'potato', 'rice', 'pasta', 'flour', 'sugar', 'cheese', 'bread', 'canned-tomato')
MOST = 60                                                                  # names in one go


def place_of(k, ingredient):
    """Where a new thing goes until you say something else"""
    storage = k.storage[ingredient]
    if storage == 'fresh':
        return 'cupboard' if NOT_COLD & set(k.family(ingredient)) else 'fridge'
    return storage if storage in ('fridge', 'freezer') else 'cupboard'


def add(app, c):
    k, kitchen = c.k, c.kitchen

    def shelves():
        """{place: [(shelf, [(item, days left)])]}, what must go first in front"""
        today, out = kitchen.today(), {p: collections.defaultdict(list) for p in PLACES}
        for i, item in kitchen.stock().items():
            shelf = 'Frozen' if item.place == 'freezer' else SHELF.get(k.group[i], 'Baking and sweet')
            out[item.place][shelf].append((item, item.days(today)))
        order = [*SHELVES, 'Frozen']
        first = lambda x: (x[1] is None, x[1] or 0, k.names[x[0].ingredient])
        return {p: [(shelf, sorted(items, key=first)) for shelf, items in sorted(by.items(), key=lambda x: order.index(x[0]))] for p, by in out.items()}

    @app.get('/')
    def home(request: Request):
        stock, today = kitchen.stock(), kitchen.today()
        nudge = None if kitchen.get('nudge_off') == today.isoformat() else nudges.of_the_day(k, c.finder, kitchen, c.cuisines_of)
        if nudge and 'picture' not in nudge and nudge['link'].startswith('/recipe/'):
            nudge['picture'] = next(iter(c.faces(nudge['link'].removeprefix('/recipe/'), 1)), None)
        first = sorted((x.days(today), i) for i, x in stock.items() if x.days(today) is not None and x.days(today) <= 3 and not (x.date_kind == 'use_by' and x.days(today) < 0))
        passed = [i for i, x in stock.items() if x.date_kind == 'use_by' and x.days(today) is not None and x.days(today) < 0]
        listed = {x['ingredient'] for x in kitchen.shopping()}
        return c.show(request, 'kitchen', tonight=c.tonight.picks(kitchen, c.mine, c.soon()) if len(stock) >= 5 else [], shelves=shelves(), stock=stock, nudge=nudge, first=first, passed=passed, start=START,
                      low=[i for i, x in stock.items() if x.level == 'low' and i not in listed])

    @app.post('/stock')
    def put(ingredient: str = Form(''), name: str = Form(''), level: str = Form('have'), place: str = Form(''),
            date: str = Form(''), date_kind: str = Form(''), back: str = Form('/')):
        """One ingredient by its id, or several by name: "zalm, lemon, eggs" """
        if level not in LEVELS or (place and place not in PLACES) or date_kind not in ('', 'use_by', 'best_before'):
            raise HTTPException(400)
        written = [ingredient] if ingredient else [n.strip() for n in re.split(r'[,\n]', name) if n.strip()][:MOST]
        found = [(n, c.by_name(n)) for n in written]
        batch, stock = None, kitchen.stock()
        for _, i in found:
            if not i:
                continue
            old = stock.get(i)
            where = place or (old.place if old else place_of(k, i))
            keep = old and not date and level != 'have'                                    # a new pack has a new date; the old one keeps its own
            until, kind = (old.date, old.date_kind) if keep else (date or None, date_kind or 'best_before')
            try:
                batch = kitchen.put(i, level, where, until, kind, batch)
            except ValueError:
                raise HTTPException(400, 'That is not a date')
        done, unknown = list(dict.fromkeys(k.names[i] for _, i in found if i)), [n for n, i in found if not i]
        word = {'have': 'in your kitchen', 'low': 'running low', 'gone': 'gone'}[level]
        said = f"{', '.join(done[:6])}{' and more' if len(done) > 6 else ''}: {word}. " if done else ''
        if done and not kitchen.get('told_amounts', False) and re.search(r'\d', name):
            said += 'The app keeps what you have, not how much. '
            kitchen.set('told_amounts', True)
        return c.go(back, (said + c.unknown(unknown)).strip(), batch, ', '.join(unknown)[:200])

    @app.post('/undo')
    def undo(batch: int = Form(...), back: str = Form('/')):
        if 0 < batch < 2**31:
            kitchen.undo(batch)
        return c.go(back, 'Undone')

    @app.post('/nudge')
    def nudge(kind: str = Form(...), never: str = Form('')):
        kitchen.set('nudge_off', kitchen.today().isoformat())
        if never and kind in nudges.KINDS:
            no = kitchen.get('not_for_me', {})
            kitchen.set('not_for_me', {**no, kind: no.get(kind, 0) + 1})
        return c.go('/', 'Fine, less of that' if never else 'Gone for today')

    @app.get('/suggest')
    def suggest(q: str = ''):
        """Names while you type, in both languages: words that start with it first, then what recipes use most"""
        q, got = key(q), {}
        if len(q) < 2:
            return JSONResponse([])
        for (name, _), i in k.aliases.items():
            if q in name:
                rank = (not name.startswith(q), -len(k.used_in.get(i, ())), name)
                got[i] = min(rank, got.get(i, rank))
        best = sorted(got, key=got.get)[:8]
        return JSONResponse([{'id': i, 'name': k.names[i], 'dutch': k.dutch[i], 'group': k.group[i], 'picture': c.pictures.url(i, c.look)} for i in best])
