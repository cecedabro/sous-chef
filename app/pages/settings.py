"""What the app must know about you. It stays in your own kitchen database."""
from fastapi import Request

from .. import goals, nudges
from ..looks import LOOKS
from ..tonight import LESSONS


def add(app, c):
    kitchen = c.kitchen

    @app.get('/me')
    def me(request: Request):
        return c.show(request, 'me', sample={look: c.pictures.url('lemon', look) for look in LOOKS}, allergens=c.all_allergens, mine=c.mine, weak=kitchen.get('vulnerable', False), no_meat=kitchen.get('no_meat', False), people=kitchen.get('people', 0), learned=[(LESSONS[x], *kept) for x, kept in kitchen.learned().items() if x in LESSONS], lessons=len(LESSONS), no=kitchen.get('not_for_me', {}), kinds=nudges.KINDS,
                      references=goals.REFERENCES, reference=kitchen.get('reference', 'label'))

    @app.post('/me')
    async def save(request: Request):
        form = await request.form()
        kitchen.set('allergies', [a for a in form.getlist('allergy') if a in c.all_allergens])
        kitchen.set('vulnerable', bool(form.get('vulnerable')))
        kitchen.set('no_meat', bool(form.get('no_meat')))
        if (form.get('people') or '0').isdecimal() and int(form.get('people') or 0) <= 30:
            kitchen.set('people', int(form.get('people') or 0))
        if form.get('look') in LOOKS:
            kitchen.set('look', form['look'])
        if form.get('reference') in goals.REFERENCES:
            kitchen.set('reference', form['reference'])
        if form.get('all_nudges'):
            kitchen.set('not_for_me', {})
        return c.go('/me', 'Saved')
