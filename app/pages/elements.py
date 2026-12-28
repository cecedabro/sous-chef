"""/elements: every building block of the app on one page, with pretend food. For whoever works on the look.

It uses the same macros (templates/parts.html) and the same stylesheet as the real pages, so it changes by itself when they do.
A new element must be added to templates/elements.html: tests/test_elements.py fails until it is there.
"""
import re
from types import SimpleNamespace as Pretend

from fastapi import Request

from ..context import HERE
from ..logic.filters import Wish
from ..logic.kitchen import Kitchen
from ..logic.tonight import LESSONS
from .filter import Choice, Chooser
from .kitchen import Food

SETTING = re.compile(r'^  (--[\w-]+): ([^;]+);', re.M)


def settings():
    """{group: [(name, value)]} from part 1 of app.css"""
    css = (HERE/'static/app.css').read_text(encoding='utf-8')
    first = css[css.index(':root {'):css.index('\n}')]
    return {title.strip(): SETTING.findall(part) for title, part in re.findall(r'/\* (.*?) \*/\n(.*?)(?=\n\n|\Z)', first, re.S)}


def add(app, c):
    chooser, pretend = Chooser(c), Kitchen(':memory:')                        # an empty kitchen: his own is never on this page
    pretend.save_pick('Monday evening', {'minutes': 30}, 'rice')

    @app.get('/elements')
    def elements(request: Request):
        lesson = next(iter(LESSONS.items()))
        dishes = [r for r in c.finder.info if c.finder.meal[r] == 'dinner' and len(c.faces(r)) == 3][:3]
        def pick(r, kind, missing, thaw=()):
            return Pretend(id=r, title=c.k.titles[r], kind=kind, because='it uses the salmon in time', hit=Pretend(missing=missing), minutes=25, guess=True, thaw=thaw, lesson=(0, *lesson))
        thing = lambda i, days, added, used=None, level='have': Food(Pretend(ingredient=i, level=level), days, added, used)
        share = lambda percent, limit=False: Pretend(percent_day=percent, percent_week=percent // 7, limit=limit, day=14, url='https://www.efsa.europa.eu/', because='where the amount for a day comes from')
        number = lambda i, name, amount, unit, complete=True, share=None: Pretend(id=i, name=name, amount=amount, unit=unit, complete=complete, share=share)
        iron = number('iron', 'Iron', 4.1, 'mg', False, share(29))
        numbers = Pretend(portion=Pretend(words='a bowl of soup', grams=350, says='The recipe does not say how big a portion is.', url='https://www.matvaretabellen.no/en/'), portion_first=[('Energy', 310, 'kcal', True), ('Protein', 14, 'g', False)], per='serving', chosen=iron, without=['rice'], hardly=['onion'], first=[number('energy-kcal', 'Energy', 640, 'kcal'), number('protein', 'Protein', 31, 'g'), number('carbohydrate', 'Carbohydrate', 58, 'g'), number('fat', 'Fat', 22, 'g', False)],
                          more={'Minerals': [iron, number('zinc', 'Zinc', 11, 'mg', True, share(110)), number('salt', 'Salt', 7, 'g', True, share(117, True))]},
                          gives=[Pretend(ingredient='lentil', name='lentil', line='300 g lentils', grams=75, amount=2.9, share=71, food='Lentils, dried', state='dried', source='ciqual', url='', close=False, cooked='boiled', change=-10, why='boiled: about 90% is left', factor='', factor_row='')])
        return c.show(
            request, 'elements', a_step=Pretend(n=3, of=7, head='', text='Beat the eggs in one by one. Then pour it on the crust.', times=[60], food=['4 eggs', '100 ml milk'], safe=[('egg: cook until it is no longer runny', ())], always=[]), f=chooser.view(Choice(Wish(minutes=30, per_serving={'energy-kcal': (None, 700)}, of_day={'iron': 15}, cuisine=('Southern Europe',), allergies=('peanut',))), pretend), settings=settings(), dishes=dishes, a_lesson=lesson[1], numbers=numbers,
            hits=[Pretend(id=i, name=c.k.names[i], amount=a, unit='mg', per='100 g', grams=100, state=state, food=food, source='ciqual', url='https://ciqual.anses.fr/', close=close, less=False, small=small, notes=notes) for i, a, state, food, close, small, notes in (
                ('thyme', 82.4, 'dried', 'Thyme, dried', False, 'you eat little of it: a teaspoon, dried is 1 g', ()), ('leek', .7, 'raw', 'Leek', True, '', ()), ('salmon', None, 'raw', 'Salmon', False, '', ('no number for iron',)))],
            busy=Pretend(recipe=dishes[0], title=c.k.titles[dishes[0]], next=4, steps=9, factor=1),
            picks=[pick(dishes[0], 'Safe', []), pick(dishes[1], 'New', ['fennel', 'dill']), pick(dishes[2], 'Quick', [], ['peas'])],
            things=[thing('salmon', 1, 1), thing('milk', 3, 6, 0, 'low'), thing('leek', 5, 3), thing('cheddar', 21, 9, 3), thing('ham', -1, 12, 8), thing('butter', None, 40, 1, 'low')],
            findings=[Pretend(status=s, text=t, because='why we say so') for s, t in (('ok', 'The core gets hot enough.'), ('advice', 'Let it rest.'), ('problem', 'Not hot enough.'), ('unknown', 'We have no rule for this.'))])
