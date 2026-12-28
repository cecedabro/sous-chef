"""Finding a dish, one recipe, the exact recipes with a time plan, ideas, and the AI box."""
import asyncio
import dataclasses
import datetime as dt
import re

from fastapi import Form, HTTPException, Request
from fastapi.responses import JSONResponse

from engine import baking, cooking, dutch, ideas, questions
from engine.amounts import state_of
from engine.matching import words
from engine.recipe_text import servings, times
from engine.scale import scale, scale_step
from engine.tools import TOOLS
from ..logic import goals
from ..logic.find import ANY_MEAT, FREE
from ..logic.kitchen import PER_SERVING
from ..logic.tonight import LESSONS, lesson_for, named
from ..logic.helper import Helper, Off
from .filter import ART, EFFORT, Chooser

SHOWN = 24
MOST_KCAL = 2500                        # in one portion: then we read an amount wrongly
MOST_SALT = 10                          # grams in one portion: then it is the brine, or an amount we read wrongly
BONES = {'mussel', 'clam', 'oyster', 'cockle', 'scallop', 'crab', 'lobster', 'chicken', 'turkey', 'duck', 'goose', 'veal-bone', 'beef-bone'}      # weighed with shell or bones: says little about for how many
PORTION = 150                           # grams of raw meat or fish for one person: our own round number, only used when the recipe does not say for how many it is


