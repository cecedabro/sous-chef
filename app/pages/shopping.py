"""The shopping list. What you tick goes into the kitchen."""
import re

from fastapi import Form, Request

from .kitchen import MOST, SHELF, SHELVES, place_of


def add(app, c):
    k, kitchen = c.k, c.kitchen

    @app.get('/shopping')
    def page(request: Request):
        """In the order of the shop: everything of one kind together"""
        by = {}
        for x in kitchen.shopping():
            by.setdefault(SHELF.get(k.group.get(x['ingredient']), 'Other'), []).append(x)
        order = [*SHELVES, 'Other']
        listed = {x['ingredient'] for x in kitchen.shopping()}
        low = [i for i, x in kitchen.stock().items() if x.level == 'low' and i not in listed]
        return c.show(request, 'shopping', shelves=sorted(by.items(), key=lambda x: order.index(x[0])), low=low, titles=k.titles)

    @app.post('/shopping')
    def want(name: str = Form(''), ingredient: list[str] = Form([]), recipe: str = Form(''), back: str = Form('/shopping')):
        """By name (anything, also "washing-up liquid"), or by id from a recipe"""
        wanted = [(i, k.names[i]) for i in ingredient if i in k.names]
        for n in [n.strip() for n in re.split(r'[,\n]', name) if n.strip()][:MOST]:
            i = c.by_name(n)
            wanted.append((i, k.names[i] if i else n[:80]))
        new = [text for i, text in wanted if kitchen.want(i, text, recipe if recipe in c.finder.info else None)]
        said = f"On the list: {', '.join(new[:6])}{' and more' if len(new) > 6 else ''}" if new else 'Already on the list' if wanted else ''
        return c.go(back, said)

    @app.post('/shopping/bought')
    def bought(item: list[int] = Form([]), only_remove: str = Form('')):
        batch, names = None, []
        for x in kitchen.shopping():
            if x['id'] not in item:
                continue
            kitchen.unwant(x['id'])
            names.append(x['text'])
            i = x['ingredient']
            if i and not only_remove:
                old = kitchen.stock().get(i)
                batch = kitchen.put(i, 'have', old.place if old else place_of(k, i), batch=batch)
        return c.go('/shopping', (f"{'Removed' if only_remove else 'In your kitchen'}: {', '.join(names[:6])}{' and more' if len(names) > 6 else ''}" if names else 'Tick something first'), batch)
