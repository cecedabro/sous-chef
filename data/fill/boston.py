#!/usr/bin/env python3
"""The soups of the Boston Cooking-School Cook Book (Fannie Merritt Farmer), from the text in catalogue/books -> catalogue/boston/.

Usage:  python3 data/fill/boston.py

The words and amounts are the book's. Changed: the method is numbered sentence by sentence, and an ingredient table with brackets is written out line by line
(HAND, also with what only the method names; the script stops when a word in such a line is not in the book). No other measures are added. Every soup of the book is kept or listed with why not."""
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
BOOK = ROOT/'catalogue/books/the-boston-cooking-school-cook-book.txt'
OUT = ROOT/'catalogue/boston'
PAGE = 'https://www.gutenberg.org/ebooks/65061'

sys.path.insert(0, str(ROOT/'tools'))
argv, sys.argv = sys.argv, [sys.argv[0], '.']          # build_catalogue reads a folder name when it is loaded
import build_catalogue as rules                        # noqa: E402
sys.argv = argv

SOUPS = (5832, 7666)                                    # the lines of the two soup chapters
ELSEWHERE = ('Mutton Broth', 'Scotch Broth', 'Chicken Gumbo')    # soups in other chapters
ABOUT = ('From an old book: *The Boston Cooking-School Cook Book* by Fannie Merritt Farmer, first printed in 1896 (this text is the revised edition of 1910). '
         'The words and amounts are the book\'s. Its cups, spoons and tins are those of its time, and its habits are old: for safety, follow the rules on this page.')

# Read by the AI (31 December 2026) and not checked by a person. {heading in the book: title}; a new name says what it is
KEEP = {name: name for name in (
    'Turkish Soup', 'Creole Soup', 'Julienne Soup', 'Ox-tail Soup', 'Farina Soup', 'Spring Soup', 'Duchess Soup', 'Imperial Soup', 'Cream of Celery Soup', 'Spinach Soup',
    'Cream of Cauliflower Soup', 'String Bean Soup', 'Philadelphia Pepper Pot', 'Mulligatawny Soup', 'Oyster Soup', 'Baked Bean Soup', 'Cream of Lima Bean Soup', 'Halibut Soup',
    'Salmon Soup', 'Cream of Tomato Soup', 'Tapioca Wine Soup', 'Fish Chowder', 'German Chowder', 'Scotch Broth', 'Crab Soup')}
KEEP |= {'Hygienic Soup': 'Oatmeal Soup (Hygienic Soup)', 'Soup à la Soubise': 'Onion Soup à la Soubise', 'Chestnut Purée': 'Chestnut Soup (Chestnut Purée)'}

