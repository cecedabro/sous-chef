#!/usr/bin/env python3
"""The pictures of the ingredients: what to make, making them, and shrinking them for the app.

    python3 art/pictures.py list               `name: description`, most used ingredient first
    python3 art/pictures.py make FOLDER [n]    make the pictures that are not there yet, n items at a time per style (needs SOUS_CHEF_PAINTER, see art/README.md)
    python3 art/pictures.py shrink FOLDER      FOLDER/<style>/<name>.png -> app/static/art/<style>/<name>.webp

The making itself is done by an image model on our own computer (Apache 2.0 models), with the text of the style around each description.
Styles and models: art/styles.yaml. What is in each picture: art/what-to-draw.txt. Every picture is made by AI and the app says so.
"""
import os, re, sqlite3, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SMALL = 400                                                      # pixels; the app never shows them larger


def descriptions():
    """-> {ingredient: what is in the picture}, most used first"""
    own, group, shape = {}, {}, None
    for n, line in enumerate((ROOT/'art/what-to-draw.txt').read_text(encoding='utf-8').splitlines(), 1):
        if not line.strip() or line.startswith('#'):
            continue
        if m := re.fullmatch(r'\[(group )?(.+?): (.+)\]', line):
            if m[1]:
                group[m[2]] = m[3]
            shape = m[3]
        elif m := re.fullmatch(r'([a-z0-9-]+)=(.+)', line):
            own[m[1]] = shape.replace('{x}', m[2])
        else:
            sys.exit(f'art/what-to-draw.txt line {n}: I expect name=description')
    db = sqlite3.connect(f'file:{ROOT/"data/knowledge.db"}?mode=ro', uri=True)
    rows = db.execute('''SELECT i.id, i.name_en, i.grp FROM ingredient i LEFT JOIN (SELECT ingredient_id, count(DISTINCT recipe_id) AS used
        FROM recipe_line_ingredient GROUP BY ingredient_id) u ON u.ingredient_id = i.id ORDER BY used DESC, i.id''').fetchall()
    if unknown := set(own) - {i for i, _, _ in rows}:
        print('not an ingredient of ours:', ', '.join(sorted(unknown)), file=sys.stderr)
    return {i: own.get(i) or group[g].replace('{x}', name) for i, name, g in rows}


def make(folder, step=200):
    """All styles for the first `step` items, then for the next: a stop halfway leaves something useful. What exists is skipped."""
    import subprocess, tempfile, yaml
    look = yaml.safe_load((ROOT/'art/styles.yaml').read_text(encoding='utf-8'))
    items = list(descriptions().items())
    for start in range(0, len(items), step):
        for style, how in look['styles'].items():
            todo = [(i, text) for i, text in items[start:start + step] if not (Path(folder)/style/f'{i}.png').exists()]
            if not todo:
                continue
            with tempfile.NamedTemporaryFile('w', suffix='.txt') as f:
                f.write('\n'.join(f'{i}: {text}' for i, text in todo))
                f.flush()
                print(f'{style}, item {start + 1} and on: {len(todo)}', flush=True)
                done = subprocess.run([os.environ['SOUS_CHEF_PAINTER'], 'make', f.name, str(Path(folder)/style), '--model', how['model'], '--seed', str(look['seed']), '--size', look['size'], '--around', how['around']],
                                      stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            print('\n'.join(line for line in done.stdout.splitlines() if 'made in' not in line and 'already' not in line), flush=True)
            if 'Two pictures in a row failed' in done.stdout:
                sys.exit('The picture computer is off or busy. Run this again later, it goes on from here.')


def shrink(folder):
    from PIL import Image
    n = 0
    for f in sorted(Path(folder).glob('*/*.png')):
        small = ROOT/'app/static/art'/f.parent.name/f'{f.stem}.webp'
        if small.exists() and small.stat().st_mtime > f.stat().st_mtime:
            continue
        small.parent.mkdir(parents=True, exist_ok=True)
        Image.open(f).convert('RGB').resize((SMALL, SMALL), Image.LANCZOS).save(small, quality=78, method=6)
        n += 1
    print(f'{n} pictures shrunk')


if __name__ == '__main__':
    match sys.argv[1:]:
        case ['list', *_]: print('\n'.join(f'{i}: {text}' for i, text in descriptions().items()))
        case ['make', folder]: make(folder)
        case ['make', folder, step]: make(folder, int(step))
        case ['shrink', folder]: shrink(folder)
        case _: print(__doc__)
