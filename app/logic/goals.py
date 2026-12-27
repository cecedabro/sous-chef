"""Your week next to official advice: nutrients and food groups. It counts only what you logged, and says so."""
import collections
import re
from pathlib import Path

import yaml

from engine import amounts

ROOT = Path(__file__).resolve().parent.parent.parent


def load(name):
    return yaml.safe_load((ROOT/'knowledge'/name).read_text(encoding='utf-8'))


INTAKE = load('daily-intake.yaml')                      # EU food labels: one number for all adults
EFSA = load('reference-intakes.yaml')                   # EFSA: men and women apart
GUIDELINES = load('guidelines.yaml')                    # Health Council of the Netherlands: food groups
REFERENCES = {'label': 'the EU food label (one number for all adults)', 'men': 'EFSA, men', 'women': 'EFSA, women'}
NOT_AS_SUCH = {'spice', 'herb', 'baking and sweet', 'drink and liquid', 'oil and fat', 'stock and soup', 'sauce and condiment'}       # nobody eats 100 g of these
BY_THE_SPOON = {'lemongrass', 'sun-dried-tomato', 'garlic', 'horseradish', 'capers', 'tamarind', 'maraschino-cherry', 'candied-cherry', 'chili-pepper', 'green-chili-pepper', 'red-chili-pepper', 'jalapeno', 'ghee', 'suet', 'ginger', 'wheat-germ', 'tahini', 'serrano-chili', 'wasabi',
                'desiccated-coconut', 'marzipan', 'salt-pork', 'lardons', 'croutons', 'condensed-milk', 'evaporated-milk', 'lemon', 'parmesan', 'pecorino', 'processed-cheese', 'egg-yolk', 'butter', 'creme-fraiche', 'heavy-cream',
                'mascarpone', 'sultana', 'currant', 'sliced-almond', 'stockfish'}      # nor of these
EATEN_COOKED = {'plant protein and pulse', 'grain, pasta and bread'}
HEAVY = {'meat', 'fish', 'plant protein and pulse', 'grain, pasta and bread', 'potato', 'sweet-potato', 'coconut-milk', 'cream', 'cheese'}      # without these a total says nothing
RICH = {'flour', 'sugar', 'butter'}                     # the same, when the recipe names an amount that we cannot weigh
NAMES = {'epa-and-dha': 'Omega 3 from fish (EPA and DHA)', 'vitamin-b5': 'Vitamin B5'}
BONELESS = re.compile(r'(?i)boneless|filet|fillet|ontbeend|zonder (?:been|bot)|meat|vlees|cooked|gekookt|peeled|gepeld|shelled|minced|gehakt|breast|borst')
NO_GOAL = {'energy-kcal', 'energy-kj', 'energy', 'carbohydrate', 'fat', 'water'}      # a range or a means, not something to get more of
SALT = {'iodine'}                                       # comes mostly from salt, and "salt to taste" has no amount: we would always say too little
WHOLE_DAY = 60                                          # percent of a day's energy. With less, breakfast and lunch are not logged
ENOUGH = 5                                              # meals logged in a week before we say anything about nutrients


def reference(kitchen):
    """The daily amounts you chose: {nutrient: (amount, unit, name)}, with the source. EFSA has no numbers for salt or sugar, there the label stays."""
    choice = kitchen.get('reference', 'label')
    daily = {n: tuple(v) for n, v in INTAKE['amounts'].items()}
    if choice in ('men', 'women'):
        for n, (men, women, unit, _) in EFSA['amounts'].items():
            name = daily[n][2] if n in daily else NAMES.get(n, n.replace('-', ' ').capitalize())
            daily[n] = (men if choice == 'men' else women, unit, name)
    source = EFSA if choice in ('men', 'women') else INTAKE
    return dict(choice=choice, name=REFERENCES[choice], daily=daily, source=source['source'], url=source['url'])


