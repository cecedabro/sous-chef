"""The three looks of the app, and which picture belongs to an ingredient in each."""
from pathlib import Path

ART = Path(__file__).resolve().parent/'static/art'
LOOKS = {'flat': 'Drawing', 'dutch': 'Dutch master', 'print': 'Old print'}
DEFAULT = 'flat'


class Pictures:
    def __init__(self, folder=ART):
        self.have = {look: {f.stem for f in (folder/look).glob('*.webp')} for look in LOOKS}

    def url(self, ingredient, look):
        """The picture in this look, or None. Then the page draws a jar with the name on it (static/drawings.js)."""
        return f'/static/art/{look}/{ingredient}.webp' if ingredient in self.have[look] else None