HAVE = 'we have this soup already, under this name or in Dutch'
EGG = 'egg yolk or white goes in at the end and is hardly cooked (when in doubt: out)'
SHELLFISH = 'the shellfish is only just heated or parboiled (when in doubt: out)'
BASE = 'a stock to cook with, not a soup to eat'
CONSOMME = 'the consommé we have, with another garnish'
LEFT_OUT = {
    **dict.fromkeys(['Brown Soup Stock', 'White Soup Stock I', 'White Soup Stock II', 'White Soup Stock III', 'Bouillon', 'Clam Bouillon'], BASE),
    'Iced Bouillon': 'bouillon served cold with wine, no soup of its own', 'Tomato Bouillon with Oysters': SHELLFISH,
    **dict.fromkeys(['Macaroni Soup', 'Black Bean Soup', 'Corn Soup', 'Pea Soup', 'Split Pea Soup', 'St. Germain Soup', 'Potato Soup', 'Leek and Potato Soup', 'Vegetable Soup', 'Tomato Soup',
                     'Mushroom Soup', 'Cream of Mushroom Soup', 'Asparagus Soup', 'Squash Soup', 'Lobster Bisque', 'Clam Chowder', 'Corn Chowder', 'Consommé', 'Chicken Soup', 'Mutton Broth',
                     'Chicken Gumbo', 'Cream of Lettuce Soup', 'Potage à la Reine', 'Bortchock Soup'], HAVE),
    'Tomato Soup with Stock': 'a variant of tomato soup, which we have', 'Mock Bisque Soup': 'a variant of the cream of tomato soup', 'Dinner Soup': 'a clear beef soup like the consommé we have',
    'Chicken Soup with Wine': 'a variant of chicken soup, which we have', 'Royal Soup': 'a variant of Potage à la Reine, which we have as Queens Soup',
    'Scotch Soup': "the book's own Scotch Broth is the better one of the two", 'Celery Soup I': 'the cream of celery soup is kept', 'Celery Soup II': 'the cream of celery soup is kept',
    'Appledore Soup': 'potato soup with ketchup', 'Swiss Potato Soup': 'a variant of potato soup, which we have', 'Connecticut Chowder': 'a variant of the fish chowder',
    'Rhode Island Chowder': 'a variant of clam chowder, which we have',
    **dict.fromkeys(['French White Soup', 'White Soup', 'Veal and Sago Soup', 'Cream of Watercress Soup', 'Cucumber Soup', 'Cream of Artichoke Soup', 'French Oyster Soup',
                     'Clam Soup with Poached Eggs', 'Cream of Clam Soup'], EGG),
    **dict.fromkeys(['Oyster Stew', 'Scallop Stew', 'Oyster Soup, Amsterdam Style', 'Oyster Gumbo', 'Clam and Oyster Soup', 'Clam and Tomato Bisque', 'Oyster Bisque',
                     'Cream of Scallop Soup'], SHELLFISH),
    **dict.fromkeys(['Consommé à la Royal', 'Consommé au Parmesan', 'Consommé Colbert', 'Consommé aux Pâtes', 'Consommé d’Orleans', 'Consommé with Vegetables', 'Consommé Princess',
                     'Claret Consommé', 'Bortchock Consommé'], CONSOMME),
    'Clam Consommé': CONSOMME, 'Clam and Chicken Frappé': 'half frozen clam liquor: a variant, and frozen shellfish broth needs tested guidance',
    'Mock Turtle Soup': "needs a calf's head and garnishes made from other recipes, and gives no amount of wine", 'Turkey Soup': 'no amounts',
    'Almond Soup': 'bitter almonds, which can poison', 'Lobster Chowder': 'does not say that the lobster is cooked before', 'Kornlet Soup': 'made of a tinned product that is not sold here',
}