def add(app, c):
    k, kitchen, finder, safety = c.k, c.kitchen, c.finder, c.safety
    chooser, busy = Chooser(c), asyncio.Lock()

    @app.get('/cook')
    def cook(request: Request, page: int = 1, open: str = '', edit: str = '', part: str = ''):
        choice, strange = chooser.read(request.query_params, kitchen)
        q, stock, wish = choice.q, kitchen.stock(), choice.wish
        text, out, no_allergens, unknown = finder.without(q)
        diet = next((d for w, d in dutch.WORDS['diets'].items() if re.search(rf'(?i)\b{w}\b', text)), '')
        want, rest, either = finder.read(re.sub(rf"(?i)\b(?:{'|'.join(dutch.WORDS['diets'])})\b", ' ', text) if diet else text)
        if diet:                                                               # what is a filter becomes one: "vegan curry" -> curry, with Vegan on
            q = re.sub(r'\s+', ' ', re.sub(rf"(?i)\b(?:{'|'.join(dutch.WORDS['diets'])})\b", ' ', q)).strip()
        cuisine = ()
        for w in rest:                                                         # "indiaas", "thai": a cuisine, not a word of the title
            typed = next((x for x in re.findall(r'\w+', text.lower()) if w in words(x)), w)
            if (found := dutch.cuisine(typed) or w) in k.every_cuisine and not cuisine and not wish.cuisine:
                cuisine, rest = (found,), [x for x in rest if x != w]
                q = re.sub(r'\s+', ' ', re.sub(rf'(?i)\b{re.escape(typed)}\b', ' ', q)).strip()
        wish = dataclasses.replace(wish, cuisine=wish.cuisine or cuisine, diet=diet or wish.diet)
        choice = dataclasses.replace(choice, wish=wish, q=q)
        wish = dataclasses.replace(wish, allergies=(*wish.allergies, *no_allergens))
        shown = SHOWN * max(1, min(page, 20))

        def search(text, meal, want=want, wish=wish):
            some = c.filters.find(stock, wish, want=want, text=' '.join(text), soon=c.soon(), either=either, meal=meal)
            hits, sure = [h for h in some.hits if not (out and finder.has_any(h.id, out))], None
            if some.unsure:                                                    # what surely fits comes first, what we do not know after it
                sure = {h.id for h in c.filters.find(stock, dataclasses.replace(wish, maybe=()), want=want, text=' '.join(text), soon=c.soon(), either=either, meal=meal).hits}
                hits.sort(key=lambda h: h.id not in sure)
            return dataclasses.replace(some, hits=tuple(hits), unsure=sum(h.id not in sure for h in hits) if sure is not None else 0)

        note = ''
        leaves = ['meat' if i in ANY_MEAT else k.names[i] for i in out] + [a for a in no_allergens if a not in {k.names[i] for i in out}]
        if leaves:
            note = f"Without {', '.join(leaves)}, as far as we can read. For an allergy: set it in Me, and always read the labels."
        if unknown:
            note = f"We do not know \"{' '.join(unknown)}\", so we could NOT leave that out." + (' ' + note if note else '')
        some = search(rest, choice.meal)
        if q and len(some.hits) < 3 and choice.meal:                       # somebody who types "cake" wants cake
            every = search(rest, '')
            if len(every.hits) > len(some.hits):
                some, choice = every, dataclasses.replace(choice, meal='')
        if want and not some.hits:                                         # no dish says "canned tuna", but many say tuna
            wider = [k.family(i)[1] if len(k.family(i)) > 1 else i for i in want]
            if wider != want and (every := search(rest, '', wider)).hits:
                some, choice, note = every, dataclasses.replace(choice, meal=''), f"{note} No dish with {' and '.join(k.names[i] for i in want)}, so these have {' and '.join(k.names[i] for i in wider)}."
        if want and rest and not some.hits:
            some, note = search((), ''), f"{note} No dish has \"{' '.join(rest)}\" in its name, so these are all dishes with the food you named."
        asked = chooser.query(choice, kitchen) or page > 1
        typed = dict(allergies=tuple(dict.fromkeys((*choice.wish.allergies, *no_allergens))))       # "without nuts" in the search box counts for the numbers too
        look = lambda w: search(rest, choice.meal, wish=dataclasses.replace(w, **typed))
        tonight = c.tonight.picks(kitchen, c.mine, c.soon()) if len(stock) >= 5 and not asked else []
        meant = c.words.guess(q) if q and not some.hits else None
        return c.show(request, 'cook', meant=meant, tonight=tonight, q=q, want=want, either=either, note=note, hits=some.hits[:shown] if asked or stock else (), total=len(some.hits), sure=len(some.hits) - some.unsure, stock=stock, asked=asked,
                      more=chooser.url(choice, kitchen, page=page + 1) if len(some.hits) > shown else None, f=chooser.view(choice, kitchen, open, some, edit, strange, look, part), on_card=lambda h: chooser.on_card(h, wish),
                      exact=c.exact, cuisines_of=c.cuisines_of, times=finder.minutes, effort_of=c.filters.effort, efforts=EFFORT)

    @app.post('/cook/pick')
    async def pick(request: Request):
        """Keep what is chosen now as a quick pick of your own, change one, or throw one away"""
        form = await request.form()
        choice, _ = chooser.read(form, kitchen)
        name, old, keep = form.get('pick-name', '')[:200], form.get('pick-old') or None, form.getlist('pick-keep')
        if form.get('pick-do') == 'drop':
            kitchen.drop_pick(old)
            return c.go(chooser.url(choice, kitchen, open='quick'), f'{old} is gone')
        was = kitchen.picks().get(old)
        choices = {n: x for n, x in was['choices'].items() if n in keep or n == 'maybe'} if was else c.filters.choices(choice.wish, kitchen, only=keep)
        again = lambda why: c.go(chooser.url(choice, kitchen, open='new', edit=old), why, again=name)
        if not {*choices} - {'maybe'}:
            return again('Tick at least one thing to keep')
        try:
            kitchen.save_pick(name, choices, form.get('pick-art') if form.get('pick-art') in ART else ART[0], old)
        except ValueError as e:
            return again(str(e).capitalize())
        return c.go(chooser.url(choice, kitchen, open='quick'), f"Kept: {' '.join(name.split())}")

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
        elif what == 'tools':
            kitchen.set_tools({t: wish.tools.get(t, True) for t in TOOLS})
        else:
            raise HTTPException(400)
        return c.go(chooser.url(choice, kitchen, open={'diet': 'diet', 'per_serving': 'nutrition', 'without': 'allergies', 'tools': 'effort'}[what]), 'This is your standard now')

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

    # ---- one recipe
    def line_state(line, stock, home):
        """-> (what the page says, the thing at home, the thing at home it can be made from)"""
        if not line.sure or not line.options:
            return 'unsure', None, None
        if FREE & set(line.options):
            return 'free', None, None
        mine = finder.at_home(line.options, home)
        if mine:
            return stock[mine].level, mine, None
        maybe = finder.maybe(line.options, stock)
        return ('maybe', None, maybe) if maybe else ('missing', None, None)

    def recipe_lines(lines, stock, x):
        """The ingredients as the page shows them: x times as much, and what is at home"""
        home, out = finder.home(stock), []
        for line, weight in lines:
            state, mine, maybe = line_state(line, stock, home)
            says_weight = re.search(r'\d\s*(?:g|kg|grams?|kilos?)\b', line.text)
            out.append(dict(text=scale(line.text, x), state=state, options=line.options if line.sure else (), home=mine, maybe=maybe, weight=weight,
                            grams=weight and weight.grams * x, estimate=weight and state != 'free' and not says_weight))
        return out

    def heated(ingredient, steps, language):
        """Does one step name it and heat it? In gravlax only the sauce is warm."""
        return any(named(k, ingredient, text) and any(c.methods.heat(m) != 'none' for m in c.methods.in_recipe('1. ' + text, language)) for _, text in steps)

    def safety_of(lines, weak, steps, language):
        """{what to do: why}, by our safety rules. A line that we understand by half counts too: rather one warning too many."""
        out = {}
        for line in lines:
            for i in line.options:
                out.update(safety.advice(i, weak, line.text, raw=not heated(i, steps, language)))
        return out

    def people_for(lines):
        """For how many it is, when the recipe is silent: by its meat and fish. None when we cannot tell."""
        grams = [w.grams if w else None for l, w in lines if l.sure and l.options and k.group[l.options[0]] in ('meat', 'fish') and not k.basics & set(k.family(l.options[0]))]
        if any(l.options[0] in BONES for l, _ in lines if l.sure and l.options):
            return None
        return min(20, max(1, round(sum(grams) / PORTION))) if grams and None not in grams and sum(grams) >= PORTION else None

    @app.get('/recipe/{r:path}')
    def recipe(request: Request, r: str, x: float = 0):
        """x: how many times the recipe. Not said: for as many people as you cook for"""
        if r not in finder.info:
            raise HTTPException(404)
        page, stock = finder.page(r), kitchen.stock()
        serves, people = servings(page['servings']), kitchen.get('people', 0)
        guess = None if serves else people_for(page['lines'])
        serves = serves or guess
        x = x if 0 < x <= 20 else min(20, people / serves) if serves and people and not guess else 1           # never by our own guess
        ingredients = [l.options[0] for l, _ in page['lines'] if l.sure and l.options]
        lesson = lesson_for(k, page['steps'], ingredients, kitchen.learned())
        things = {n[f] for i in ingredients for f in k.family(i) for n in (k.names, k.dutch)}
        steps = [(h, scale_step(t, x, things)) for h, t in page['steps']]
        food, counted, total, heavy = goals.of_recipe(k, page['lines'])
        thin = counted * 2 < total and not k.recipe_servings[r].per          # the engine knows better: salt and pepper may miss their weight
        brine = bool('salt' in food and food['salt'][1] / (serves or 4) > MOST_SALT)
        absurd = bool(serves and 'energy-kcal' in food and food['energy-kcal'][1] / serves > MOST_KCAL)
        shown = [(x, food[x]) for x in ('energy-kcal', 'protein', 'carbohydrate', 'fat', 'fat-saturated', 'fibre', 'salt') if x in food and not (x == 'salt' and brine)]
        care = safety_of([l for l, _ in page['lines']], kitchen.get('vulnerable', False), page['steps'], page['language'])
        return c.show(request, 'recipe', p=page, steps=steps, lesson=lesson, lines=recipe_lines(page['lines'], stock, x), times=times,
                      care=care, bad=finder.allergens(r, c.mine), mine=c.mine, fits=[d for d in ('vegan', 'vegetarian') if finder.fits(r, d)][:1],
                      food=shown, heavy=heavy, absurd=absurd, thin=thin, brine=brine, counted=counted, total=total, sv=serves, guess=guess, x=x,
                      planned=r in {p['recipe'] for p in kitchen.plan()}, today=kitchen.today().isoformat(), cuisines=c.cuisines_of.get(r, []),
                      exact=next((n for n, e in c.exact.items() if e.source == r), None))

    @app.post('/cooked')
    async def cooked(request: Request):
        form = await request.form()
        r = form.get('recipe', '')
        if r not in finder.info:
            raise HTTPException(404)
        try:
            eaten, serves = float(form.get('eaten') or 1), float(form.get('servings') or 0)
            left = float(form.get('left') or 0)
        except ValueError:
            raise HTTPException(400)
        if not (0 < eaten < 50 and 0 <= serves < 500):
            raise HTTPException(400)
        if serves and left > 0 and eaten + left > serves + .01:
            raise HTTPException(400, f'You ate {eaten:g} and {left:g} are left. That is more than the {serves:g} you made')
        day = form.get('day') or None
        try:
            x = float(form.get('x') or 1)                                   # how many times the recipe
            if not 0 < x <= 20:
                raise ValueError
            if day and dt.date.fromisoformat(day) > kitchen.today():
                raise ValueError
        except ValueError:
            raise HTTPException(400, 'That number or date cannot be right')
        page = finder.page(r)
        items = [(l.options[0], goals.on_the_plate(k, l, w) * x if w else None, state_of(l.text)) for l, w in page['lines'] if l.sure and l.options]
        used = [i for i in form.getlist('used') if i in k.names]
        batch, meal = kitchen.cooked(r, page['title'], items, used, eaten, serves or None, day)
        kitchen.remember(batch, r, form.get('lesson'))
        kitchen.drop_plan(r)
        if serves and 0 < left <= serves:
            kitchen.set_leftovers([*kitchen.get('leftovers', []), dict(meal=meal, recipe=r, title=page['title'], portions=left, serves=serves, day=day or kitchen.today().isoformat())], batch)
        if form.get('lesson') in LESSONS:
            kitchen.learn(form['lesson'], r, page['title'])
        return c.go('/week', f"Logged: {page['title']}", batch)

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
