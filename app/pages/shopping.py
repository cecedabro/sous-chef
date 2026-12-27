"""The plan for the coming days, and the shopping list. What you tick on the list goes into the kitchen."""
import re

from fastapi import Form, HTTPException, Request

from engine.amounts import grams
from engine.recipe_text import servings
from engine.scale import scale
from engine.words import pieces
from ..logic.find import FREE
from .kitchen import MOST, place_of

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


def add(app, c):
    k, kitchen, finder = c.k, c.kitchen, c.finder

    def rows():
        """The list, one row for each thing, with what each dish needs of it: [dict(ids, ingredient, text, needs, grams)]"""
        out = {}
        for x in kitchen.shopping():
            row = out.setdefault(x['ingredient'] or x['text'].lower(), dict(ids=[], ingredient=x['ingredient'], text=x['text'], needs=[], grams=0, typed=''))
            row['ids'].append(x['id'])
            if not x['recipe']:
                row['typed'] = x['amount']
                continue
            weight = grams(k, x['ingredient'], x['amount']) if x['ingredient'] and x['amount'] else None
            row['needs'].append((x['amount'], x['recipe'], k.titles.get(x['recipe'], '')))
            row['grams'] = row['grams'] + weight.grams if weight and row['grams'] is not None else None      # one unknown amount: no total
        return list(out.values())

    @app.get('/shopping')
    def page(request: Request):
        """In the order of the shop: everything of one kind together"""
        by = {}
        for row in rows():
            by.setdefault(SHELF.get(k.group.get(row['ingredient']), 'Other'), []).append(row)
        order = [*SHELVES, 'Other']
        listed = {x['ingredient'] for x in kitchen.shopping()}
        low = [i for i, x in kitchen.stock().items() if x.level == 'low' and i not in listed]
        plan = [dict(p, title=k.titles[p['recipe']], people=(n := servings(finder.info[p['recipe']]['servings'])) and round(n * p['factor'], 1)) for p in kitchen.plan() if p['recipe'] in finder.info]
        check = {}                      # what the list cannot know: the lines we did not understand
        for p in plan:
            for line in finder.lines[p['recipe']]:
                if not line.sure or not line.options:
                    check.setdefault(p['title'], []).append(scale(line.text, p['factor']))
        return c.show(request, 'shopping', check=check, shelves=sorted(by.items(), key=lambda x: order.index(x[0])), low=low, plan=plan, tonight=c.tonight.picks(kitchen, c.mine, c.soon()) if not plan and len(kitchen.stock()) >= 5 else [])

    @app.post('/shopping')
    def want(name: str = Form(''), ingredient: list[str] = Form([]), back: str = Form('/shopping')):
        """By name (anything, also "washing-up liquid"), or by id"""
        wanted = [(i, k.names[i], '') for i in ingredient if i in k.names]
        for n in pieces(name)[:MOST]:
            i = c.by_name(n)
            wanted.append((i, k.names[i] if i else n[:80], n[:80] if i and re.search(r'\d', n) else ''))
        new = [text for i, text, amount in wanted if kitchen.want(i, text, amount=amount)]
        return c.go(back, listed(new) if new else 'Already on the list' if wanted else '')

    def add_missing(recipe, factor):
        """What the page of the recipe calls missing goes on the list, with the amount"""
        stock, needed = kitchen.stock(), {}
        home = finder.home(stock)
        for line in finder.lines[recipe]:
            if not line.sure or not line.options or FREE & set(line.options) or finder.at_home(line.options, home) or finder.maybe(line.options, stock):
                continue                                                   # "maybe" is on the page of the recipe: you have lemon, no lemon juice
            i = line.options[0]
            needed.setdefault(i, (k.names[i], []))[1].append(scale(line.text, factor)[:120])      # sugar for the dough and sugar for the glaze
        return kitchen.want_for(recipe, needed)

    def known(recipe, factor):
        if recipe not in finder.info or not 0 < factor <= 20:
            raise HTTPException(400)

    @app.post('/shopping/recipe')
    def for_recipe(recipe: str = Form(...), factor: float = Form(1), back: str = Form('/shopping')):
        known(recipe, factor)
        new = add_missing(recipe, factor)
        return c.go(back, listed(new) if new else 'Nothing new to buy for this one')

    @app.post('/shopping/bought')
    def bought(item: list[str] = Form([]), only_remove: str = Form('')):
        """item: the ids of one row, "3,7" """
        ids = {int(n) for some in item for n in some.split(',') if n.isdecimal()}
        some = [x for x in kitchen.shopping() if x['id'] in ids]
        if not some:
            return c.go('/shopping', 'Tick something first')
        batch, stock = None, kitchen.stock()
        for i in dict.fromkeys(x['ingredient'] for x in some if x['ingredient'] and not only_remove):
            old = stock.get(i)                                             # the old pack is still there: its date counts until it is gone
            batch = kitchen.put(i, 'have', old.place if old else place_of(k, i), old and old.date, old and old.date_kind, batch)
        kitchen.buy([x['id'] for x in some], batch)
        inside = list(dict.fromkeys(k.names[x['ingredient']] for x in some if x['ingredient'] and not only_remove))
        fresh = [k.names[i] for i in dict.fromkeys(x['ingredient'] for x in some if x['ingredient'] and not only_remove) if k.group[i] in ('meat', 'fish')]
        off = [x['text'] for x in some if only_remove or not x['ingredient']]
        said = [f"In your kitchen: {short(inside)}"] if inside else []
        said += [f"Off the list: {short(off)}"] if off else []
        said += [f'Tell your kitchen the date on the {fresh[0]}, then we remind you: "{fresh[0]} until 29-12"'] if fresh else []
        return c.go('/shopping', '. '.join(said), batch)

    # ---- the plan
    @app.post('/plan')
    def plan(recipe: str = Form(...), factor: float = Form(1), back: str = Form('/shopping')):
        known(recipe, factor)
        kitchen.add_plan(recipe, factor)
        return c.go(back, f'In your plan: {k.titles[recipe]}')

    @app.post('/plan/drop')
    def drop(recipe: str = Form(...)):
        off = kitchen.drop_plan(recipe, shopping=True)
        return c.go('/shopping', 'Out of your plan' + (f', and {off} thing{"s" if off > 1 else ""} off the list' if off else ''))

    @app.post('/plan/shop')
    def shop():
        new = [n for p in kitchen.plan() if p['recipe'] in finder.info for n in add_missing(p['recipe'], p['factor'])]
        return c.go('/shopping', listed(new) if new else 'Nothing new to buy')


def short(names):
    names = list(dict.fromkeys(names))
    return ', '.join(names[:6]) + (f' and {len(names) - 6} more' if len(names) > 6 else '')


def listed(names):
    return f'On the list: {short(names)}'
