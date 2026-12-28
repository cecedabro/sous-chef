"""What a cup, a piece or a slice weighs, for foods in our recipes that had no such weight -> data/fill/weights.csv. Run: .venv/bin/python data/fill/weights.py

Every line says in which row of which table it stands. The grams are read there by this script, never typed. Europe first; America (us:) where Europe has nothing.
A cup or a spoon is written as grams per decilitre, as everywhere in the app: the spoons in our recipes are American, the Norwegian ones are smaller.
Not here: chicken wings, because some recipes count half ones and the tables weigh them with the bone or without the skin; a slab of spareribs and a cup of crumbled
cornbread, because no table weighs them; a boneless pork loin roast, because the only one is a whole loin of 2.2 kg; ground crayfish; a loaf of bread; bay leaves and fresh oregano, because no table weighs them.
Bacon and mint are weighed raw: a slice of bacon that is fried already weighs less than half.
Only the food itself. For a cup or a spoon a food that is as heavy may stand in, and then it says `close`; for a piece never.
"""
import csv, gzip, io, json, re, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))
from pipeline.tables import CUP, SPOON, TEASPOON

FILE = ROOT/'data/fill/weights.csv'
HEADER = ('ingredient', 'unit', 'grams', 'table', 'food_code', 'row', 'match')
OUNCE = .29574                                               # an American fluid ounce, in decilitres

