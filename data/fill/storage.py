#!/usr/bin/env python3
"""How long a food keeps, as far as a source we may copy says it. Writes data/fill/storage.csv.

The only source now is "choose and keep" of the Wikibooks Cookbook (CC BY-SA 4.0), in the table guide of the database.
It is written by volunteers, not an official source. Below, by hand: the number of days, and the words it was read from.
The script stops when those words are no longer in the text.
Read by these rules: of a range the shortest; "a couple of" is 2; "a few", "several" and "months" without a number say
nothing; a month is 30 days; "up to a week" is 7. Nothing for fresh meat and fish: they have a use-by date.
"""
import csv, sqlite3, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent; sys.path.insert(0, str(ROOT))
from engine.knowledge import DB                                        # noqa: E402
from engine.matching import load_list                                  # noqa: E402

OUT = ROOT/'data/fill/storage.csv'
COLUMNS = ['ingredient', 'place', 'state', 'days', 'use_by', 'words', 'url']
USE_BY_GROUPS = {'meat', 'fish'}                                        # when fresh: ask for the date on the pack, never an estimate
NOT_FRESH = ('canned-', 'dried-', 'salt-', 'stockfish', 'bonito')

# ingredient | place | state ('' = as you buy it) | days | the words
ROWS = """
acorn-squash|cupboard||30|keep for about a month when stored in a cool, dry place
apple-cider|fridge||7|keep for around a week
apple|cupboard||42|store well in a cold place for 6 weeks
apricot|fridge|ripe|7|keep for up to a week in the fridge
artichoke|fridge||7|for up to 1 week
avocado|fridge|ripe|7|stored in the fridge for up to a week
banana-blossom|fridge||3|for up to three days
basil|cupboard||1|keep only for 1 or 2 days
beetroot|fridge||7|should last up to one week
bilberry|fridge||7|stored in the fridge for the short-term (about one week)
bitter-melon|fridge||3|in the refrigerator for 3–5 days
blackberry|fridge||7|eaten within a week after purchase
blackcurrant|fridge||7|for about one week
blueberry|fridge||14|up to two weeks
bread|cupboard||1|at room temperature for up to a day or so
brussels-sprout|fridge||7|about a week in the fridge
carrot|fridge||30|for about one month in the fridge
cauliflower|fridge||21|for about 3 weeks
chayote|fridge||30|in plastic for up to one month
chayote|fridge|cut|3|for 3 to 5 days
cherimoya|fridge|ripe|4|for up to 4 days
chia-seed|fridge|soaked|7|consumed within a week
coconut|cupboard||7|only last about a week
collard-greens|fridge||7|for about a week
condensed-milk|fridge|opened|14|for up to a couple weeks
cucumber|fridge||7|for a week or two
cream|fridge||7|lasts a week or two
culantro|fridge||7|for a week or so
curry-leaf|fridge||7|for 1–2 weeks or so
dulce-de-leche|fridge|opened|30|for around a month
emmental|fridge||60|for about 2 months
fig|fridge||2|for a couple days at most
galangal|fridge||7|for approximately one week
ginger|fridge||7|from 1–4 weeks
gnocchi|fridge||2|for a couple days
gooseberry|fridge||7|for about 1–2 weeks
grapefruit|cupboard||7|for about 1 week post-purchase
spring-onion|fridge||14|for up to a couple weeks
guava|fridge|ripe|7|for up to a week
horseradish|fridge||14|for up to a couple weeks
kefir|fridge||8|for up to 8–10 days
kohlrabi|fridge||14|for a couple weeks to a month
leek|fridge||14|for a couple weeks
lentil|fridge|cooked|7|on the order of a week in the fridge
longan|fridge||7|for about 1–2 weeks
lychee|fridge||14|for a couple weeks
malabar-spinach|cupboard||2|for a couple days
nopales|fridge||7|for about a week
passion-fruit|fridge|ripe|7|up to 1 week
pomegranate|fridge||60|for up to 2 months
pomegranate|cupboard||30|for up to a month
pomegranate|freezer|seeds|90|for up to 3 months
raspberry|fridge||2|within 2–3 days of purchase
daikon|fridge||14|for a couple weeks
"""


def rows(guide, ingredients):
    """guide: {ingredient: (text, url)}. ingredients: load_list()[0]"""
    fresh_animal = [i for i, _, _, group, storage, *_ in ingredients
                    if storage == 'fresh' and group in USE_BY_GROUPS and not i.startswith(NOT_FRESH)]
    out = [[i, '', '', '', 'yes', '', ''] for i in fresh_animal]
    for line in ROWS.strip().split('\n'):
        i, place, state, number, said = line.split('|')
        text, url = guide[i]
        if said not in text:
            raise SystemExit(f'{i}: the text no longer says "{said}"')
        if i not in fresh_animal:
            out.append([i, place, state, int(number), '', said, url])
    return sorted(out, key=lambda r: (r[0], r[1], r[2]))


def main():
    k = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
    guide = {i: (text, url) for i, text, url in k.execute("SELECT ingredient_id, text, url FROM guide WHERE topic = 'choose-and-keep'")}
    out = rows(guide, load_list()[0])
    with OUT.open('w', encoding='utf-8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(COLUMNS)
        w.writerows(out)
    print(f'{len(guide)} texts; {len({r[0] for r in out if r[3]})} foods with days, {sum(r[4] == "yes" for r in out)} with a use-by date')


if __name__ == '__main__':
    main()
