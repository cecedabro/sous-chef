"""Finding a dish, the exact recipes with a time plan, ideas, and the AI box."""
import asyncio
import dataclasses
import re

from fastapi import Form, HTTPException, Request
from fastapi.responses import JSONResponse

from engine import baking, cooking, dutch, ideas, questions
from engine.matching import words
from engine.tools import TOOLS
from ..logic.find import ANY_MEAT
from ..logic.kitchen import PER_100, PER_SERVING
from ..logic.helper import Helper, Off
from ..logic.search import Search
from .filter import ART, EFFORT, MINUTES, Chooser

SHOWN = 24


def add(app, c):
    k, kitchen, finder, safety = c.k, c.kitchen, c.finder, c.safety
    chooser, busy, search_box = Chooser(c), asyncio.Lock(), Search(finder)

    @app.get('/cook')
    def cook(request: Request, page: int = 1, open: str = '', edit: str = ''):
        choice, strange = chooser.read(request.query_params, kitchen)
        q, stock, wish = choice.q, kitchen.stock(), choice.wish
        said = search_box.read(q, exact=bool(request.query_params.get('exact')))
        out, no_allergens, unknown, rest, want, either = list(said.out), list(said.allergens), list(said.unknown), list(said.words), list(said.want), said.either
        if said.tags:                                                          # what is a filter becomes one: "vegan curry" -> curry, with Vegan on
            q = said.left
        wish = dataclasses.replace(wish, cuisine=wish.cuisine or said.tag('cuisine') or (), diet=said.tag('diet') or wish.diet, minutes=said.tag('minutes') or wish.minutes, effort=wish.effort or said.tag('effort') or (), dish=said.tag('dish') or wish.dish)
        meal = said.tag('meal') if said.tag('meal') is not None and choice.meal == 'dinner' else choice.meal
        choice = dataclasses.replace(choice, wish=wish, q=q, meal='' if said.only else meal)
        wish = dataclasses.replace(wish, allergies=(*wish.allergies, *no_allergens))
        shown = SHOWN * max(1, min(page, 20))

        def search(text, meal, want=want, wish=wish, names=said.names, named_only=said.only):
            asked = dict(want=want, text=' '.join(text), soon=c.soon(), either=either, meal=meal, names=names, named_only=named_only)
            some = c.filters.find(stock, wish, **asked)
            hits, sure = [h for h in some.hits if not (out and finder.has_any(h.id, out))], None
            if some.unsure:                                                    # what surely fits comes first, what we do not know after it
                sure = {h.id for h in c.filters.find(stock, dataclasses.replace(wish, maybe=()), **asked).hits}
                hits.sort(key=lambda h: h.id not in sure)
            return dataclasses.replace(some, hits=tuple(hits), unsure=sum(h.id not in sure for h in hits) if sure is not None else 0)

        note = ''
        leaves = ['meat' if i in ANY_MEAT else k.names[i] for i in out] + [a for a in no_allergens if a not in {k.names[i] for i in out}]
        if leaves:
            note = f"Without {', '.join(leaves)}, as far as we can read. For an allergy: set it in Me, and always read the labels."
        if unknown:
            note = f"We do not know \"{' '.join(unknown)}\", so we could NOT leave that out." + (' ' + note if note else '')
        if said.corrected:
            note = f"Showing \"{', '.join(now for _, now in said.corrected)}\" for \"{', '.join(was for was, _ in said.corrected)}\". {note}".strip()
        only = said.only
        some, seek = search(rest, choice.meal), (want, rest)                   # seek: what the numbers in the filter count too
        if only and not some.hits:                                             # your filters leave nothing of that dish: look wider
            only, some = False, search(rest, choice.meal, named_only=False)
        if q and len(some.hits) < 3 and choice.meal:                       # somebody who types "cake" wants cake
            every = search(rest, '', named_only=only)
            if len(every.hits) > len(some.hits):
                some, choice = every, dataclasses.replace(choice, meal='')
        if want and not some.hits:                                         # no dish says "canned tuna", but many say tuna
            wider = [k.family(i)[1] if len(k.family(i)) > 1 else i for i in want]
            if wider != want and (every := search(rest, '', wider, names=(), named_only=False)).hits:
                seek = (wider, rest)
                some, choice, note = every, dataclasses.replace(choice, meal=''), f"{note} No dish with {' and '.join(k.names[i] for i in want)}, so these have {' and '.join(k.names[i] for i in wider)}."
        if want and rest and not some.hits:
            seek, choice = (want, ()), dataclasses.replace(choice, meal='')
            some, note = search((), ''), f"{note} No dish has \"{' '.join(rest)}\" in its name, so these are all dishes with the food you named."
        if len(want) == 1 and not rest and (way := next(iter(finder.homemade.ways(want[0])), None)) and way.recipe.startswith('own/'):
            first = [h for h in search(words(way.title), '', want=(), names=(), named_only=False).hits if h.id == way.recipe]      # "pizza dough": how to make it, before the dishes with it. Only when it passes your filters
            some = dataclasses.replace(some, hits=(*first, *(h for h in some.hits if h.id != way.recipe)))
        if said.stop:                                                          # "penut free": rather no dishes than ones with what you do not want
            some = dataclasses.replace(some, hits=(), unsure=0)
            note = 'We are not sure what you want to leave out, so we show no dishes. Say it again, or set it in Me.'
        other = ''
        if not some.hits and not said.stop:                                    # a way on: the same without one of the words that became a filter
            for tag, empty in (('minutes', 0), ('meal', ''), ('cuisine', ()), ('diet', '')):
                for t in (t for t in said.tags if t.name == tag and t.word and not other):
                    if search(rest, '' if tag == 'meal' else choice.meal, wish=dataclasses.replace(wish, **({} if tag == 'meal' else {tag: empty}))).hits:
                        other = ' '.join(re.sub(rf'(?i)\b{re.escape(t.word)}(?!\w)', ' ', said.typed).split())
        asked = chooser.query(choice, kitchen) or page > 1
        typed = dict(allergies=tuple(dict.fromkeys((*choice.wish.allergies, *no_allergens))))       # "without nuts" in the search box counts for the numbers too
        look = lambda w: search(seek[1], choice.meal, seek[0], wish=dataclasses.replace(w, **typed), named_only=only)
        numbers = None if out or said.stop else c.filters.counts(stock, dataclasses.replace(choice.wish, **typed), steps=MINUTES, **{n: x for n, x in (('want', seek[0]), ('text', ' '.join(seek[1])), ('either', either), ('meal', choice.meal), ('names', said.names), ('named_only', only)) if x})      # only what is asked: then it is the same question as Filters.warm() at the start. What must go first changes the order, not the number. "without onion" in the search box is no filter: then no numbers, rather than wrong ones
        tonight = c.tonight.picks(kitchen, c.mine, c.soon()) if len(stock) >= 5 and not asked else []
        meant = said.meant or other or (c.words.guess(q) if q and not some.hits and not said.stop else None)
        return c.show(request, 'cook', meant=meant, tonight=tonight, going=c.going(), saved=len(kitchen.saved()), q=q, want=want, either=either, note=note, hits=some.hits[:shown] if asked or stock or c.me.guest else (), total=len(some.hits), sure=len(some.hits) - some.unsure, stock=stock, asked=asked,
                      more=chooser.url(choice, kitchen, page=page + 1) if len(some.hits) > shown else None, f=chooser.view(choice, kitchen, open, some, edit, strange, look, numbers), on_card=lambda h: chooser.on_card(h, wish),
                      exact=c.exact, cuisines_of=c.cuisines_of, times=finder.minutes, effort_of=c.filters.effort, efforts=EFFORT)

    @app.post('/cook/pick')
    async def pick(request: Request):
        """Keep what is chosen now as a quick pick of your own, change one, or throw one away"""
        form = await request.form()
        choice, _ = chooser.read(form, kitchen)
        name, old, keep = form.get('pick-name', '')[:200], form.get('pick-old') or None, form.getlist('pick-keep')
        if form.get('pick-do') == 'drop':
            kitchen.drop_pick(old)
            return c.go(chooser.url(choice, kitchen), f'{old} is gone')
        was = kitchen.picks().get(old)
        choices = {n: x for n, x in was['choices'].items() if n in keep or n == 'maybe'} if was else c.filters.choices(choice.wish, kitchen, only=keep)
        again = lambda why: c.go(chooser.url(choice, kitchen, open='new', edit=old), why, again=name)
        if not {*choices} - {'maybe'}:
            return again('Tick at least one thing to keep')
        try:
            kitchen.save_pick(name, choices, form.get('pick-art') if form.get('pick-art') in ART else ART[0], old)
        except ValueError as e:
            return again(str(e).capitalize())
        return c.go(chooser.url(choice, kitchen), f"Kept: {' '.join(name.split())}")

    @app.post('/cook/standard')
    async def standard(request: Request):
        """What is chosen now becomes your standard in Me: the diet, the numbers for one serving, what you do not like, or your tools. Allergies only change in Me"""
        form = await request.form()
        choice, _ = chooser.read(form, kitchen)
        what, wish = form.get('keep'), choice.wish
        if what == 'diet':
            kitchen.set_diet(wish.diet)
        elif what == 'without':
            for i in kitchen.dislikes():
                kitchen.dislike(i, i in wish.without)
            for i in wish.without:
                kitchen.dislike(i)
        elif what == 'per_serving':
            kitchen.set_per_serving({n: wish.per_serving.get(n, (None, None)) for n in PER_SERVING})
        elif what == 'per_100':
            kitchen.set_per_100({n: wish.per_100.get(n, (None, None)) for n in PER_100})      # a vitamin cannot be a standard
        elif what == 'tools':
            kitchen.set_tools({t: wish.tools.get(t, True) for t in TOOLS})
        else:
            raise HTTPException(400)
        return c.go(chooser.url(choice, kitchen, open={'diet': 'diet', 'per_serving': 'nutrition', 'per_100': 'nutrition', 'without': 'allergies', 'tools': 'effort'}[what]), 'This is your standard now')

    @app.post('/ask')
    async def ask(question: str = Form(...)):
        if busy.locked():
            return JSONResponse({'off': 'The AI is still working on your last question.'})
        async with busy:
            try:
                out = await Helper(k, finder, safety, c.methods, kitchen, c.send).ask(question)
            except Off as e:
                return JSONResponse({'off': str(e)})
        idea = None
        if out['proposal']:
            n = kitchen.save_idea(question[:1000], out['proposal'])
            idea = {'id': n, 'title': out['proposal']['title'], 'why': out['proposal']['why']}
        return JSONResponse({'answer': out['answer'], 'removed': out['removed'], 'cards': [{'id': r, 'title': k.titles[r]} for r in out['cards']], 'idea': idea})

    @app.get('/idea/{n}')
    def idea(request: Request, n: int):
        d = kitchen.idea(n) if 0 < n < 2**31 else None
        if not d:
            raise HTTPException(404)
        return c.show(request, 'idea', d=d, title={s['id']: s['id'].replace('-', ' ') for s in d['steps']})

    @app.get('/surprise/{i}')
    def surprise(request: Request, i: str, n: int = 0):
        c.known(i)
        n = n or kitchen.today().toordinal()                                  # another first idea every day
        return c.show(request, 'surprise', i=i, n=n, x=ideas.surprise(k, i, n) if i in k.used_in else None)

    # ---- bread and other exact recipes
    @app.get('/exact/{name}')
    def exact_page(request: Request, name: str, ready: str = ''):
        r = c.exact.get(name)
        if not r:
            raise HTTPException(404)
        moments, unknown = baking.plan(r)
        end, at = max(m.end for m in moments), None
        if re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', ready):
            hours, mins = map(int, ready.split(':'))
            at = hours * 60 + mins - end
        return c.show(request, 'exact', r=r, name=name, d=baking.dough(k, r), moments=moments, unknown=unknown, at=at, ready=ready, clock=clock,
                      later=max(m.longest for m in moments) - end, safe=safety.check(r, kitchen.get('vulnerable', False)),
                      advice=cooking.check(k, r), beside=questions.at_the_same_time(r))


def clock(minute):
    day, m = divmod(round(minute), 1440)
    return f"{m // 60:02d}:{m % 60:02d}" + (' the day before' if day < 0 else '')
