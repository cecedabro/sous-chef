"""Try the engine from the terminal.

  python3 -m engine analyse c/carbonara          a recipe from the catalogue, by its id
  python3 -m engine analyse my-recipe.md         a recipe in a file
  python3 -m engine surprise salmon [number]     an unusual idea; the number makes it repeatable
"""
import sys
from pathlib import Path
from . import analyse, ideas
from .knowledge import Knowledge
from .matching import key

ROOT = Path(__file__).resolve().parent.parent

def main(args):
    if len(args) < 2 or args[0] not in ('analyse', 'surprise'): sys.exit(__doc__)
    k = Knowledge()
    if args[0] == 'analyse':
        own = args[1] in k.titles; f = ROOT/f'catalogue/recipes/{args[1]}.md' if own else Path(args[1])
        if not f.exists(): sys.exit(f'No recipe or file called {args[1]}')
        print(analyse.show(k, analyse.analyse(k, *analyse.read_markdown(f.read_text(encoding='utf-8')), recipe_id=args[1] if own else None)))
    else:
        i = k.aliases.get((key(args[1]), 'en')) or k.aliases.get((key(args[1]), 'nl'))
        if not i: sys.exit(f'I do not know the ingredient "{args[1]}"')
        idea = ideas.surprise(k, i, int(args[2]) if len(args) > 2 else None) if i in k.used_in else None
        print(ideas.show(k, idea) if idea else f'Too little proof for an idea with {k.names[i]}.')

if __name__ == '__main__': main(sys.argv[1:])
