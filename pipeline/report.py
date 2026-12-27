"""Write docs/data-report.md (what do we have, what is missing, what looks odd) and docs/data-dictionary.md (every table and column)."""
import re, sqlite3
from . import cards, quality
from .build import DB, SCHEMA
from .cards import ROOT

MADE = '*Made by `python3 -m pipeline report`. Do not edit.*\n'


def table(head, rows):
    clean = lambda c: str('' if c is None else c).replace('|', '/').replace('\n', ' ')
    return '\n'.join(['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head)] + ['| ' + ' | '.join(map(clean, r)) + ' |' for r in rows])


def data_report(log):
    have, wrong, look = quality.check()
    db = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
    total = have['ingredients']
    lines = sum(log['lines'].values())
    out = ['# What is in the data', '', MADE, '## How far are we', '',
           table(('What', 'How many', 'Of all'), [(k, f'{v:,}', f'{v / total:.0%}' if k.startswith('with') else '') for k, v in have.items()]), '',
           f'Of the {lines:,} ingredient lines in the recipes we understand {log["lines"]["sure"] / lines:.0%} with confidence.', '',
           '## Where the nutrition comes from', '', 'A profile always comes from one table. The first table that has the food wins; we never mix.', '',
           table(('Table', 'Foods', 'Links by hand', 'Links by name'), db.execute('''SELECT s.name, (SELECT count(*) FROM nutrition_food f WHERE f.source_id = s.id),
               (SELECT count(*) FROM nutrition_link JOIN nutrition_food f USING (code) WHERE f.source_id = s.id AND how <> 'name'),
               (SELECT count(*) FROM nutrition_link JOIN nutrition_food f USING (code) WHERE f.source_id = s.id AND how = 'name')
               FROM source s WHERE EXISTS (SELECT 1 FROM nutrition_food f WHERE f.source_id = s.id) ORDER BY s.rowid''')), '',
           '## Sources', '', table(('Source', 'Kind', 'Version', 'Our copy', 'Licence'), db.execute('SELECT name, kind, version, retrieved, licence FROM source ORDER BY id')), '',
           '## Wrong', '', '\n'.join(f'- {w}' for w in wrong) or 'Nothing.', '',
           '## Still missing, most used first', '']
    for k in ('no nutrition', 'no weight', 'no Wikidata number'):
        out += [f'**{k.capitalize()}:** ' + ', '.join(f'{i} ({n})' for i, n in look[k]) + '.', '']
    odd = look['numbers that cannot be right']
    out += ['## Numbers to look at', '', 'Foods whose own numbers do not add up. They come from the source like this; we do not change them.', '',
            table(('Ingredient', 'Food', 'Source', 'What'), odd) if odd else 'None.', '',
            '## Links that were thrown away', '', 'The name fitted, but the numbers or a rule did not. Is one of these right after all? Put it in the link file by hand.', '',
            table(('Table', 'Food', 'Would be', 'Why not'), log['links thrown away']), '']
    return '\n'.join(out)


def dictionary():
    """Straight from data/schema.sql, so it is never behind"""
    out = ['# Every table and column', '', MADE, 'The database is `data/knowledge.db`. Open it with any SQLite program, or ask it something:', '',
           '```bash', 'sqlite3 data/knowledge.db "SELECT what, says, source_id, url FROM claim WHERE ingredient_id = \'leek\'"', '```', '']
    db = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
    comment = []
    for line in SCHEMA.read_text(encoding='utf-8').splitlines():
        if m := re.match(r'CREATE (TABLE|VIEW) (\w+)', line):
            name = m[2]
            columns = db.execute(f'PRAGMA table_info({name})').fetchall()
            rows = db.execute(f'SELECT count(*) FROM {name}').fetchone()[0]
            out += [f'## {name}', '', ' '.join(comment), '', f'{rows:,} rows. Columns: ' + ', '.join(f'`{c[1]}`' for c in columns) + '.', '']
            comment = []
        elif line.startswith('--'):
            comment.append(line.strip('- ').strip())
        elif not line.strip():
            comment = []
    return '\n'.join(x for n, x in enumerate(out) if x or out[n - 1])


def write(log):
    (ROOT/'docs/data-report.md').write_text(data_report(log), encoding='utf-8')
    (ROOT/'docs/data-dictionary.md').write_text(dictionary() + '\n', encoding='utf-8')
