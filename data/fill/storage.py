#!/usr/bin/env python3
"""Which product of the Voedingscentrum's Bewaarwijzer is which ingredient of ours, and which foods have a use-by date.

Writes data/fill/storage.csv: ingredient, use_by, product names. It reads our copy of their list, which is not in git
(data/sources/voedingscentrum/source.yaml). With --days FILE it also writes their days to that file: keep it outside git,
because their terms do not allow copying their list and nobody said yes yet.
"""
import argparse, csv, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent; sys.path.insert(0, str(ROOT))
from engine.matching import key, load_list                             # noqa: E402

COPY = Path.home()/'sous-chef-sources/voedingscentrum/vc-bewaarwijzer.json'
OUT = ROOT/'data/fill/storage.csv'
PLACES = (('fridge', 'DaysInFridge'), ('freezer', 'MonthsInFreezer'), ('cupboard', 'DaysOutsideFridge'), ('fruit bowl', 'DaysInFruitBowl'))
RAW = ('', 'rauw', 'vers', 'onbereid')                                  # what may stand after the comma: the food as you buy it
FAT = re.compile(r'^(?:vol|halfvol|mager|volle|halfvolle|magere|naturel|gezouten|ongezouten|\d+\+)$')     # kinds of the same food: all count, the shortest wins
USE_BY_GROUPS = {'meat', 'fish'}                                        # when fresh: never an estimate
UNITS = {'dag': 1, 'dagen': 1, 'week': 7, 'weken': 7, 'maand': 30, 'maanden': 30, 'jaar': 365}
NOT_A_USE_BY = ('tinned', 'canned-', 'dried-', 'stockfish', 'bonito')     # keeps for years unopened
PRECUT = re.compile(r'(?i)^(?:voorgesneden|geschild en gesneden|voorverpakte)')      # their use-by line is about the cut pack, not the whole vegetable
NEVER = {'peppermint': 'their Pepermunt is the sweet, not the herb'}


def days(text):
    """The shortest of what they say, in days: '3-7 dagen' -> 3, '9 maanden tot 1 jaar' -> 270. None: no number."""
    text = (text or '').lower()
    if 'geschikt' in text or 'niet invriezen' in text:
        return None
    units = re.findall(r'dagen|dag|weken|week|maanden|maand|jaar', text)
    number = re.search(r'\d+', text)
    return int(number[0]) * UNITS[units[0]] if number and units else None


def products():
    some = [x for x in json.loads(COPY.read_text(encoding='utf-8')) if not x['IsDeprecated']]
    out = {}
    for x in some:
        first, *rest = [p.strip() for p in x['Name'].split(',')]
        rest = [p.lower() for p in rest]
        if all(p in RAW or FAT.match(p) for p in rest):
            out.setdefault(key(first), []).append(x)
    return out


def link():
    """-> [(ingredient, use_by, [products])] for every ingredient we can say something about"""
    ing, alias, _, _ = load_list()
    found, dutch = products(), {}
    for (name, language), i in alias.items():
        if language == 'nl':
            dutch.setdefault(i, []).append(name)
    rows = []
    for i, english, nl, group, storage, *_ in ing:
        some = []
        for name in (nl, *dutch.get(i, ())):
            some = found.get(key(name), [])
            if some:
                break
        if i in NEVER:
            some = []
        use_by = storage == 'fresh' and group in USE_BY_GROUPS and not i.startswith(NOT_A_USE_BY) or any(x['UseBy'] and not PRECUT.match(x['UseBy']) for x in some)
        if some or use_by:
            rows.append((i, use_by, some))
    return rows, len(ing)


def main():
    args = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    args.add_argument('--days', help='also write their days to this file, outside git')
    args = args.parse_args()
    rows, total = link()
    with OUT.open('w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(['ingredient', 'use_by', 'products'])
        w.writerows([i, 'yes' if use_by else '', ' | '.join(x['Name'] for x in some)] for i, use_by, some in rows)
    numbers = []
    for i, use_by, some in rows:
        for place, field in PLACES:
            there = [d for x in some if (d := days(x[field]))]
            if there and not use_by:
                state = 'opened' if any(x['HasPackaging'] for x in some) else 'loose'
                numbers.append([i, place, state, min(there)])
    if args.days:
        if ROOT in Path(args.days).resolve().parents:
            raise SystemExit('their days do not go in this repo')
        with open(args.days, 'w', encoding='utf-8', newline='') as f:
            w = csv.writer(f, lineterminator='\n')
            w.writerow(['ingredient', 'place', 'state', 'days'])
            w.writerows(numbers)
    print(f'{total} ingredients: {len(rows)} linked or use-by, {sum(u for _, u, _ in rows)} use-by, {len({n[0] for n in numbers})} with a number of days')


if __name__ == '__main__':
    main()
