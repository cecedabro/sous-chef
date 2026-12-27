"""Your week next to official advice: nutrients and food groups. It counts only what you logged, and says so."""
import collections
from pathlib import Path

import yaml

from engine import amounts

ROOT = Path(__file__).resolve().parent.parent


def load(name):
    return yaml.safe_load((ROOT/'knowledge'/name).read_text(encoding='utf-8'))


INTAKE = load('daily-intake.yaml')                      # EU food labels: one number for all adults
EFSA = load('reference-intakes.yaml')                   # EFSA: men and women apart
GUIDELINES = load('guidelines.yaml')                    # Health Council of the Netherlands: food groups
REFERENCES = {'label': 'the EU food label (one number for all adults)', 'men': 'EFSA, men', 'women': 'EFSA, women'}
NOT_AS_SUCH = {'spice', 'herb', 'baking and sweet', 'drink and liquid', 'oil and fat', 'stock and soup'}       # nobody eats 100 g of these


def reference(kitchen):
    """The daily amounts you chose: {nutrient: (amount, unit, name)}, with the source. EFSA has no numbers for salt or sugar, there the label stays."""
    choice = kitchen.get('reference', 'label')
    daily = {n: tuple(v) for n, v in INTAKE['amounts'].items()}
    if choice in ('men', 'women'):
        for n, (men, women, unit, _) in EFSA['amounts'].items():
            name = daily[n][2] if n in daily else n.replace('-', ' ').capitalize()
            daily[n] = (men if choice == 'men' else women, unit, name)
    source = EFSA if choice in ('men', 'women') else INTAKE
    return dict(choice=choice, name=REFERENCES[choice], daily=daily, source=source['source'], url=source['url'])


def of_recipe(k, lines):
    """lines: [(Line, Weight or None)] -> (nutrients of the whole dish, how many lines counted, how many lines)"""
    known = [(l.options[0], w.grams) for l, w in lines if w and k.nutrition(l.options[0])]
    return amounts.nutrition(k, known), len(known), len(lines)


def eaten(kitchen, days):
    """Every ingredient of every logged meal: (ingredient, grams on your plate or None)"""
    for meal in kitchen.meals(days):
        share = meal['eaten'] / meal['servings'] if meal['servings'] else None
        for i, grams in kitchen.eaten(meal['id']):
            yield i, grams * share if grams is not None and share is not None else None


def amount_of(nutrition, nutrient):
    """Per 100 g, or None when not known. EPA and DHA are advised together."""
    if nutrition.values.get(nutrient, (0, 0, 0, None))[3] == 'below':          # "less than 2": may be nothing
        return 0
    if nutrient == 'epa-and-dha':
        parts = [nutrition.values[x] for x in ('epa', 'dha') if x in nutrition.values]
        return sum(v[1] for v in parts) * (1000 if parts[0][2] == 'g' else 1) if len(parts) == 2 else None
    return nutrition.values[nutrient][1] if nutrient in nutrition.values else None


def week(k, kitchen, days=7):
    """-> rows (name, amount, unit, percent of the daily amount times 7, foods that give most) and how complete it is"""
    daily, total, best = reference(kitchen)['daily'], collections.Counter(), collections.defaultdict(collections.Counter)
    lines = counted = 0
    for i, grams in eaten(kitchen, days):
        lines += 1
        nutrition = k.nutrition(i)
        if grams is None or not nutrition:
            continue
        counted += 1
        for n in daily:
            per_100 = amount_of(nutrition, n)
            if per_100 is not None:
                total[n] += per_100 * grams / 100
                best[n][i] += per_100 * grams / 100
    rows = [dict(id=n, name=name, amount=total[n], unit=unit, goal=per_day * days, percent=100 * total[n] / (per_day * days), limit=n in INTAKE['limits'],
                 best=[i for i, v in best[n].most_common(3) if v]) for n, (per_day, unit, name) in daily.items() if n in total]
    meals = kitchen.meals(days)
    return dict(rows=rows, meals=len(meals), days=len({m['day'] for m in meals}), lines=lines, counted=counted)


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
    for i, g in eaten(kitchen, days):
        for name in food_group(k, i) if g else ():
            grams[name] += g
            foods[name][i] += g
    return [dict(id=name, **rule, had=grams[name], percent=100 * grams[name] / rule['grams'] if rule['grams'] else None, foods=[i for i, _ in foods[name].most_common(4)])
            for name, rule in GUIDELINES['food'].items()]


def rich_in(k, nutrient, n=8, stock=()):
    """Foods with the most of it per 100 g, what you have at home first. Only foods people eat by the plate."""
    got = []
    for i in k.names:
        if k.group[i] in NOT_AS_SUCH or len(k.used_in.get(i, ())) < 5:
            continue
        nutrition = k.nutrition(i)
        per_100 = nutrition and nutrition.note == 'same food' and nutrition.state != 'dried' and amount_of(nutrition, nutrient)
        if per_100:
            got.append((per_100, i))
    top = [i for _, i in sorted(got, key=lambda x: -x[0])[:40]]
    return [i for i in top if i in stock][:3] + [i for i in top if i not in stock][:n]
