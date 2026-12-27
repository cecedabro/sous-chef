"""python3 -m pipeline review [how many] : is this the same food? For a person, not for the AI.

Shows links from data/links at random, with the numbers next to the middle of the other tables. Your answer goes into data/links/checked.csv,
and from then on the app says "checked by a person" at that link. A wrong one is only written down here; you take it out of the file yourself.
"""
import csv
import datetime as dt
import random
import statistics
import sys

from . import tables
from .cards import LINKS
from .link import read

CHECKED = LINKS/'checked.csv'
SHOW = {'energy-kcal': 'kcal', 'water': 'g water', 'protein': 'g protein', 'fat': 'g fat', 'salt': 'g salt'}


def checked():
    """{(table, ingredient, state, food_code)}: what a person called right"""
    return {(r['table'], r['ingredient'], r['state'], r['food_code']) for r in read(CHECKED) if r['right'] == 'yes'}


def main(names):
    many = int(names[0]) if names and names[0].isdecimal() else 20
    if not sys.stdin.isatty():
        sys.exit('This asks questions, so run it in a terminal yourself.')
    done = {(r['table'], r['ingredient'], r['state'], r['food_code']) for r in read(CHECKED)}
    foods = {t: {f.code: f for f in some()} for t, some in tables.READERS.items()}
    links = [(t, r) for t in foods for r in read(LINKS/f'{t}.csv')]
    todo = [(t, r) for t, r in links if (t, r['ingredient'], r['state'], r['food_code']) not in done]
    print(f'{len(done)} of {len(links)} links are checked. y = right, n = wrong, enter = I do not know, q = stop\n')
    for t, r in random.sample(todo, min(many, len(todo))):
        food = foods[t][tables.PREFIX[t] + r['food_code']]
        others = [foods[u][tables.PREFIX[u] + o['food_code']] for u, o in links if o['ingredient'] == r['ingredient'] and o['state'] == r['state'] and u != t]
        print(f"{r['ingredient']}, {r['state']}  =  \"{food.name}\"  ({t}, {'the same' if r['match'] == 'same' else 'the closest there is'})  {food.url or ''}")
        for n, unit in SHOW.items():
            if n in food.values:
                theirs = [o.values[n][0] for o in others if n in o.values]
                print(f'    {food.values[n][0]:g} {unit}' + (f'   (other tables: {statistics.median(theirs):g})' if theirs else ''))
        answer = input('  right? ').strip().lower()
        if answer == 'q':
            break
        if answer in ('y', 'n'):
            with CHECKED.open('a', encoding='utf-8', newline='') as f:
                csv.writer(f, lineterminator='\n').writerow((t, r['ingredient'], r['state'], r['food_code'], 'yes' if answer == 'y' else 'no', dt.date.today().isoformat()))
    if wrong := [r for r in read(CHECKED) if r['right'] == 'no']:
        print('\nCalled wrong. Take these lines out of the files, or put the right code there:')
        print('\n'.join(f"  data/links/{r['table']}.csv: {r['ingredient']},{r['state']},{r['food_code']}" for r in wrong))
