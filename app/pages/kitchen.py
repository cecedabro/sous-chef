"""The kitchen: what is at home, where, and until when."""
import datetime as dt
import re
from dataclasses import dataclass

from fastapi import Form, HTTPException, Request
from fastapi.responses import JSONResponse

from engine.matching import key
from engine.words import FROZEN, pieces
from ..logic import nudges
from ..logic.find import FREE
from ..logic.kitchen import LEVELS, PLACES

NOT_COLD = {'potato', 'sweet-potato', 'onion', 'garlic', 'tomato', 'banana', 'avocado', 'pineapple', 'mango', 'melon', 'pumpkin', 'lemon', 'lime', 'orange', 'grapefruit', 'mandarin',
            'cucumber', 'zucchini', 'eggplant', 'bell-pepper'}              # Voedingscentrum: these keep better outside the fridge
PARTS = ('fridge', 'freezer', 'pantry', 'spices')                           # how the page shows it. In the kitchen itself, the last two are the cupboard
SHOW = {'days': 'Days until spoiled', 'amount': 'Amount', 'added': 'Date added', 'used': 'Last used'}
SORT = {'days': ('Spoils', 'soonest first'), 'name': ('Name', 'A to Z'), 'amount': ('Amount', 'low first'), 'added': ('Added', 'newest first'), 'used': ('Last used', 'longest ago')}
START = ('salt', 'black-pepper', 'olive-oil', 'butter', 'egg', 'milk', 'onion', 'garlic', 'potato', 'rice', 'pasta', 'flour', 'sugar', 'cheese', 'bread', 'canned-tomato')
FROZEN_DAYS = 92                                                           # Voedingscentrum: 3 months or longer at -18 °C, it depends on the food. After that the taste goes, not the safety
FROZEN_SOURCE = 'https://www.voedingscentrum.nl/Assets/Uploads/voedingscentrum/Documents/Professionals/Pers/Factsheets/Factsheet%20Bewaren%20van%20voedsel_Voedingscentrum_mei%202016.pdf'
LEFT_DAYS = 2                                                              # Voedingscentrum: eat leftovers within 2 days
MOST = 60                                                                  # names in one go


def place_of(k, ingredient):
    """Where a new thing goes until you say something else"""
    storage = k.storage[ingredient]
    if ingredient.startswith('canned-'):
        return 'cupboard'
    if storage == 'fresh':
        return 'cupboard' if NOT_COLD & set(k.family(ingredient)) else 'fridge'
    return storage if storage in ('fridge', 'freezer') else 'cupboard'


MONTHS = {m: n for n, some in enumerate(('jan januari january', 'feb februari february', 'mar mrt maart march', 'apr april', 'mei may', 'jun juni june', 'jul juli july', 'aug augustus august',
                                         'sep sept september', 'okt oct oktober october', 'nov november', 'dec december'), 1) for m in some.split()}
UNTIL = r'(?:(?P<till>tot(?: en met)?|t/m|until|till|use by|best before|tht|tgt)\s+)?'
DATE = re.compile(rf'(?i)\s+{UNTIL}(?:(?P<word>vandaag|today|morgen|tomorrow|overmorgen)|(?P<day>\d{{1,2}})(?:\s*(?P<sign>[-/.])\s*(?P<nr>\d{{1,2}})(?:[-/.](?P<year>\d{{4}}))?|\s+(?P<month>{"|".join(MONTHS)})\.?))$')


def with_date(text, today):
    """'zalm tot 29-12' -> ('zalm', 2026-12-29). No date, or no real one: (text, None). "lemon 1/2" is half a lemon."""
    m = DATE.search(text)
    if not m or (m['sign'] in ('/', '.') and not m['till'] and not m['year']):
        return text, None
    if m['word']:
        return text[:m.start()], today + dt.timedelta(days={'vandaag': 0, 'today': 0, 'overmorgen': 2}.get(m['word'].lower(), 1))
    month = int(m['nr']) if m['nr'] else MONTHS[m['month'].lower()]
    found = []
    for year in [int(m['year'])] if m['year'] else [today.year - 1, today.year, today.year + 1]:
        try:
            found.append(dt.date(year, month, int(m['day'])))
        except ValueError:
            pass
    return (text[:m.start()], min(found, key=lambda d: abs((d - today).days))) if found else (text, None)         # the nearest one


@dataclass(frozen=True)
class Food:
    """One thing on the page, with its four facts: the amount is in item"""
    item: object                                                           # what Kitchen.stock() gives
    days: int | None                                                       # until its date, below 0 = passed
    added: int | None                                                      # days ago
    used: int | None                                                       # days ago you last cooked with it. None: not yet


