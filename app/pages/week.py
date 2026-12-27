"""Your week: what you cooked, next to the official advice."""
import datetime as dt

from fastapi import Form, HTTPException, Request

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

    @app.post('/meal')
    def meal(meal: int = Form(...), eaten: float = Form(1), servings: str = Form(''), day: str = Form(''), forget: str = Form('')):
        """Correct or remove something you logged"""
        if forget:
            kitchen.forget(meal)
            return c.go('/week', 'Removed')
        try:
            serves = float(servings or 0)
            if not (0 < eaten < 50 and 0 <= serves < 500) or dt.date.fromisoformat(day) > kitchen.today():
                raise ValueError
        except ValueError:
            raise HTTPException(400, 'That number or date cannot be right')
        kitchen.correct(meal, eaten, serves or None, day)
        return c.go('/week', 'Changed')

    @app.post('/rate')
    def rate(meal: int = Form(...), rating: int = Form(...)):
        kitchen.rate(meal, rating)
        return c.go('/week', 'Saved')