def advice(kitchen):
    """{nutrient: (amount, unit, name, who says it, url)}: your own list, and what only EFSA has, such as fibre and omega 3"""
    mine = reference(kitchen)
    out = {n: (*v, mine['name'], mine['url']) for n, v in mine['daily'].items() if n not in NO_GOAL}
    for n, (men, women, unit, _) in EFSA['amounts'].items():
        if n not in out and men == women:
            out[n] = (men, unit, NAMES.get(n, n.replace('-', ' ').capitalize()), 'EFSA, the same for men and women', EFSA['url'])
    return out


def on_the_plate(k, line, weight):
    """The grams without bones, by the British table, when the line does not say that they are out already"""
    share = k.edible(line.options[0])
    return weight.grams * share[1] if share and 'bone' in share[0] and not BONELESS.search(line.text) else weight.grams


def of_recipe(k, lines):
    """lines: [(Line, Weight or None)] -> (nutrients of the whole dish, how many lines counted, how many lines, names of the heavy things that are not in it)"""
    known = [(l.options[0], on_the_plate(k, l, w), amounts.state_of(l.text)) for l, w in lines if l.sure and w and k.nutrition(l.options[0])]
    heavy = [k.names[l.options[0]] for l, w in lines if l.options and not (l.sure and w and k.nutrition(l.options[0])) and (k.group[l.options[0]] in HEAVY or set(k.family(l.options[0])) & HEAVY or set(k.family(l.options[0])) & RICH and re.search(r'\d', l.text))]
    heavy += [re.sub(r'^[\d\W]+|\(.*', '', l.text)[:40].strip() for l, w in lines if not l.options and (said := amounts.said_weight(l.text)) and (said is amounts.UNSURE or said.grams >= 100)]
    return amounts.nutrition(k, known), len(known), len(lines), list(dict.fromkeys(heavy))


def eaten(kitchen, days):
    """Every ingredient of every logged meal: (ingredient, grams on your plate or None, its state)"""
    for meal in kitchen.meals(days):
        share = meal['eaten'] / meal['servings'] if meal['servings'] else None
        for i, grams, state in kitchen.eaten(meal['id']):
            yield i, grams * share if grams is not None and share is not None else None, state


def amount_of(nutrition, nutrient):
    """Per 100 g, or None when not known. EPA and DHA are advised together."""
    if nutrition.values.get(nutrient, (0, 0, 0, None))[3] == 'below':          # "less than 2": may be nothing
        return 0
    if nutrient == 'epa-and-dha':
        parts = [nutrition.values[x] for x in ('epa', 'dha') if x in nutrition.values]
        return sum(0 if v[3] == 'below' else v[1] for v in parts) * (1000 if parts[0][2] == 'g' else 1) if len(parts) == 2 else None
    return nutrition.values[nutrient][1] if nutrient in nutrition.values else None


def week(k, kitchen, days=7):
    """-> rows (name, amount, unit, percent of the daily amount for the days you logged, foods that give most) and how complete it is"""
    daily, total, best = reference(kitchen)['daily'], collections.Counter(), collections.defaultdict(collections.Counter)
    lines, counted, knows = 0, 0, collections.Counter()
    for i, grams, state in eaten(kitchen, days):
        lines += 1
        nutrition = amounts.profile(k, i, state)
        if grams is None or not nutrition:
            continue
        counted += 1
        for n in daily:
            per_100 = amount_of(nutrition, n)
            if per_100 is not None:
                knows[n] += 1
                total[n] += per_100 * grams / 100
                best[n][i] += per_100 * grams / 100
    meals = kitchen.meals(days)
    logged = len({m['day'] for m in meals}) or 1                                # a week with two days in it is compared with two days
    rows = [dict(id=n, name=name, amount=total[n], unit=unit, goal=per_day * logged, percent=100 * total[n] / (per_day * logged), limit=n in INTAKE['limits'], known=knows[n],
                 best=[i for i, v in best[n].most_common(3) if v]) for n, (per_day, unit, name) in daily.items() if n in total]
    return dict(rows=rows, meals=len(meals), days=logged if meals else 0, lines=lines, counted=counted)