# ingredient, unit | table:food | the words of the row in that table | close, when it is another food that is as heavy
CHOSEN = '''
flour, bread and the like
self-rising-flour, decilitre | us:168895 | cup
whole-wheat-flour, decilitre | no:05.006 | decilitre
corn-flour, decilitre | us:170290 | cup
corn-tortilla, piece | no:05.248 | pcs
flour-tortilla, piece large | no:05.381 | pcs (large)
flour-tortilla, piece small | no:05.381 | pcs (small)
meat and fish
bacon, slice | us:168277 | slice raw
ham, slice | no:03.106 | slice
salami, slice | no:03.163 | slice
hot-dog, piece | no:03.150 | pcs
oyster, piece | no:04.058 | pcs
mussel, piece | no:04.053 | pcs
mussel, decilitre | no:04.053 | decilitre
anchovy, fillet | no:04.086 | pcs
dairy and egg
hard-boiled-egg, piece | no:02.026 | pcs
butter, stick | us:173430 | stick
ricotta, decilitre | us:170851 | cup
evaporated-milk, decilitre | us:171276 | cup
emmental, slice | no:01.050 | slice
monterey-jack, slice | us:170844 | slice (1 oz)
vegetables
bell-pepper, piece | no:06.048 | pcs
yellow-bell-pepper, piece | no:06.048 | pcs
zucchini, piece | no:06.085 | pcs
zucchini, decilitre chopped | us:169291 | cup, chopped
zucchini, decilitre sliced | us:169291 | cup, sliced
zucchini, slice | no:06.085 | slice
eggplant, piece | no:06.015 | pcs
eggplant, slice | no:06.015 | slice
eggplant, decilitre | us:169228 | cup, cubes
corn, piece | no:06.044 | pcs
sweet-potato, decilitre | us:168482 | cup, cubes
avocado, decilitre | us:171705 | cup, cubes
green-bean, decilitre | us:169961 | cup 1/2" pieces
broccoli, decilitre | us:170379 | cup chopped
cauliflower, decilitre | us:169986 | cup chopped (1/2" pieces)
cabbage, head | no:06.037 | pcs
white-cabbage, head | no:06.037 | pcs
romaine-lettuce, head | us:169247 | head
lettuce, leaf | us:169249 | leaf outer
garlic, head | no:06.038 | pcs
chili-pepper, piece | no:06.115 | pcs
shallot, piece | no:06.124 | pcs (small)
green-olive, decilitre | no:06.556 | decilitre
black-olive, decilitre | no:06.611 | decilitre
capers, decilitre | no:06.129 | decilitre
pickle, piece medium | us:169379 | medium (3-3/4" long)
pickle, piece large | us:169379 | large (4" long)
fruit
lime, piece | no:06.603 | pcs
date, piece | no:06.527 | pcs (small)
date, decilitre | us:171726 | cup, chopped
pineapple, decilitre | us:169124 | cup, chunks
desiccated-coconut, decilitre | us:168586 | cup, shredded | close
coconut, decilitre | us:170169 | cup, shredded
wave 3: what stops the most recipes (cooked = weighed after cooking)
chicken, decilitre cooked | us:172395 | cup, chopped or diced
turkey, decilitre cooked | us:172395 | cup, chopped or diced | close
mixed-meat, decilitre cooked | us:172395 | cup, chopped or diced | close
ham, decilitre | us:168284 | cup
cooked-ham, decilitre | us:168284 | cup
bacon, slice cooked | us:167914 | slice cooked
chicken-thigh, piece | no:03.330 | pcs
pork-chop, piece | us:168251 | chop
pork-tenderloin, piece | us:168312 | roast (Yield from 1 raw roast, with refuse, weighing 504g)
beef-steak, piece top sirloin | us:169551 | steak
beef-steak, piece tenderloin | us:169545 | steak
pepperoni, slice | us:174575 | piece
pigeon, piece | us:171079 | squab
cod, fillet | no:04.326 | fillet
haddock, fillet | us:171964 | fillet
tilapia, fillet | us:175176 | fillet
red-snapper, fillet | us:173698 | fillet
shrimp, piece large | no:04.340 | pcs
sugar, cube | no:09.002 | pcs
feta, decilitre | no:01.188 | decilitre
coconut-milk, can small | no:06.701 | box (small)
kidney-bean, can drained | us:174285 | can drained solids
split-pea, decilitre | us:172428 | cup
edamame, decilitre | us:168410 | cup
wheat-germ, decilitre | us:168892 | cup
tapioca-starch, decilitre | us:169698 | cup | close
matzo, piece | us:172740 | matzo
english-muffin, piece | us:174994 | muffin
cracker, piece | us:172746 | cracker square
graham-cracker, piece | us:174957 | large rectangular piece or 2 squares or 4 small rectangular pieces
wafer, piece | us:174973 | medium
cake-mix, package | us:174947 | package (18.50 oz)
sauce, stock and drink
stock, decilitre | no:12.004 | decilitre
stock-cube, cube | us:171562 | cube
fish-sauce, decilitre | us:174531 | tbsp
tomato-sauce, decilitre | us:170054 | cup
tomato-puree, decilitre | no:06.080 | decilitre
jam, decilitre | no:06.792 | decilitre
horseradish, decilitre | us:173472 | tbsp
tamarind-paste, decilitre | us:167763 | cup, pulp | close
teriyaki-sauce, decilitre | us:171167 | cup
white-wine, decilitre | no:13.031 | decilitre
wine, decilitre | no:13.031 | decilitre
sherry, decilitre | no:13.018 | decilitre
brandy, decilitre | us:174817 | fl oz | close
cognac, decilitre | us:174817 | fl oz | close
rum, decilitre | us:174817 | fl oz
dark-rum, decilitre | us:174817 | fl oz
vodka, decilitre | us:174818 | fl oz
whisky, decilitre | us:174819 | fl oz
bourbon, decilitre | us:174819 | fl oz
tequila, decilitre | us:174818 | fl oz | close
gin, decilitre | us:174818 | fl oz | close
coffee-liqueur, decilitre | us:175097 | fl oz
orange-liqueur, decilitre | no:13.014 | decilitre
sake, decilitre | us:167723 | fl oz
sweet things, nuts and seeds
chocolate-chips, decilitre | us:167976 | cup chips (6 oz package)
marshmallow, decilitre | us:167995 | cup of miniature
golden-syrup, decilitre | no:09.015 | decilitre | close
mixed-nuts, decilitre | us:168599 | cup
sesame-seed, decilitre | no:05.147 | decilitre
gelatin, leaf | no:12.110 | pcs
yeast, decilitre | us:175043 | tbsp | close
instant-coffee, decilitre | us:171893 | tsp
vanilla-sugar, decilitre | no:09.108 | teaspoon
herbs and spices
black-pepper, decilitre | us:170931 | tbsp, ground
white-pepper, decilitre | us:170933 | tbsp, ground
chile-powder, decilitre | us:171319 | tbsp
allspice, decilitre | us:171315 | tbsp
garam-masala, decilitre | us:170924 | tbsp | close
mustard-powder, decilitre | us:170929 | tbsp
cardamom, decilitre | us:170919 | tbsp, ground
fennel-seed, decilitre | us:171323 | tbsp, whole
anise, decilitre | us:171316 | tbsp, whole
mace, decilitre | us:170927 | tbsp
basil, leaf | us:172232 | leaves
mint, leaf | us:173475 | leaves
parsley, sprig | us:170416 | sprigs
cilantro, sprig | us:169997 | sprigs
dill, sprig | us:172233 | sprigs
'''


