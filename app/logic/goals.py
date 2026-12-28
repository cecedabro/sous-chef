"""Your week next to official advice: nutrients and food groups. It counts only what you logged, and says so."""
import collections
from dataclasses import dataclass
from pathlib import Path
from typing import NamedTuple

import yaml

from engine import amounts
from engine.portion import of_recipe, on_the_plate      # noqa: F401, the pages ask them here

ROOT = Path(__file__).resolve().parent.parent.parent


def load(name):
    return yaml.safe_load((ROOT/'knowledge'/name).read_text(encoding='utf-8'))


INTAKE = load('daily-intake.yaml')                      # EU food labels: one number for all adults. Only where EFSA has none
EFSA = load('reference-intakes.yaml')                   # EFSA, for the page with the sources. We count with WEEKLY, which has the ages too
GUIDELINES = load('guidelines.yaml')                    # Health Council of the Netherlands: food groups
WEEKLY = load('weekly-goals.yaml')                      # what you need in a day, by sex and age, and how a filter may use it
DISH = WEEKLY['dish_filter']
STEPS = {**{n: f'At least {n}% of a day' for n in DISH['at_least']}, 'over': DISH['over_goal']['name']}
LABEL = 'the EU food label, one number for all adults'
REFERENCES = {'label': 'EFSA, the highest for women and men', 'men': 'EFSA, men', 'women': 'EFSA, women'}      # the old choice on Me. Kitchen.about() reads it; it goes when the page asks about()
NOT_AS_SUCH = {'spice', 'herb', 'baking and sweet', 'drink and liquid', 'oil and fat', 'stock and soup', 'sauce and condiment'}       # nobody eats 100 g of these
BY_THE_SPOON = {'lemongrass', 'sun-dried-tomato', 'garlic', 'horseradish', 'capers', 'tamarind', 'maraschino-cherry', 'candied-cherry', 'chili-pepper', 'green-chili-pepper', 'red-chili-pepper', 'jalapeno', 'ghee', 'suet', 'ginger', 'wheat-germ', 'tahini', 'serrano-chili', 'wasabi',
                'desiccated-coconut', 'marzipan', 'salt-pork', 'lardons', 'croutons', 'condensed-milk', 'evaporated-milk', 'lemon', 'parmesan', 'pecorino', 'processed-cheese', 'egg-yolk', 'butter', 'creme-fraiche', 'heavy-cream',
                'mascarpone', 'sultana', 'currant', 'sliced-almond', 'stockfish'}      # nor of these
EATEN_COOKED = {'plant protein and pulse', 'grain, pasta and bread'}
NAMES = {'epa-and-dha': 'Omega 3 from fish (EPA and DHA)', 'vitamin-b5': 'Vitamin B5'}
NO_GOAL = {'energy-kcal', 'energy-kj', 'energy', 'carbohydrate', 'fat', 'water'}      # a range or a means, not something to get more of
NOT_LOW = {n for n, rule in WEEKLY['nutrients'].items() if rule['week'] == 'extra'}      # such as vitamin D (the sun) and iodine (salt): we would always say too little
WHOLE_DAY = 60                                          # percent of a day's energy. With less, breakfast and lunch are not logged
ENOUGH = 5                                              # meals logged in a week before we say anything about nutrients


class Daily(NamedTuple):
    """What an adult needs of one nutrient in a day, or at most"""
    amount: float
    unit: str
    name: str
    who: str                                            # who says it, and for whom
    url: str
    limit: bool                                         # True: no more than this


def daily(you=None):
    """{nutrient: Daily}, the one place where the amounts of a day come from. you: Kitchen.about(). EFSA when it gives an amount, else the EU food label, and `who` says which."""
    out = {n: Daily(amount, unit, name, LABEL, INTAKE['url'], n in INTAKE['limits']) for n, (amount, unit, name) in INTAKE['amounts'].items()}
    for n, rule in WEEKLY['nutrients'].items():
        if isinstance(rule['efsa'], list):
            amount, who = need(n, you or {})
        elif 'amount' in rule['efsa']:
            amount, who = rule['efsa']['amount'], 'EFSA'
        else:
            continue                                    # it goes with your energy, and we do not know that
        name = out[n].name if n in out else NAMES.get(n, n.replace('-', ' ').capitalize())
        out[n] = Daily(amount, rule['unit'], name, who, WEEKLY['sources'][rule.get('source', 'efsa-drv')]['url'], rule['week'] == 'limit')
    return out


def reference(kitchen):
    """What your week is compared with, and the source to show with it"""
    you = kitchen.about()
    return dict(name=f"{need('iron', you)[1]}. Where EFSA has no number: {LABEL}", daily=daily(you), source=EFSA['source'], url=EFSA['url'])


def advice(kitchen):
    """{nutrient: (amount, unit, name, who says it, url)}: what has a page of its own"""
    return {n: d[:5] for n, d in daily(kitchen.about()).items() if n not in NO_GOAL}


# ---- one serving next to one day
@dataclass(frozen=True)
class Goal:
    """What an adult needs in a day"""
    name: str
    amount: float
    unit: str
    note: str                                           # show it with the nutrient
    because: str
    url: str


