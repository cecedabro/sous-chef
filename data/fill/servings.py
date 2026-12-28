"""For how many people, or how many pieces, when the recipe says it in a way that the app does not read -> data/fill/servings.csv. Run after a build: .venv/bin/python data/fill/servings.py

Two kinds: `people` (then we know what one person gets) and `pieces` (12 muffins: then we know what one muffin has, not how many you eat).
Never an estimate, that is knowledge/portions.yaml. "2 loaves", "1 litre" and "varies" say neither and stay out.
"""
import csv
import html
import re
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
from engine.recipe_text import servings

FILE = ROOT/'data/fill/servings.csv'
HEADER = ('recipe', 'kind', 'number', 'thing', 'says', 'where')

# Read by hand. recipe | people or pieces | number | thing | the words | text = in the text of our copy, page = in a box of the original page that our copy leaves out (at the revision that the recipe names)
BY_HAND = '''
a/american-alfredo-sauce | people | 6 | | could serve 6 as a first course | text
b/beans-and-rice | people | 5 | | you can feed 5 or 6 people | text
b/beef-and-guinness-casserole | people | 4 | | Serves four | text
b/brazilian-feijoada | people | 6 | | The recipe below serves 6 people | text
b/buttery-noodles-with-cheese | people | 2 | | enough for 2 people | text
c/chocolate-truffles | pieces | 24 | truffles | This recipe makes about 24 | text
m/mashed-potatoes | people | 4 | | Yields 4 servings | text
n/not-quite-eggs-benedict | people | 1 | | This recipe serves 1 for a full meal | text
q/quesadilla | people | 1 | | Here are ingredients for one serving | text
s/sprout-salad | people | 2 | | This salad serves two adults | text
b/basic-mayonnaise | people | 12 | | servings = 12 | page
b/beurre-manie | people | 6 | | servings = 6 | page
c/caramel-sauce-i | people | 36 | | servings = 36 | page
c/carrot-jam | people | 50 | | servings = 50 | page
j/jamaican-sorrel-soda | people | 3 | | Servings = 3 | page
l/lamb-sausages-and-grilled-potatoes | people | 6 | | servings=6 | page
o/oat-milk-homemade | people | 8 | | Servings=8 | page
o/out-of-salad-dressing-salad-dressing | people | 12 | | Servings=12 | page
r/raita | people | 5 | | servings = 5 | page
s/sour-cream-dip | people | 16 | | servings = 16 | page
y/yogurt-dip | people | 8 | | servings = 8 | page
n/nut-roll | people | 60 | | Yield = 6 rolls; About 10 servings per roll | page
nl/wentelteefje | people | 4 | | Porties= 4 porties | page
nl/bananenvla | people | 4 | | Porties=4 | page
nl/flan | people | 6 | | Porties = 6 | page
nl/kaiserschmarren | people | 1 | | Porties=1 | page
nl/vegetarische-nasi | people | 4 | | Porties = 4 | page
nl/alplermagronen | people | 4 | | Porties=4 personen | page
s/stuffed-grape-leaves | pieces | 20 | pieces | 20 + | servings
nl/aloo-chaat-indiase-aardappelsalade | people | 2 | | 2/3 | servings
nl/tandoorikip | people | 2 | | 2/3 | servings
nl/banaan-met-ardennerham | people | 2 | | 4 bananen zijn goed voor 2 mensen | servings
nl/vinaigrette | people | 4 | | voor 1 salade voor vier personen | servings
nl/pasta-champignons-room | people | 2 | | Twee | servings
nl/poffertjes | people | 1 | | 16 poffertjes (1 portie) | servings
nl/champignons-als-bijgerecht-en-groentegerecht | people | 4 | | 8 (bijgerecht) / 4 (groentegerecht) | servings
'''
NOT = {'c/cajun-red-beans-and-rice',                         # "6 people for 2-3 days"
       'a/anise-bread-penia', 'a/apple-bars', 'c/cocoa-mix', 'p/papadam-black-gram-flatbread', 'nl/spekdik', 's/socca-italian-chickpea-flatbread',      # a number without the word: pieces or people?
       'y/yorkshire-pudding', 'h/herb-bubble-bread', 'b/banana-chocolate-chip-muffins', 'w/waffles', 'w/whole-wheat-waffles', 'q/quiche-lorraine', 's/slow-cooker-soda-bread-with-spring-herbs', 's/sopaipillas-latin-american-fried-dough',
       'h/hypotonic-sports-drink', 'r/rosemary-grilled-salmon-steaks', 'nl/tonijnsalade', 'nl/pinchos', 'nl/ragout'}         # two answers, or a piece that is not one
