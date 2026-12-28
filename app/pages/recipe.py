"""One recipe: its amounts, what you need, the numbers and where they come from, the steps, and what you save and cook."""
import dataclasses
import datetime as dt
import re

from fastapi import Form, HTTPException, Request
from fastapi.responses import JSONResponse

from engine.amounts import state_of
from engine.recipe_text import servings, times
from engine.scale import scale, scale_step
from engine.tools import TOOLS, VESSELS
from ..logic import goals
from ..logic.filters import Breakdown
from ..logic.find import FREE
from ..logic.tonight import LESSONS, lesson_for, named

FIRST = ('energy-kcal', 'protein', 'carbohydrate', 'fat')                      # at once
MORE = {'More of these': ('fibre', 'sugars', 'fat-saturated', 'salt'),          # behind one tap
        'Minerals': ('iron', 'calcium', 'magnesium', 'potassium', 'zinc', 'selenium', 'iodine', 'phosphorus'),
        'Vitamins': ('vitamin-a', 'vitamin-b1', 'vitamin-b2', 'vitamin-b3', 'vitamin-b6', 'folate', 'vitamin-b12', 'vitamin-c', 'vitamin-d', 'vitamin-e', 'vitamin-k1')}


def add(app, c):
    k, kitchen, finder, safety = c.k, c.kitchen, c.finder, c.safety

    def line_state(line, stock, home):
        """-> (what the page says, the thing at home, the thing at home it can be made from)"""
        if not line.sure or not line.options:
            return 'unsure', None, None
        if FREE & set(line.options):
            return 'free', None, None
        mine = finder.at_home(line.options, home)
        if mine:
            return 'low' if stock[mine].level == 'low' else 'have', mine, None                # medium is at home
        maybe = finder.maybe(line.options, stock)
        return ('maybe', None, maybe) if maybe else ('missing', None, None)

    def recipe_lines(lines, stock, x, recipe):
        """The ingredients as the page shows them: x times as much, and what is at home"""
        home, out = finder.home(stock), []
        for line, weight in lines:
            state, mine, maybe = line_state(line, stock, home)
            says_weight = re.search(r'\d\s*(?:g|kg|grams?|kilos?)\b', line.text)
            ways = finder.homemade.ways(line.options[0], on=recipe) if line.sure and line.options else []
            out.append(dict(text=scale(line.text, x), way=ways[0] if ways else None, state=state, options=line.options if line.sure else (), home=mine, maybe=maybe, weight=weight,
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

    def needs(r):
        """The machines and pans that matter -> [[names, one of them is enough], ...], and those that are only handy"""
        must, some, handy = [], {}, []
        for all_, found in ((TOOLS, k.recipe_tools.get(r)), (VESSELS, k.recipe_vessels.get(r))):
            for n in found or ():
                name = all_[n.tool]['en']
                handy.append(name) if n.need == 'optional' else some.setdefault((all_ is TOOLS, n.one_of), []).append(name) if n.need == 'one of' else must.append([name])
        return must + list(some.values()), handy

    def nutrition(r, x, chosen, portion=False):
        """What the page shows of the numbers. The engine counts. 100 g when we know what the dish weighs, else one serving or the whole dish.
        portion: you asked for one serving. A share of a day stands only with a serving: 100 g is nobody's day"""
        counted, you, hundred = k.recipe_servings[r], kitchen.about(), c.filters.per_100(r, kitchen.about())
        if not counted.per:
            return dict(why=counted.why)
        both = hundred.known and counted.per == 'serving'
        per = '100 g' if hundred.known and not (portion and both) else counted.per
        whole = per == 'dish'                                                  # only this one grows with x
        times_ = x if whole else 1
        one = c.filters.serving(r, you) if per == 'serving' else None
        parts = hundred.parts if per == '100 g' else c.filters.whole_dish(r) if whole else one.parts
        day = {s.id: s for s in goals.shares(counted, k.nutrients, you)} if one else {}
        value = lambda n: dict(id=n, name=parts[n].name, amount=parts[n].amount * times_, unit=parts[n].unit, complete=parts[n].complete, about=per == '100 g', share=day.get(n))
        known = {n for n in parts if parts[n].amount is not None}
        out = dict(per=per, both=both, doubt=one.doubt if one else '', what=hundred.says if per == '100 g' else '', left_out='; '.join(hundred.because) if per == '100 g' else '', no_100=hundred.because[0] if not hundred.known else '', first=[value(n) for n in FIRST if n in known], more={title: [value(n) for n in some if n in known] for title, some in MORE.items()},
                   unknown=[k.nutrients[n][0] for some in MORE.values() for n in some if n not in known], open=any(chosen in some for some in MORE.values()),
                   pieces=(counted.pieces, counted.piece, [(k.nutrients[n][0], counted.whole[n][0] / counted.pieces, k.nutrients[n][2]) for n in FIRST[:2] if counted.whole[n][0] is not None]) if counted.per == 'dish' and counted.pieces else None)
        bowl = c.filters.normal_portion(r)                                     # stays the same when you make more
        if bowl:
            out |= dict(portion=bowl, portion_first=[(bowl.parts[n].name, bowl.parts[n].amount, bowl.parts[n].unit, bowl.parts[n].complete) for n in FIRST if n in bowl.parts and bowl.parts[n].amount is not None])
        found = c.filters.breakdown(r, chosen, per if per == '100 g' else '') if chosen in known else None
        if found:
            out |= dict(chosen=value(chosen), without=found.without, hardly=list(dict.fromkeys(g.name for g in found.gives if g.share < 1)),
                        gives=[dataclasses.replace(g, amount=g.amount * times_, grams=g.grams * times_) for g in found.gives if g.share >= 1])
        return out | dict(says=Breakdown.says)

    @app.get('/recipe/{r:path}')
    def recipe(request: Request, r: str, x: float = 0, value: str = '', per: str = ''):
        """x: how many times the recipe. Not said: as you were cooking it, or for as many people as you cook for. value: the number that you tapped. per=portion: the numbers of one serving, not of 100 g"""
        if r not in finder.info:
            raise HTTPException(404)
        page, stock, busy = finder.page(r), kitchen.stock(), kitchen.progress(r)
        serves, people = k.recipe_servings[r].servings or servings(page['servings']), kitchen.get('people', 0)
        x = x if 0 < x <= 20 else busy['factor'] if busy else min(20, people / serves) if serves and people else 1
        ingredients = [l.options[0] for l, _ in page['lines'] if l.sure and l.options]
        lesson = lesson_for(k, page['steps'], ingredients, kitchen.learned())
        things = {n[f] for i in ingredients for f in k.family(i) for n in (k.names, k.dutch)}
        steps = [(h, scale_step(t, x, things)) for h, t in page['steps']]
        care = safety_of([l for l, _ in page['lines']], kitchen.get('vulnerable', False), page['steps'], page['language'])
        return c.show(request, 'recipe', p=page, steps=steps, lesson=lesson, lines=recipe_lines(page['lines'], stock, x, r), times=times,
                      care=care, bad=finder.allergens(r, c.mine), mine=c.mine, fits=[d for d in ('vegan', 'vegetarian') if finder.fits(r, d)][:1],
                      food=nutrition(r, x, value, per == 'portion'), sv=serves, x=x, needs=needs(r), busy=busy, kept=r in {s['recipe'] for s in kitchen.saved()},
                      planned=r in {p['recipe'] for p in kitchen.plan()}, today=kitchen.today().isoformat(), cuisines=c.cuisines_of.get(r, []),
                      exact=next((n for n, e in c.exact.items() if e.source == r), None))

    @app.get('/saved')
    def saved(request: Request):
        """The recipes you saved, the newest first"""
        return c.show(request, 'saved', dishes=[x for x in kitchen.saved() if x['recipe'] in finder.info], times=finder.minutes, cuisines_of=c.cuisines_of)

    @app.post('/save')
    def save(recipe: str = Form(...), off: str = Form(''), back: str = Form('/cook')):
        if off:                                                                # also one that is no longer in the catalogue
            kitchen.unsave_recipe(recipe)
            return c.go(back, 'No longer saved')
        if recipe not in finder.info:
            raise HTTPException(404)
        kitchen.save_recipe(recipe, k.titles[recipe])
        return c.go(back, 'Saved. You find it in Cook')

    @app.post('/cooking/tick')
    def tick(recipe: str = Form(...), step: int = Form(...), on: str = Form(''), x: float = Form(1)):
        """One step done, or not done after all. For the script: a small answer, no page"""
        steps = len(finder.page(recipe)['steps']) if recipe in finder.info else 0
        if not (1 <= step <= steps and 0 < x <= 20):
            raise HTTPException(400)
        now = kitchen.tick(recipe, k.titles[recipe], steps, step, on=bool(on), factor=x)
        return JSONResponse({'done': now['done'] if now else []})

    @app.post('/cooking/stop')
    def stop(recipe: str = Form(...), back: str = Form('/')):
        kitchen.stop(recipe)
        return c.go(back, 'Forgotten. The next time you start at step 1')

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