# Written out by hand, where the book has a table with brackets or says it all in running text
HAND = {
    'Julienne Soup': ['one quart clear Brown Soup Stock', 'one-fourth cup carrot, cut in thin strips', 'one-fourth cup turnip, cut in thin strips', 'two tablespoons cooked peas', 'two tablespoons string beans'],
    'Ox-tail Soup': ['1 small ox-tail', '6 cups Brown Stock', '½ cup carrot, cut in fancy shapes', '½ cup turnip, cut in fancy shapes', '½ cup onion, cut in small pieces', '½ cup celery, cut in small pieces',
                     '½ teaspoon salt', 'Few grains cayenne', '¼ cup Madeira wine', '1 teaspoon Worcestershire Sauce', '1 teaspoon lemon juice', 'pepper', 'flour', 'butter'],
    'Philadelphia Pepper Pot': ['¼ cup Sliced onion', '¼ cup Chopped celery', '¼ cup Chopped green peppers', '4 tablespoons butter', '3½ tablespoons flour', '5 cups hot White Stock III',
                                '½ lb. honeycomb tripe, cut in cubes', '1½ cups potato cubes', '½ teaspoon peppercorns, finely pounded', '¾ tablespoon salt', '½ cup heavy cream'],
    'Mulligatawny Soup': ['5 cups White Stock II', '1 cup tomatoes', '¼ cup Onion, cut in slices', '¼ cup Carrot, cut in cubes', '¼ cup Celery, cut in cubes', '1 pepper, finely chopped', '1 apple, sliced',
                          '1 cup raw chicken, cut in dice', '¼ cup butter', '⅓ cup flour', '1 teaspoon curry powder', 'Blade of mace', '2 cloves', 'Sprig of parsley', 'Salt and pepper'],
    'Soup à la Soubise': ['two Spanish onions', 'one-fourth cup butter', 'one quart White Stock III', 'three tablespoons flour', 'one cup cream',
                          'one tablespoon chopped green peppers, or one-fourth cup grated cheese', 'salt and pepper'],
    'Scotch Broth': ['three pounds mutton cut from fore-quarter', 'three pints cold water', 'one-half cup barley', 'two tablespoons butter', 'one-fourth cup carrot', 'one-fourth cup turnip',
                     'one-fourth cup onion', 'one-fourth cup celery', 'salt and pepper', 'two tablespoons butter', 'two tablespoons flour', 'one-half tablespoon finely chopped parsley'],
}
# The stocks of the book that a soup asks for. {words in an ingredient line: heading}. The longest first
STOCKS = (('White Stock I, II, or III', 'White Soup Stock III'), ('White Stock I, II or III', 'White Soup Stock III'), ('White Stock II or III', 'White Soup Stock III'),
          ('White Stock III', 'White Soup Stock III'), ('White Stock I or II', 'White Soup Stock II'), ('White Stock II', 'White Soup Stock II'),
          ('Brown Soup Stock', 'Brown Soup Stock'), ('Brown Stock', 'Brown Soup Stock'))

# A method that points to a recipe that we left out: the words of that recipe, under the method
ALSO = {'Oyster Soup': ('Oyster Stew', 'Clean oysters by placing in a colander and pouring over them three-fourths cup cold water. Carefully pick over oysters, reserve liquor')}

HEADING = re.compile(r'^ {14,}\S')
BRACKET = re.compile(r'[│┬┴┼─]')


def plain(text):
    return re.sub(r'=([^=\n]+)=', r'\1', re.sub(r'_French Chef_', '', text))


def recipes():
    """{heading: (the lines of the ingredient block, the paragraphs of the method)}, as printed in the book"""
    text = BOOK.read_text(encoding='utf-8').split('\n')
    found = {}
    heads = [i for i in range(2, len(text) - 1) if HEADING.match(text[i]) and not text[i-1].strip() and not text[i-2].strip() and not text[i+1].strip() and not BRACKET.search(text[i])]
    for n, i in enumerate(heads):
        name = text[i].strip()
        if not (SOUPS[0] <= i < SOUPS[1] or name in ELSEWHERE) or name.isupper() or name.startswith(('CHAPTER', '[')) or name in found:
            continue
        block = text[i+1:heads[n+1] if n+1 < len(heads) else len(text)]
        ingredients, method = [], []
        for chunk in re.split(r'\n\s*\n', '\n'.join(block)):
            lines = [x for x in chunk.split('\n') if x.strip()]
            if not lines or lines[0].strip().startswith(('[', 'CHAPTER', 'SOUPS', 'CHOWDERS')):
                continue
            if lines[0].startswith('        ') and not method:
                ingredients += lines
            elif not lines[0].startswith(' '):
                method.append(plain(' '.join(x.strip() for x in lines)).strip())
        found[name] = ingredients, method
    return found


def ingredient_list(name, block):
    if name in HAND:
        said = ' '.join(block) if block else ' '.join(recipes()[name][1])
        everything = set(re.findall(r'[\w½¼¾⅓⅔]+', (said + ' ' + ' '.join(recipes()[name][1])).lower()))
        for line in HAND[name]:
            if lost := set(re.findall(r'[\w½¼¾⅓⅔]+', line.lower())) - everything:
                raise SystemExit(f'{name}: not in the book: {sorted(lost)}')
        return HAND[name]
    if any(BRACKET.search(x) for x in block):
        raise SystemExit(f'{name}: a table with brackets needs HAND lines')
    out = []
    for line in (plain(x).strip() for x in block):
        if not line:
            continue
        if out and out[-1].endswith(', or'):
            out[-1] += ' ' + line
        else:
            out.append(line)
    return out