def add(app, c):
    k, kitchen = c.k, c.kitchen

    def parts():
        """{part: [Food]}, in the order he chose. Not chosen yet: what must go first in front"""
        today, dates, out = kitchen.today(), kitchen.dates(), {p: [] for p in PARTS}
        for i, item in kitchen.stock().items():
            part = item.place if item.place != 'cupboard' else 'spices' if k.group[i] in ('spice', 'herb') else 'pantry'
            when = dates.get(i)
            out[part].append(Food(item, item.days(today), when and (today - when.added).days, when and when.used and (today - when.used).days))
        first = {'days': lambda x: (x.days is None, x.days or 0), 'name': lambda x: (), 'amount': lambda x: ({'low': 0, 'medium': 1}.get(x.item.level, 2),), 'added': lambda x: (x.added is None, x.added or 0),
                 'used': lambda x: (x.used is not None, -(x.used or 0))}[look()['sort']]
        for some in out.values():
            some.sort(key=lambda x: (*first(x), k.names[x.item.ingredient]))
        return out

    def look():
        """What stands with each food, and the order"""
        kept = kitchen.get('kitchen_view', {})          # not 'look': up to 0.5.0 that held the art style, a word
        return dict(show=[x for x in SHOW if x in kept.get('show', SHOW)], sort=kept.get('sort') if kept.get('sort') in SORT else 'days')

    @app.post('/look')
    def set_look(show: list[str] = Form([]), sort: str = Form(''), back: str = Form('/')):
        kitchen.set('kitchen_view', dict(show=[x for x in SHOW if x in show], sort=sort if sort in SORT else 'days'))
        return c.go(back)

    def left_over():
        """[(what is left, days old)] of the last days. When its meal is taken back, it is gone too."""
        logged, today = {m['id'] for m in kitchen.meals(LEFT_DAYS + 5)}, kitchen.today()
        return [(x, (today - dt.date.fromisoformat(x['day'])).days) for x in kitchen.get('leftovers', []) if x['meal'] in logged]

    @app.post('/leftover')
    def leftover(meal: int = Form(...), eaten: float = Form(0)):
        """You ate (a part of) it, or it is gone"""
        some = kitchen.get('leftovers', [])
        x = next((x for x in some if x['meal'] == meal), None)
        if not x or not 0 <= eaten <= x['portions']:
            raise HTTPException(400)
        rest, batch = x['portions'] - eaten if eaten else 0, None
        if eaten:
            batch, _ = kitchen.cooked(x['recipe'], x['title'], kitchen.eaten(meal), [], eaten, x['serves'], leftovers=True)
        batch = kitchen.set_leftovers([dict(y, portions=rest) if y is x else y for y in some if y is not x or rest > 0], batch)
        return c.go('/', f"Logged: {x['title']}" if eaten else 'Gone', batch)

    @app.post('/others')
    def others(dish: list[str] = Form([]), never: str = Form(''), back: str = Form('/')):
        """Three other dinners for today. never: this one dish, for always"""
        if never in c.finder.info:
            kitchen.set('never_dish', sorted({*kitchen.get('never_dish', []), never}))
            return c.go(back, f'You will not see {c.finder.info[never]["title"]} here again')
        day, old = kitchen.today().isoformat(), kitchen.get('shown', {})
        seen = {*(old['dishes'] if old.get('day') == day else ()), *(d for d in dish if d in c.finder.info)}
        kitchen.set('shown', dict(day=day, dishes=sorted(seen)))
        if not c.tonight.picks(kitchen, c.mine, c.soon()):
            kitchen.set('shown', {})
            return c.go(back, 'That was everything for what you have at home. Here are the first ones again')
        return c.go(back)

    def mix_of_today():
        """A spice mix with amounts, of which you miss one thing at most -> (mix, its id, what you miss) or None. Another one every day."""
        home, avoid, some = c.finder.home(kitchen.stock()), c.finder.avoid(kitchen), []
        for x, m in c.mixes.items():
            if len(m.items) >= 3 and all(m.items.values()) and c.for_a_jar(m) and not any(map(avoid, m.items)):
                miss = [i for i in m.items if i not in FREE and not c.finder.at_home([i], home)]
                if len(miss) <= 1:
                    some.append((m, x, miss))
        return some[kitchen.today().toordinal() % len(some)] if some else None

    @app.get('/')
    def home(request: Request):
        stock, today = kitchen.stock(), kitchen.today()
        nudge = None if not stock or kitchen.get('nudge_off') == today.isoformat() else nudges.of_the_day(k, c.finder, kitchen, c.cuisines_of)
        tonight = c.tonight.picks(kitchen, c.mine, c.soon()) if len(stock) >= 5 else []
        if tonight and nudge and nudge['kind'] in ('use_soon', 'new_cuisine'):                       # the three dinners say that already
            nudge = None
        again = [w.strip() for w in request.query_params.get('again', '')[:200].split(',') if w.strip()]
        meant = {w: g for w in again if (g := c.words.guess(w))}
        if nudge and 'picture' not in nudge and nudge['link'].startswith('/recipe/'):
            nudge['picture'] = next(iter(c.faces(nudge['link'].removeprefix('/recipe/'), 1)), None)
        passed = [i for i, x in stock.items() if x.date_kind == 'use_by' and x.days(today) is not None and x.days(today) < 0]
        listed = {x['ingredient'] for x in kitchen.shopping()}
        return c.show(request, 'kitchen', going=c.going(), mix=mix_of_today(), long_frozen=[i for i, day in kitchen.frozen_since().items() if (today - day).days > FROZEN_DAYS], frozen_source=FROZEN_SOURCE, tonight=tonight, meant=meant, left=left_over(), cooked_today=any(m['day'] == today.isoformat() for m in kitchen.meals(1)), parts=parts(), look=look(), shows=SHOW, sorts=SORT, chosen=chosen if (chosen := request.query_params.get('in')) in PARTS else '', stock=stock, nudge=nudge, passed=passed, start=START,
                      low=[i for i, x in stock.items() if x.level == 'low' and i not in listed])

    @app.post('/stock')
    def put(ingredient: str = Form(''), name: list[str] = Form([]), level: str = Form('have'), place: str = Form(''),
            date: str = Form(''), date_kind: str = Form(''), back: str = Form('/'), rest: str = Form('')):
        """One ingredient by its id, or several by name: "zalm tot 29-12, lemon, eggs". rest: words from last time that are still not understood"""
        if level not in LEVELS or (place and place not in PLACES) or date_kind not in ('', 'use_by', 'best_before'):
            raise HTTPException(400)
        written = [ingredient] if ingredient else pieces('\n'.join(name))[:MOST]
        dated = [(n, *(with_date(n, kitchen.today()) if not ingredient else (n, None))) for n in written]
        found = [(n, c.by_name(bare), on) for n, bare, on in dated]
        batch, stock = None, kitchen.stock()
        for typed, i, on in found:
            if not i:
                continue
            old = stock.get(i)
            where = place or ('freezer' if FROZEN.search(typed) else old.place if old else place_of(k, i))
            keep = old and not (date or on) and not (place and level == "have")                                                       # the old pack is still there: its date counts until it is gone
            until, kind = (old.date, old.date_kind) if keep else (on.isoformat() if on else date or None, date_kind or ('use_by' if on and k.group[i] in ('meat', 'fish') else 'best_before'))
            try:
                batch = kitchen.put(i, level, where, until, kind, batch)
            except ValueError:
                raise HTTPException(400, 'That is not a date')
        until = {i: on for _, i, on in found if i and on} or ({ingredient: dt.date.fromisoformat(date)} if ingredient and date else {})
        done = list(dict.fromkeys(k.names[i] + (f' (until {until[i].day} {until[i]:%B})' if i in until else '') for _, i, _ in found if i))
        unknown = [n for n, i, _ in found if not i]
        word = {'have': 'in your kitchen', 'medium': 'in your kitchen, a medium amount', 'low': 'running low', 'gone': 'gone'}[level]
        said = f"{', '.join(done[:6])}{' and more' if len(done) > 6 else ''}: {word}. " if done else ''
        if done and not kitchen.get('told_amounts', False) and any(re.search(r'\d', bare) for _, bare, _ in dated):
            said += 'The app keeps what you have, not how much. '
            kitchen.set('told_amounts', True)
        dates = [(k.names[i], dt.date.fromisoformat(stock[i].date)) for n, i, on in found if i in stock and stock[i].date and not (on or date or ingredient) and level == 'have']
        said += ''.join(f'The {name} still has the date of the old pack, {d.day} {d:%B}. Tap it to change that. ' for name, d in dates[:2])
        still = [w.strip() for w in rest.split(',') if w.strip()][:MOST]
        return c.go(back, (said + c.unknown(unknown)).strip(), batch, ', '.join([*unknown, *still])[:200])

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
        return JSONResponse([{'id': i, 'name': k.names[i], 'dutch': k.dutch[i], 'group': k.group[i], 'picture': c.pictures.url(i)} for i in best])