def american():
    """{food: [(amount, words, grams)]}"""
    box = zipfile.ZipFile(ROOT/'data/sources/usda-sr-legacy/sr-legacy-2018-04.zip')
    out = {}
    for r in csv.DictReader(io.TextIOWrapper(box.open('FoodData_Central_sr_legacy_food_csv_2018-04/food_portion.csv'), encoding='utf-8')):
        out.setdefault('us:' + r['fdc_id'], []).append((float(r['amount'] or 0), r['modifier'] or r['portion_description'], float(r['gram_weight'])))
    return out


def norwegian():
    foods = json.loads(gzip.decompress((ROOT/'data/sources/norwegian-food-table/foods.json.gz').read_bytes()))['foods']
    return {'no:' + f['foodId']: [(1, p['portionName'], p['quantity']) for p in f['portions'] if p['unit'] == 'g'] for f in foods}


def per_decilitre(words, grams):
    """A row like "tbsp, ground" -> grams per decilitre"""
    size = {'cup': CUP, 'tbsp': SPOON, 'tsp': TEASPOON, 'fl oz': OUNCE, 'decilitre': 1, 'teaspoon': .05}[re.match(r'cup|tbsp|tsp|fl oz|decilitre|teaspoon', words)[0]]
    return grams / size


def rows():
    portions, out = {**american(), **norwegian()}, []
    for line in CHOSEN.strip().splitlines():
        if '|' not in line:
            continue                                         # a heading
        what, code, words, *close = (x.strip() for x in line.split('|'))
        ingredient, unit = what.split(', ', 1)
        found = [(amount, grams) for amount, w, grams in portions.get(code, ()) if w == words and amount]
        if not found:
            raise SystemExit(f'{ingredient}: no row "{words}" at {code}. Did the table change?')
        amount, grams = found[0]
        one = per_decilitre(words, grams / amount) if unit.startswith('decilitre') else grams / amount
        out.append((ingredient, unit, f'{one:.1f}' if one >= 1 else f'{one:.2f}', {'us': 'usda-sr-legacy', 'no': 'norwegian-food-table'}[code[:2]], code[3:], f'{amount:g} {words} = {grams:g} g', 'close' if close else 'same'))
    return out


if __name__ == '__main__':
    found = rows()
    with FILE.open('w', encoding='utf-8', newline='') as f:
        f.write('# What a cup, a piece or a slice weighs, where we had nothing. Made by data/fill/weights.py, where the choices are. Do not edit: change the script.\n')
        w = csv.writer(f, lineterminator='\n')
        w.writerow(HEADER)
        w.writerows(found)
    print(f'{len(found)} weights for {len({r[0] for r in found})} ingredients')
