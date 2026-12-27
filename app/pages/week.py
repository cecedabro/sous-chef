"""Your week: what you cooked, next to the official advice."""
import datetime as dt

from fastapi import Form, HTTPException, Request

from ..logic import goals, nudges


def add(app, c):
    k, kitchen = c.k, c.kitchen

    @app.get('/week')
    def week(request: Request):
        w = goals.week(k, kitchen)
        low = goals.on_the_low_side(w)
        wants = low[0] if low else None
        dish = None
        if wants:                                                              # one dish with a food that has much of it
            for food in goals.rich_in(k, wants['id'], 5, kitchen.stock(), c.finder.avoid(kitchen)):
                hits = c.finder.find(kitchen.stock(), [food], mine=c.mine, meal='dinner', limit=30)
                dish = next(((h, food) for h in hits if c.tonight.is_dinner(h.id)), None)
                if dish:
                    break
        plate = goals.plate(k, kitchen)
        return c.show(request, 'week', judged=goals.judged(w), share=goals.part_of_a_day(w), few=goals.few(plate, w), wants=wants, dish=dish, learned=len(kitchen.learned()), w=w, plate=plate, meals=kitchen.meals(28), enough=nudges.ENOUGH, recipes=c.finder.info,
                      low=[(r, goals.rich_in(k, r['id'], 5, kitchen.stock(), c.finder.avoid(kitchen))) for r in low], reference=goals.reference(kitchen), guidelines=goals.GUIDELINES)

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