def sentences(paragraphs):
    said = [s for p in paragraphs for s in re.split(r'(?<=\.)(?<!\bp\.)\s+(?=[A-Z])', p) if s]
    if len(said) == 1:                                  # a method of one long sentence: a step for each part of it
        said = re.split(r'(?<=;)\s+', said[0])
    return said


def main():
    book = recipes()
    if odd := set(book) ^ (set(KEEP) | set(LEFT_OUT)):
        raise SystemExit(f'kept and left out do not fit the book: {sorted(odd)}')
    shutil.rmtree(OUT, ignore_errors=True)
    OUT.mkdir(parents=True)
    index = []
    for heading, title in KEEP.items():
        block, method = book[heading]
        lines = ingredient_list(heading, block)
        stocks = list(dict.fromkeys(next((h for said, h in STOCKS if said in x), None) for x in lines))
        about = ABOUT + ''.join(f" How the book makes its {h} is in the whole text of this recipe." for h in stocks if h)
        body = f'{about}\n\n## Ingredients\n\n' + ''.join(f'- {x}\n' for x in lines) + '\n## Procedure\n\n' + ''.join(f'1. {s}\n' for s in sentences(method))
        if any(stocks):
            body += '\n## Notes\n'
            for h in filter(None, stocks):
                its, how = book[h]
                if h == 'Brown Soup Stock':
                    its = [plain(x).strip() for x in its if not BRACKET.search(x)] + ['½ cup each of carrot, turnip, onion and celery, cut in dice', '1 tablespoon salt']
                    its = list(dict.fromkeys(its))
                body += f'\n### The book\'s {h}\n\n' + ''.join(f'- {x}\n' for x in ingredient_list(h, its)) + '\n' + '\n\n'.join(how) + '\n'
        if heading in ALSO:
            other, said = ALSO[heading]
            if said not in ' '.join(book[other][1]):
                raise SystemExit(f'{other}: not in the book: {said!r}')
            body += ('\n## Notes\n' if '## Notes' not in body else '') + f"\n### From the book's {other}\n\n{said}.\n"
        ing, pro, il, quality, flags, allergens = rules.assess(body, {'warnings': [], 'lost': False})
        slug = rules.slug(title)
        head = {'title': title, 'source': PAGE, 'license': 'public domain', 'category': 'Soup recipes', 'cuisines': [], 'historical': 1896,
                'allergens_found': allergens, 'quality': quality, 'check': flags}
        front = '\n'.join(f'{k}: {json.dumps(v, ensure_ascii=False)}' for k, v in head.items() if v not in (None, '', []))
        (OUT/f'{slug}.md').write_text(f'---\n{front}\n---\n\n# {title}\n\n{body}', encoding='utf-8')
        index.append({**{k: v for k, v in head.items() if v not in (None, '', []) and k != 'license'}, 'card': 'boston-cooking-school', 'file': f'boston/{slug}.md', 'ingredients': lines})
    (OUT/'index.jsonl').write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in index), encoding='utf-8')
    (OUT/'left-out.md').write_text(f'# Soups of the Boston Cooking-School Cook Book that we left out\n\nMade by `data/fill/boston.py` from [the book](../books/the-boston-cooking-school-cook-book.txt). '
                                   f'{len(index)} are in, {len(LEFT_OUT)} are out. The soup garnishes and force-meats of the book are not soups and not counted.\n\n| Soup | Why |\n|---|---|\n'
                                   + ''.join(f'| {n} | {w} |\n' for n, w in LEFT_OUT.items()), encoding='utf-8')
    print(len(index), 'kept,', len(LEFT_OUT), 'left out')


if __name__ == '__main__':
    main()
