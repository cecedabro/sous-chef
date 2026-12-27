"""One small push a day, always with the reason. "Not for me" makes that kind come back less.

No push says anything about weight, and none makes you feel guilty. What must be used first always wins.
"""
import random
from engine import ideas
from . import goals

KINDS = {'use_soon': 'food that must be used', 'new_cuisine': 'a cuisine you have not tried', 'new_method': 'a method you have not used', 'surprise': 'an unusual combination', 'nutrient': 'nutrients you got little of'}
ENOUGH = 5          # meals logged in a week before we say anything about nutrients

def of_the_day(k, finder, kitchen, recipe_cuisine):
    """-> dict(kind, text, because, link, link_text, picture: an ingredient) or None"""
    today = kitchen.today(); stock = kitchen.stock(); mine = kitchen.get('allergies', []); no = kitchen.get('not_for_me', {})
    due = sorted(((x.days(today), i) for i, x in stock.items() if x.days(today) is not None and 0 <= x.days(today) <= 2))
    if due:
        d, i = due[0]
        when = ('today', 'tomorrow', 'in 2 days')[d]
        text = f"Use the {k.names[i]} {when if d < 2 else 'within 2 days'}{' at the latest' if d == 1 else ''}." if stock[i].date_kind == 'use_by' else f"The {k.names[i]} is best before {when if d < 2 else 'the day after tomorrow'}. A good reason to cook with it."
        return dict(kind='use_soon', text=text, because=['the date you filled in'], picture=i, link=f'/cook?q={k.names[i]}', link_text=f'Cook with {k.names[i]}')
    rnd = random.Random(today.toordinal()); kinds = [x for x in KINDS if x != 'use_soon' and rnd.random() < .5 ** no.get(x, 0)]; rnd.shuffle(kinds)
    for kind in kinds:
        got = MAKE[kind](k, finder, kitchen, stock, mine, rnd, recipe_cuisine)
        if got: return dict(kind=kind, **got)

def _new_cuisine(k, finder, kitchen, stock, mine, rnd, recipe_cuisine):
    done = {c for m in kitchen.meals() for c in recipe_cuisine.get(m['recipe'], ())}; new = sorted(set(k.cuisines) - done - {'american'})
    if not new: return None
    c = rnd.choice(new); hits = [h for h in finder.find(stock, mine=mine, limit=2000) if h.id in k.cuisines[c]][:5]
    if not hits: return None
    h = rnd.choice(hits); miss = ', '.join(h.missing[:4]) + (' and more' if len(h.missing) > 4 else '')
    return dict(text=f'Try something {c.title()}: {h.title}.', because=[f'you have not logged a {c.title()} dish yet', f'you miss: {miss}' if miss else 'you have everything we recognise in it'], link=f'/recipe/{h.id}', link_text='See the recipe')

def _new_method(k, finder, kitchen, stock, mine, rnd, _):
    meals = kitchen.meals(); done = {x for m in meals for x in k.recipe_methods.get(m['recipe'], ())}
    new = [x for x in ('steam', 'marinate', 'grill', 'simmer', 'caramelise', 'knead') if x not in done]
    if len(meals) < 3 or not new: return None
    x = rnd.choice(new); hits = [h for h in finder.find(stock, mine=mine, limit=400) if x in k.recipe_methods.get(h.id, ())][:5]
    if not hits: return None
    h = rnd.choice(hits); return dict(text=f'You have never logged a dish where you {x}. {h.title} does it.', because=[f'none of your {len(meals)} logged meals has it'], link=f'/recipe/{h.id}', link_text='See the recipe')

def _surprise(k, finder, kitchen, stock, mine, rnd, _):
    own = sorted(i for i in stock if len(k.used_in.get(i, ())) >= 8 and i not in k.basics)
    if not own: return None
    idea = ideas.surprise(k, rnd.choice(own), rnd.random())
    if not idea or any(a in mine for i in (idea.start, idea.bridge, idea.surprise) for a, _ in k.allergens(i)): return None
    n = k.names; return dict(text=f'An odd idea for your {n[idea.start]}: {n[idea.surprise]}, joined by {n[idea.bridge]}.', because=[*idea.because, idea.warning], picture=idea.surprise, link=f'/learn/ingredients/{idea.surprise}', link_text=f'About {n[idea.surprise]}')

def _nutrient(k, finder, kitchen, stock, mine, rnd, _):
    w = goals.week(k, kitchen)
    if w['meals'] < ENOUGH or not w['lines'] or w['counted'] / w['lines'] < .6: return None
    low = sorted((r for r in w['rows'] if not r['limit'] and r['id'] not in ('energy-kcal', 'carbohydrate')), key=lambda r: r['percent'])[:3]
    if not low: return None
    r = rnd.choice(low); foods = [k.names[i] for i in goals.rich_in(k, r['id'], 4, stock) if not any(a in mine for a, _ in k.allergens(i))]
    if not foods: return None
    return dict(text=f"From what you logged, {r['name'].lower()} is on the low side. Rich in it: {', '.join(foods[:4])}.", because=[f"{r['percent']:.0f}% of a week of {goals.reference(kitchen)['name']}, from {w['meals']} logged meals", f"counted {w['counted']} of {w['lines']} ingredient lines; meals you did not log are not in it"], picture=r['best'][0] if r['best'] else None, link='/week', link_text='See your week')

MAKE = {'new_cuisine': _new_cuisine, 'new_method': _new_method, 'surprise': _surprise, 'nutrient': _nutrient}