def judged(result):
    """Did we count enough to say anything about nutrients?"""
    return result['meals'] >= ENOUGH and result['lines'] and result['counted'] / result['lines'] >= .6


def few(plate, result):
    """The food group you had least of, by what we could count: under a third of the advice for the days you logged. Grams of a group are a lower limit, so the page says "at least"."""
    if not judged(result) or part_of_a_day(result) < 100:                      # dinners alone say nothing about the fruit and the bread of a day
        return None
    some = [g for g in plate if g['grams'] and g['more'] and g['had'] < g['grams'] * result['days'] / 7 / 3]
    return min(some, key=lambda g: g['had'] / g['grams'], default=None)


def on_the_low_side(result, n=3):
    """The nutrients you got least of: under two thirds of the advice (or of its part for the meals you logged), and only when we knew the number for most of the foods. No opinion otherwise."""
    if not judged(result):
        return []
    share = 100 / part_of_a_day(result)
    rows = [dict(r, percent=r['percent'] * share) for r in result['rows'] if not r['limit'] and r['id'] not in NO_GOAL | SALT and r['percent'] * share < 67 and r['known'] >= .7 * result['counted']]
    return sorted(rows, key=lambda r: r['percent'])[:n]


def part_of_a_day(result):
    """How much of what you eat did you log? 27 = 27% of the energy. Dinners are compared with a part of the advice, not with a whole day. 100 when it is a whole day."""
    energy = next((r['percent'] for r in result['rows'] if r['id'] == 'energy-kcal'), 100)
    return 100 if energy >= WHOLE_DAY else max(energy, 5)


def food_group(k, ingredient):
    """Which guidelines this ingredient counts for. A peanut is a nut; bacon is processed meat and not red meat."""
    family, out = set(k.family(ingredient)), []
    for name, rule in GUIDELINES['food'].items():
        if family & set(rule.get('not', ())):
            continue
        if k.group[ingredient] in rule['groups'] or family & set(rule.get('also', ())):
            out.append(name)
    if 'processed-meat' in out and 'red-meat' in out:
        out.remove('red-meat')
    return out


def plate(k, kitchen, days=7):
    """-> the guidelines with how many grams you had of each, and from what"""
    grams, foods = collections.Counter(), collections.defaultdict(collections.Counter)
    for i, g, state in eaten(kitchen, days):
        for name in food_group(k, i) if g else ():
            real = g * amounts.when_cooked(k, i, state) if name == 'pulses' else g      # the advice is about cooked beans
            grams[name] += real
            foods[name][i] += real
    return [dict(id=name, **rule, had=grams[name], percent=100 * grams[name] / rule['grams'] if rule['grams'] else None, foods=[i for i, _ in foods[name].most_common(4)])
            for name, rule in GUIDELINES['food'].items()]


def foods_with(k, nutrient, avoid=lambda i: False):
    """[(per 100 g as you eat it, ingredient, its nutrition)], the most first. avoid: what must not be proposed to you."""
    got = []
    for i in k.names:
        if k.group[i] in NOT_AS_SUCH or i in BY_THE_SPOON or i.endswith(('-zest', '-peel', '-powder', '-flour')) or len(k.used_in.get(i, ())) < 5 or avoid(i):
            continue
        nutrition = amounts.profile(k, i, 'cooked') if k.group[i] in EATEN_COOKED else k.nutrition(i)
        if k.group[i] in EATEN_COOKED and nutrition and nutrition.state not in ('cooked', 'tinned', 'as-sold'):
            continue
        per_100 = nutrition and nutrition.note == 'same food' and nutrition.state != 'dried' and amount_of(nutrition, nutrient)
        if per_100:
            got.append((per_100, i, nutrition))
    return sorted(got, key=lambda x: (-x[0], x[1]))


def rich_in(k, nutrient, n=8, stock=(), avoid=lambda i: False):
    """The ingredients of foods_with: up to three that you have at home, then the others"""
    top = [i for _, i, _ in foods_with(k, nutrient, avoid)[:40]]
    return [i for i in top if i in stock][:3] + [i for i in top if i not in stock][:n]