def of_a_day(you=None):
    """{nutrient: Goal} for the vitamins and minerals of the filter. you: Kitchen.about(). What we do not know of you gives the highest amount, so that nobody gets too little."""
    day = daily(you)
    return {n: Goal(day[n].name, day[n].amount, day[n].unit, DISH['notes'].get(n, ''), day[n].who, day[n].url) for n in DISH['nutrients']}


def need(nutrient, you):
    """-> (the amount for one day, whose it is). Only for a nutrient that EFSA gives by sex and age."""
    rule, sexes, age = WEEKLY['nutrients'][nutrient], [you['sex']] if you.get('sex') else ['women', 'men'], you.get('age')
    who = f'EFSA: {you["sex"] if you.get("sex") else "the highest for women and men"}{f", {age} years" if age else ", all ages"}'
    if sexes == ['women'] and you.get('after_menopause') and 'after_menopause' in rule:
        return rule['after_menopause'], f'{who}, after menopause'
    return max(r[s] for r in rule['efsa'] if age is None or r['from'] <= age <= (r.get('to') or 200) for s in sexes), who


@dataclass(frozen=True)
class Share:
    """One bar: a nutrient of one serving next to a day and a week"""
    id: str
    name: str
    amount: float
    unit: str
    day: float                                          # what you need in a day, or at most
    percent_day: int
    percent_week: int                                   # a week is seven days
    limit: bool                                         # True: no more than this. False: more is good, until it is full
    complete: bool
    missing: tuple                                      # the foods without a number: then it is "at least"
    first: bool                                         # show it at once; the others behind "more"
    note: str
    because: str
    url: str


def shares(counted, names, you=None):
    """What one serving gives of a day and of a week. counted: k.recipe_servings[recipe]. names: k.nutrients. you: Kitchen.about(). -> [Share], none when the dish cannot be counted.

    Energy, protein, fat and carbohydrate depend on your weight and how much you move. We do not know those, so there it is the EU food label: one number for all adults.
    """
    first = [{'energy': 'energy-kcal'}.get(n, n) for n in WEEKLY['show_first']['nutrients']]
    label = ('energy-kcal', 'protein', 'carbohydrate', 'fat', 'fat-saturated')
    goals = {n: d for n, d in daily(you).items() if n in label or WEEKLY['nutrients'].get(n, {}).get('week') in ('goal', 'limit') and d.who != LABEL}      # not vitamin D: an empty bar would worry people for nothing
    order = [*label, *WEEKLY['nutrients']]
    out = []
    for n in sorted(goals, key=lambda n: (first.index(n) if n in first else len(first), order.index(n))):
        amount, missing = counted.amounts.get(n, (None, ()))
        if amount is not None:
            d, note = goals[n], '"Salt to taste" is not in it' if n == 'salt' else DISH['notes'].get(n, '') if n not in label else ''
            out.append(Share(n, names[n][0], amount, names[n][2], d.amount, percent(amount, d.amount), percent(amount, 7 * d.amount), d.limit, not missing, missing, n in first, note, d.who, d.url))
    return out


def percent(amount, goal):
    """Whole percents, and half goes up. The filter compares these, so that a page never says 15% of a dish that the filter thinks has less."""
    return int(100 * amount / goal + .5)


def too_much(nutrient, amounts, goal):
    """The sentence for more than a whole day in one serving, or ''. amounts: {nutrient: (amount, the foods without a number)}"""
    amount, rule = amounts[nutrient][0], DISH['over_limit']
    if amount is None or percent(amount, goal) <= 100:
        return ''
    limit = WEEKLY['nutrients'][nutrient]['upper']
    if nutrient in rule['compare'] and amount > limit['amount']:
        counts, missing = amounts[limit.get('of', nutrient)]                    # vitamin A: only retinol counts
        if counts is not None and counts > limit['amount']:
            return rule.get(nutrient, rule['say'])
        if counts is None or missing:
            return f"{DISH['over_goal']['say']} We do not know if it is above the most that is advised for a day."
    return DISH['over_goal']['say']


# ---- your week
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
    day, total, best = daily(kitchen.about()), collections.Counter(), collections.defaultdict(collections.Counter)
    lines, counted, knows = 0, 0, collections.Counter()
    for i, grams, state in eaten(kitchen, days):
        lines += 1
        nutrition = amounts.profile(k, i, state)
        if grams is None or not nutrition:
            continue
        counted += 1
        for n in day:
            per_100 = amount_of(nutrition, n)
            if per_100 is not None:
                knows[n] += 1
                total[n] += per_100 * grams / 100
                best[n][i] += per_100 * grams / 100
    meals = kitchen.meals(days)
    logged = len({m['day'] for m in meals}) or 1                                # a week with two days in it is compared with two days
    rows = [dict(id=n, name=d.name, amount=total[n], unit=d.unit, goal=d.amount * logged, percent=100 * total[n] / (d.amount * logged), limit=d.limit, who=d.who, known=knows[n],
                 best=[i for i, v in best[n].most_common(3) if v]) for n, d in day.items() if n in total]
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
    rows = [dict(r, percent=r['percent'] * share) for r in result['rows'] if not r['limit'] and r['id'] not in NO_GOAL | NOT_LOW and r['percent'] * share < 67 and r['known'] >= .7 * result['counted']]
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
