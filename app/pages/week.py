"""Your week: what you cooked, next to the official advice."""
from fastapi import Form, Request

from .. import goals, nudges


def add(app, c):
    k, kitchen = c.k, c.kitchen

    @app.get('/week')
    def week(request: Request):
        w = goals.week(k, kitchen)
        rows = [r for r in w['rows'] if not r['limit'] and not r['id'].startswith('energy') and r['id'] != 'carbohydrate']
        low = sorted(rows, key=lambda r: r['percent'])[:4] if w['meals'] >= nudges.ENOUGH else []
        return c.show(request, 'week', w=w, plate=goals.plate(k, kitchen), meals=kitchen.meals(28), enough=nudges.ENOUGH, recipes=c.finder.info,
                      low=[(r, goals.rich_in(k, r['id'], 5, kitchen.stock())) for r in low], reference=goals.reference(kitchen), guidelines=goals.GUIDELINES)

    @app.post('/rate')
    def rate(meal: int = Form(...), rating: int = Form(...)):
        kitchen.rate(meal, rating)
        return c.go('/week', 'Saved')
