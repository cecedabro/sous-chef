"""Which picture belongs to an ingredient or a dish. All in one look: Dutch master (docs/decisions.md, 106)."""
from pathlib import Path

ART = Path(__file__).resolve().parent/'static/art/dutch'
DISHES = ART.parent/'dishes'                                      # only what a person approved: art/dish_pictures.py app


class Pictures:
    def __init__(self, folder=ART, dishes=DISHES):
        self.have = {f.stem for f in folder.glob('*.webp')}
        self.dishes = {f.stem.replace('--', '/', 1) for f in dishes.glob('*.webp')}

    def url(self, ingredient):
        """The picture, or None. Then the page shows the first letter."""
        return f'/static/art/dutch/{ingredient}.webp' if ingredient in self.have else None

    def dish(self, recipe):
        """The painting of the finished dish, or None. Then the page shows its ingredients."""
        return f'/static/art/dishes/{recipe.replace("/", "--", 1)}.webp' if recipe in self.dishes else None
