"""Which picture belongs to an ingredient. All in one look: Dutch master (docs/decisions.md, 106)."""
from pathlib import Path

ART = Path(__file__).resolve().parent/'static/art/dutch'


class Pictures:
    def __init__(self, folder=ART):
        self.have = {f.stem for f in folder.glob('*.webp')}

    def url(self, ingredient):
        """The picture, or None. Then the page shows the first letter."""
        return f'/static/art/dutch/{ingredient}.webp' if ingredient in self.have else None
