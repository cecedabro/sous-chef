"""Where everything comes from. Every claim in the app leads to one of these."""
import yaml
from fastapi import Request

from ..context import ROOT
from ..logic import goals


def add(app, c):
    k = c.k
    licences = {i: yaml.safe_load((ROOT/f'data/sources/{i}/source.yaml').read_text(encoding='utf-8'))['licence_url'] for i in k.cards}

    @app.get('/sources')
    def sources(request: Request):
        return c.show(request, 'sources', cards=k.cards, licences=licences, used=k.claims_by_source(), counts=k.counts(), safety=c.safety.sources, guidelines=goals.GUIDELINES['sources'],
                      intakes=(goals.INTAKE, goals.EFSA))
