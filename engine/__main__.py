"""Try the engine from the terminal.

  python3 -m engine analyse c/carbonara          a recipe from the catalogue, by its id
  python3 -m engine analyse my-recipe.md         a recipe in a file
  python3 -m engine surprise salmon [number]     an unusual idea; the number makes it repeatable
  python3 -m engine check crispy-salmon          safety and cooking rules, for a recipe in knowledge/recipes
  python3 -m engine about "wild garlic"          the encyclopedia page of an ingredient (English or Dutch), spice mix, cuisine or method
"""
import sys
from pathlib import Path
from . import analyse, cooking, ideas, questions, recipe
from .encyclopedia import Encyclopedia
from .knowledge import Knowledge
from .matching import key
from .methods import Methods
from .safety import Safety

ROOT = Path(__file__).resolve().parent.parent

def show(heading, findings):
    print(f'\n{heading}')
    for f in findings: print(f'  {f.status.upper():8} {f.text}\n' + '\n'.join(f'           because: {b}' for b in f.because))

def main(args):
    if len(args) < 2 or args[0] not in ('analyse', 'surprise', 'check', 'about'): sys.exit(__doc__)
    k = Knowledge()
    if args[0] == 'analyse':
        own = args[1] in k.titles; f = ROOT/'catalogue'/k.recipe_info()[args[1]]['file'] if own else Path(args[1])
        if not f.exists(): sys.exit(f'No recipe or file called {args[1]}')
        print(analyse.show(k, analyse.analyse(k, *analyse.read_markdown(f.read_text(encoding='utf-8')), recipe_id=args[1] if own else None)))
    elif args[0] == 'check':
        if not (recipe.FOLDER/f'{args[1]}.yaml').exists(): sys.exit('I know: ' + ', '.join(sorted(f.stem for f in recipe.FOLDER.glob('*.yaml'))))
        r = recipe.load(args[1], k.names, Methods()); print(r.title)
        show('Safety', Safety(k).check(r)); show('Cooking', cooking.check(k, r)); show('At the same time', questions.at_the_same_time(r))
    elif args[0] == 'about': print(Encyclopedia(k, Safety(k), Methods()).look_up(args[1]) or f'I have no page about "{args[1]}"')
    else:
        i = k.aliases.get((key(args[1]), 'en')) or k.aliases.get((key(args[1]), 'nl'))
        if not i: sys.exit(f'I do not know the ingredient "{args[1]}"')
        idea = ideas.surprise(k, i, int(args[2]) if len(args) > 2 else None) if i in k.used_in else None
        print(ideas.show(k, idea) if idea else f'Too little proof for an idea with {k.names[i]}.')

if __name__ == '__main__': main(sys.argv[1:])
