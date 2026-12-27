"""/elements: every building block of the app on one page, with pretend food. For whoever works on the look.

It uses the same macros (templates/parts.html) and the same stylesheet as the real pages, so it changes by itself when they do.
A new element must be added to templates/elements.html: tests/test_elements.py fails until it is there.
"""
import re
from types import SimpleNamespace as Pretend

from fastapi import Request

from ..context import HERE
from ..logic.tonight import LESSONS

SETTING = re.compile(r'^  (--[\w-]+): ([^;]+);', re.M)


def settings():
    """{group: [(name, value)]} from part 1 of app.css"""
    css = (HERE/'static/app.css').read_text(encoding='utf-8')
    first = css[css.index(':root {'):css.index('\n}')]
    return {title.strip(): SETTING.findall(part) for title, part in re.findall(r'/\* (.*?) \*/\n(.*?)(?=\n\n|\Z)', first, re.S)}


def add(app, c):
    @app.get('/elements')
    def elements(request: Request):
        lesson = next(iter(LESSONS.items()))
        dishes = [r for r in c.finder.info if c.finder.meal[r] == 'dinner' and len(c.faces(r)) == 3][:3]
        def pick(r, kind, missing, thaw=()):
            return Pretend(id=r, title=c.k.titles[r], kind=kind, because='it uses the salmon in time', hit=Pretend(missing=missing), minutes=25, guess=True, thaw=thaw, lesson=(0, *lesson))
        thing = lambda i, level='have': Pretend(ingredient=i, level=level)
        return c.show(
            request, 'elements', settings=settings(), dishes=dishes, a_lesson=lesson[1],
            picks=[pick(dishes[0], 'Safe', []), pick(dishes[1], 'New', ['fennel', 'dill']), pick(dishes[2], 'Quick', [], ['peas'])],
            places={'fridge': [('Fish and dairy', [(thing('salmon'), 0), (thing('milk', 'low'), 2), (thing('cheddar'), 6), (thing('egg'), None)]), ('Vegetables', [(thing('leek'), 4), (thing('carrot'), None)])],
                    'freezer': [('In the freezer', [(thing('pea'), None)])], 'cupboard': []},
            findings=[Pretend(status=s, text=t, because='why we say so') for s, t in (('ok', 'The core gets hot enough.'), ('advice', 'Let it rest.'), ('problem', 'Not hot enough.'), ('unknown', 'We have no rule for this.'))])
