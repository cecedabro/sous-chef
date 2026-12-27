"""Where everything comes from. Every claim in the app leads to one of these."""
from fastapi import Request

from ..logic import goals


def add(app, c):
    k = c.k

    @app.get('/sources')
    def sources(request: Request):
        return c.show(request, 'sources', cards=k.cards, used=k.claims_by_source(), counts=k.counts(), safety=c.safety.sources, guidelines=goals.GUIDELINES['sources'],
                      intakes=(goals.INTAKE, goals.EFSA))
