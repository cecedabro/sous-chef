"""Every file somebody edits by hand, checked before anything is built. All mistakes in one list, with the file, the line and what was meant.

A file with corrections that quietly does nothing is worse than one that stops: for one night 41 lines in never.csv were ignored.
"""
import csv
import difflib

from engine.knowledge import STATES
from .cards import LINKS
from .tables import PREFIX

FOOD_LINK = {'ingredient': 'ingredient', 'state': 'state', 'food_code': 'code', 'match': 'match'}
FILES = {                                                      # file: {column: what must be in it}. '?' = may be empty, 'any' = free text
    **{f'{t}.csv': FOOD_LINK for t in PREFIX},
    'dutch-taste-database.csv': {'ingredient': 'ingredient', 'state': 'any', 'food_code': 'any'},
    'wikidata.csv': {'ingredient': 'ingredient', 'item': '?', 'how': 'any'},
    'never.csv': {'table': 'table', 'food_code': 'never code', 'ingredient': 'ingredient', 'why': 'any'},
    'never-weights.csv': {'ingredient': 'ingredient', 'unit': 'any', 'grams': '?number', 'why': 'any'},
    'never-swaps.csv': {'ingredient': 'ingredient', 'instead': 'ingredient', 'why': 'any'},
    'never-guides.csv': {'ingredient': 'ingredient', 'topic': '?', 'why': 'any'},
    'never-mixes.csv': {'mix': 'mix', 'ingredient': '?ingredient', 'why': 'any'},
    'cuisines.csv': {'recipe': 'recipe', 'cuisine': 'any', 'why': 'any'},
}
OTHER_TABLES = {'rivm-footprint', 'agribalyse', 'dutch-taste-database'}    # never.csv may name these too; their codes are checked where they are read


def lines(path):
    """[(line number, [cells])] without comments. Reads a file from Excel too (with its invisible mark in front)."""
    with path.open(encoding='utf-8-sig', newline='') as f:
        return [(n, next(csv.reader([text]))) for n, text in enumerate(f, 1) if text.strip() and not text.startswith('#')]


def near(word, known):
    guess = difflib.get_close_matches(word, known, 1, .7)
    return f', did you mean "{guess[0]}"?' if guess else ''


def wrong(kind, value, row, known):
    """What is wrong with this cell, or None"""
    if kind.startswith('?') and not value:
        return None
    kind = kind.removeprefix('?')
    if value != value.strip():
        return f'a space too many in "{value}"'
    if kind and not value:
        return 'an empty field'
    if kind == 'ingredient' and value not in known['ingredients']:
        return f'unknown ingredient "{value}"' + near(value, known['ingredients'])
    if kind == 'state' and value not in STATES:
        return f'"{value}" is not a state. Use one of: {", ".join(STATES)}'
    if kind == 'match' and value not in ('same', 'close'):
        return f'"{value}" must be same or close'
    if kind == 'table' and value not in known['codes'] and value not in OTHER_TABLES:
        return f'unknown table "{value}"' + near(value, [*known['codes'], *OTHER_TABLES])
    if kind in ('code', 'never code'):
        table = row['table'] if kind == 'never code' else known['table']
        if table in known['codes'] and value not in known['codes'][table]:
            plain = value.split(':', 1)[-1]
            return f'{table} has no food "{value}"' + (f'. Write {plain}, without the letters in front' if plain != value and plain in known['codes'][table] else '')
    if kind == 'number' and not value.replace('.', '', 1).isdigit():
        return f'"{value}" is not a number'
    if kind in ('mix', 'recipe') and value not in known[kind]:
        return f'unknown {kind} "{value}"' + near(value, known[kind])
    return None


def check(ingredients, foods, recipes=(), mixes=(), folder=LINKS):
    """-> every mistake as 'file line n: what'. foods: {table: [Food]}"""
    out = []
    known = dict(ingredients=set(ingredients), recipe=set(recipes), mix=set(mixes), codes={t: {f.code.removeprefix(PREFIX[t]) for f in some} for t, some in foods.items()})
    for path in sorted(folder.glob('*.csv')):
        if path.name not in FILES:
            out.append(f'data/links/{path.name}: nothing reads this file. Is the name right, and is there a reader in pipeline/tables.py?')
    for name, columns in FILES.items():
        path = folder/name
        if not path.exists():
            out.append(f'data/links/{name}: this file is missing. Get it back with: git restore data/links/{name}')
            continue
        head, *rows = lines(path)
        if head[1] != list(columns):
            out.append(f'data/links/{name} line {head[0]}: the first line must be {",".join(columns)}' + (' (with commas, not semicolons)' if ';' in ''.join(head[1]) else ''))
            continue
        known['table'], seen = name.removesuffix('.csv'), {}
        for n, cells in rows:
            where = f'data/links/{name} line {n}: '
            if len(cells) != len(columns):
                out.append(where + f'{len(cells)} fields, there must be {len(columns)}. Put a text with a comma between "double quotes"')
                continue
            row = dict(zip(columns, cells))
            out += [where + problem for c, kind in columns.items() if (problem := wrong(kind, row[c], row, known))]
            if (first := seen.setdefault(tuple(c for c, col in zip(cells, columns) if col != 'why'), n)) != n:
                out.append(where + f'the same as line {first}')
    return out