A = r'(?:about|approximately|makes|makes about|up to|ongeveer|ca\.|±|~|>|\+|-)*\s*'
N = r'(\d+)(?:\s*(?:–|-|to|tot|or|of)\s*\d+)?'
PEOPLE = re.compile(rf'(?i)^{A}{N}\s*(?:\+|or more|persons?|people|children|servings?|porties[^;]*|mensen of meer|\(side\)|as a meal|as main course|\(als \w+\)|\([^)]*(?:each|bakjes|flensjes|basisrecept|dish)[^)]*\)|[,(].*(?:depending|afhankelijk|hoofdgerecht).*)?(?:;.*)?$')
PIECES = re.compile(rf'(?i)^{A}{N}\s*(dozens?)?\s*(?:ea\.|\+)?\s*(?:[\d.½ -]*-?(?:inch|in|cm)\b\s*(?:\([^)]*\))?\s*)?([^\d,;(]*)')
WHOLE = re.compile(r"(?i)\b(?:loaf|loaves|pies?|pizza'?s?|crusts?|shell|bread|brood|baguettes|round cakes|tourte|reindling|disc|sheet|bowls?|plates|glas\w*|pot\w*|cans?|batches|letter|chocoladeletter|quiche|cake$|half|eacups?|meat|seitan|rolls$)\b")
AMOUNT = re.compile(r'(?i)^[^a-z]*(?:cups?|ml|l|lit\w+|quarts?|gallons?|pints?|ounces?|oz|fl|g|gr|grams?|gram|kg|kilo\w*|pounds?|lbs?|tbsp|tablespoons?|dl|cl)\b')


def read(says):
    """-> (kind, number, thing) or None"""
    says = html.unescape(says).strip()
    if '?' in says or re.match(r'1 or more', says):
        return None
    if m := re.search(r'\((\d+) servings\)', says):
        return 'people', int(m[1]), ''
    if m := PEOPLE.match(says):
        return 'people', int(m[1]), ''
    if says.lower().endswith('about a dozen and a half'):
        return 'pieces', 18, 'pieces'
    m = PIECES.match(says)
    if not m or AMOUNT.match(re.sub(r'^\D*[\d.,–½¼¾⅓⅔ -]+', '', says)) or WHOLE.search(m[3]) or not (m[3].strip() or m[2]):
        return None
    if 'servings' in m[3]:
        return 'people', int(m[1]), ''                       # "8 ea. ½-cup servings"
    return 'pieces', int(m[1]) * (12 if m[2] else 1), m[3].strip(' -."') or 'pieces'


def rows():
    out = {}
    for recipe, says in sqlite3.connect(ROOT/'data/knowledge.db').execute('SELECT id, servings FROM recipe WHERE servings IS NOT NULL ORDER BY id'):
        if servings(says) or recipe in NOT:
            continue
        if found := read(says):
            out[recipe] = (recipe, found[0], str(found[1]), found[2], says, 'servings')
    for line in BY_HAND.strip().splitlines():
        r = tuple(x.strip() for x in line.split('|'))
        out[r[0]] = r
    return [out[r] for r in sorted(out)]


if __name__ == '__main__':
    found = rows()
    with FILE.open('w', encoding='utf-8', newline='') as f:
        f.write('# For how many people or how many pieces a recipe is, when the app cannot read it there. Made by data/fill/servings.py. Do not edit: change the script.\n')
        w = csv.writer(f, lineterminator='\n')
        w.writerow(HEADER)
        w.writerows(found)
    print(len(found), 'recipes:', sum(r[1] == 'people' for r in found), 'for people,', sum(r[1] == 'pieces' for r in found), 'in pieces')
