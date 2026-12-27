#!/usr/bin/env python3
"""Random recipes with the tools we read in them, to check by hand: .venv/bin/python tools/sample_tools.py [seed] [how many]

Another seed gives other recipes. Count a recipe as right only when every tool, and every "needed", "one of" and "optional", is right and none is missing.
The results so far are in docs/06-engine.md, section 11. Never check on recipes that you used to repair the reader.
"""
import random, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from engine import tools
from engine.recipe_text import read_recipe
from pipeline.recipes import ROOT, all_recipes

if __name__ == '__main__':
    seed, many = (int(x) for x in (*sys.argv[1:3], *('1', '50')[len(sys.argv[1:3]):]))
    everything = dict(all_recipes())
    for n, r in enumerate(random.Random(seed).sample(sorted(everything), many), 1):
        text = (ROOT/'catalogue'/everything[r]['file']).read_text(encoding='utf-8')
        needs = tools.of_recipe(text, everything[r].get('language', 'en'))
        print(f'\n{n}. {r}')
        for x in needs or ():
            print(f'   {x.need}{x.one_of or ""}: {x.tool} ({x.how}, {x.where}): {x.sentence}')
        print('   not read' if needs is None else '' if needs else '   no special tool')
        print('  ', ' / '.join([*tools.equipment(text), *(s for _, s in read_recipe(text)[1])]))
