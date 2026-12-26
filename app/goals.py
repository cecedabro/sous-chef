"""Your week in nutrients, next to the official daily amounts of the EU. It counts only what you logged, and says so."""
from pathlib import Path
import yaml
from engine import amounts

ROOT = Path(__file__).resolve().parent.parent
INTAKE = yaml.safe_load((ROOT/'knowledge/daily-intake.yaml').read_text(encoding='utf-8'))
WHOLE_DISH = 1

def of_recipe(k, lines):
    """lines: [(Line, Weight or None)] -> (nutrients of the whole dish, how many lines counted, how many lines)."""
    known = [(l.options[0], w.grams) for l, w in lines if w and k.nutrition(l.options[0])]
    return amounts.nutrition(k, known), len(known), len(lines)

def week(k, kitchen, days=7):
    """-> rows (name, amount, unit, % of the daily amount times 7, foods that give most) and how complete it is"""
    total, best, lines, counted, meals = {}, {}, 0, 0, kitchen.meals(days)
    for m in meals:
        share = m['eaten'] / m['servings'] if m['servings'] else None
        for i, g in kitchen.eaten(m['id']):
            lines += 1; n = k.nutrition(i)
            if g is None or share is None or not n: continue
            counted += 1
            for x in INTAKE['amounts']:
                if x in n.values:
                    v = n.values[x][1] * g * share / 100; total[x] = total.get(x, 0) + v; best.setdefault(x, {}); best[x][i] = best[x].get(i, 0) + v
    rows = []
    for x, (per_day, unit, name) in INTAKE['amounts'].items():
        if x in total: rows.append(dict(id=x, name=name, amount=total[x], unit=unit, goal=per_day * days, percent=100 * total[x] / (per_day * days), limit=x in INTAKE['limits'], best=[k.names[i] for i, _ in sorted(best[x].items(), key=lambda y: -y[1])[:3]]))
    return dict(rows=rows, meals=len(meals), days=len({m['day'] for m in meals}), lines=lines, counted=counted)

def rich_in(k, nutrient, n=8, stock=()):
    """Foods with the most of it per 100 g, what you have at home first. Spices and powders are left out: nobody eats 100 g of them."""
    skip = {'spice', 'herb', 'baking and sweet', 'drink and liquid', 'oil and fat', 'stock and soup'}
    got = [(i, v.values[nutrient][1]) for i in k.names if k.group[i] not in skip and len(k.used_in.get(i, ())) >= 5 and (v := k.nutrition(i)) and v.note == 'same food' and nutrient in v.values]
    top = [i for i, _ in sorted(got, key=lambda x: -x[1])[:40]]
    return [i for i in top if i in stock][:3] + [i for i in top if i not in stock][:n]
