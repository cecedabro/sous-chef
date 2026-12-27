"""Numbers where the table we use stands alone: potato with 22.9 µg selenium, and four other tables say 0 to 0.4.

Then we do not know, so the app leaves that one number out. The rest of the profile stays, and every table still shows on the page of the ingredient.
"""
import collections
import statistics

import yaml

from .cards import ROOT

OTHERS = 2                      # so many other tables must have the number
TIMES = 3                       # and ours must be more than so many times their middle one
MATTERS = .05                   # and more than this part of what you need in a day


def read(db):
    """-> [(ingredient, state, code, nutrient, amount, middle of the others, how many others)]"""
    daily = {n: v[0] for n, v in yaml.safe_load((ROOT/'knowledge/daily-intake.yaml').read_text(encoding='utf-8'))['amounts'].items()}
    daily |= {n: v[0] for n, v in yaml.safe_load((ROOT/'knowledge/reference-intakes.yaml').read_text(encoding='utf-8'))['amounts'].items() if n not in daily}
    found = collections.defaultdict(dict)                                      # (ingredient, state, nutrient) -> {table: (code, amount)}
    q = """SELECT ingredient_id, state, nutrient, source_id, code, amount FROM nutrition_link JOIN nutrition_food USING (code) JOIN nutrition_value USING (code)
           WHERE match = 'same' ORDER BY ingredient_id, state, code"""
    for i, state, n, table, code, amount in db.execute(q):
        if n in daily:
            found[i, state, n].setdefault(table, (code, amount))
    out = []
    for (i, state, n), some in found.items():
        for table, (code, amount) in some.items():
            others = [a for t, (_, a) in some.items() if t != table]
            if len(others) >= OTHERS and amount > MATTERS * daily[n] and amount > TIMES * (middle := statistics.median(others)):
                out.append((i, state, code, n, amount, middle, len(others)))
    return out
