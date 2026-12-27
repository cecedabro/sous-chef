"""What is in one serving of a dish. The amounts are counted before cooking, and what we do not know is named, never counted as nothing.

`python3 -m pipeline build` counts every recipe once and keeps it in the database, so a filter can ask it of all dishes at the same time.
"""
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from . import amounts
from .recipe_text import servings


def load(name):
    return yaml.safe_load((Path(__file__).resolve().parent.parent/'knowledge'/name).read_text(encoding='utf-8'))


HEAVY = {'meat', 'fish', 'plant protein and pulse', 'grain, pasta and bread', 'potato', 'sweet-potato', 'coconut-milk', 'cream', 'cheese'}      # without these a total says nothing
RICH = {'flour', 'sugar', 'butter'}                     # the same, when the recipe names an amount that we cannot weigh
BONELESS = re.compile(r'(?i)boneless|filet|fillet|ontbeend|zonder (?:been|bot)|meat|vlees|cooked|gekookt|peeled|gepeld|shelled|minced|gehakt|breast|borst')
IN_SHELL = re.compile(r'(?i)\b(?:scrubbed|de-?bearded|beards?|live|alive|(?:met|in)(?: de| hun)? schelp\w*|in (?:the |their )?shells?)\b|^\W*[\d.,/½¼¾ ]+(?:kg|kilo\w*|lbs?|pounds?|pond)\b')     # shellfish by the kilo or pound is bought alive
NO_SHELL = re.compile(r'(?i)\b(?:cooked|gekookte?|shucked|shelled|canned|tinned|frozen|smoked|gerookte?|zonder schelp\w*|blik\w*|meat|vlees)\b')
HOT_OIL = re.compile(r'(?i)\bheat (?:the |some )?(?:\w+ )?oil\b|\boil .{0,30}(?:skillet|frying pan|deep)')
MOST_KCAL = 2500                                        # in one serving. More: we read an amount wrongly
MOST_SALT = 10                                          # grams in one serving. More: it is the brine, or an amount we read wrongly
MATTERS = 25                                            # grams in one serving. A food of less may miss a number without being named
LITTLE = .05                                            # a line without a weight is not named for a nutrient, when 25 g of that food has less than this part of a day
DAY = {n: v[0] for n, v in load('daily-intake.yaml')['amounts'].items()}      # one day, on the EU food label
DAY |= {'retinol': DAY['vitamin-a'], 'fibre': load('weekly-goals.yaml')['nutrients']['fibre']['efsa'][0]['men']}                    # the label has none for these
SEASONING = {'spice', 'herb'}                           # groups that weigh next to nothing when the recipe gives no amount
A_LITTLE = {'water', 'ice', 'sparkling-water', 'garlic', 'ginger', 'chili-pepper', 'green-chili-pepper', 'red-chili-pepper', 'lemon-zest', 'lime-zest', 'orange-zest', 'yeast', 'dry-yeast', 'baking-powder', 'baking-soda', 'cooking-spray', 'vanilla-extract', 'food-coloring'}
SALTY = {'salt', 'sodium'}                              # "salt to taste" does count for these


@dataclass(frozen=True)
class Line:
    """One ingredient line of a recipe"""
    text: str
    sure: bool                                          # did we understand it?
    options: tuple                                      # ingredients. More than one = or


@dataclass(frozen=True)
class Counted:
    """One recipe, counted. why: the sentence that says why there are no numbers; '' = there are"""
    servings: int | None
    why: str
    lines: int                                          # how many ingredient lines it has
    left_out: tuple                                     # the lines that are not in the numbers
    amounts: dict                                       # nutrient -> (amount in one serving or None, the foods of which its number is missing). With a missing one the real amount is this or more


# ---- the whole dish
def on_the_plate(k, line, weight):
    """The grams without bones or shells, by the British table, when the line does not say that they are out already"""
    share = k.edible(line.options[0])
    if share and shellfish(k, line, share) and weight.because.endswith('in the recipe'):          # what one oyster weighs is without its shell already
        return weight.grams if NO_SHELL.search(line.text) else weight.grams * share[1]
    return weight.grams * share[1] if share and 'bone' in share[0] and not BONELESS.search(line.text) else weight.grams


def shellfish(k, line, share):
    return 'shell' in share[0] and k.group[line.options[0]] == 'fish'


def with_or_without(k, line, weight):
    """"100 g mussels": with the shells or without? That differs a factor three, so we do not know"""
    share = weight and k.edible(line.options[0])
    return bool(share and shellfish(k, line, share) and weight.because.endswith('in the recipe') and not IN_SHELL.search(line.text) and not NO_SHELL.search(line.text))


def of_recipe(k, lines):
    """lines: [(Line, Weight or None)] -> (nutrients of the whole dish, how many lines counted, how many lines, names of the heavy things that are not in it)"""
    known = [(l.options[0], on_the_plate(k, l, w), amounts.state_of(l.text)) for l, w in lines if counts(k, l, w)]
    heavy = [k.names[l.options[0]] for l, w in lines if l.options and not counts(k, l, w) and (k.group[l.options[0]] in HEAVY or set(k.family(l.options[0])) & HEAVY or set(k.family(l.options[0])) & RICH and re.search(r'\d', l.text))]
    heavy += [plain(l.text) for l, w in lines if not l.options and (said := amounts.said_weight(l.text)) and (said is amounts.UNSURE or said.grams >= 100)]
    return amounts.nutrition(k, known), len(known), len(lines), list(dict.fromkeys(heavy))


def counts(k, line, weight):
    """Is this line in the numbers?"""
    return bool(line.sure and weight and k.nutrition(line.options[0]))


def plain(text):
    """"2 cups (400 g) thing" -> "cups": a line that we do not understand, short enough to name"""
    return re.sub(r'^[\d\W]+|\(.*', '', text)[:40].strip()


def weigh(k, recipe, lines, steps):
    """-> ([(Line, Weight or None)], the lines with oil that stays in the pan). steps: [(heading, step)]"""
    out = [(l, amounts.grams(k, l.options[0], l.text) if l.sure and l.options else None) for l in lines]
    in_the_pan = any(HOT_OIL.search(s) for _, s in steps)
    frying = [l.text for l, w in out if stays_in_the_pan(k, recipe, l, w, in_the_pan)]
    return [(l, None if l.text in frying or with_or_without(k, l, w) else w) for l, w in out], frying


def stays_in_the_pan(k, recipe, line, weight, in_the_pan=False):
    """Oil to fry in: most of it is not eaten, so it does not count"""
    if not (line.sure and line.options and k.group[line.options[0]] == 'oil and fat'):
        return False
    return bool(re.search(r'(?i)\bfor (?:deep[- ]|shallow[- ])?(?:fat )?frying|to fry|deep[- ]fry', line.text)) or bool(weight and weight.grams >= 200 and (in_the_pan or 'fry' in k.recipe_methods.get(recipe, ())))


# ---- one serving
def count(k, says, lines):
    """says: what the recipe says about how many people it is for. lines: from weigh. -> Counted"""
    people = servings(says)
    food, counted, total, heavy = of_recipe(k, lines)
    out = [l for l, w in lines if not counts(k, l, w) and re.search(r'[a-z]', l.text, re.I)]                    # a line can be only "0"
    if not people:
        why = 'the recipe does not say for how many people it is'
    elif heavy:
        why = f'we do not know how much {", ".join(heavy)} is in it'
    elif counted * 2 < total or not food:
        why = f'only {counted} of its {total} lines have a weight that we know'
    elif 'energy-kcal' in food and food['energy-kcal'][1] / people > MOST_KCAL:
        why = f'by these amounts one serving has more than {MOST_KCAL:,} kcal, so we read something wrongly'
    else:
        why = ''
    foods = [(k.names[l.options[0]], amounts.profile(k, l.options[0], amounts.state_of(l.text))) for l, w in lines if not why and counts(k, l, w) and on_the_plate(k, l, w) / people >= MATTERS]
    return Counted(people, why, total, tuple(l.text for l in out), {} if why else {n: one(k, n, food, people, foods, out) for n in k.nutrients})


def one(k, nutrient, food, people, foods, out):
    """One nutrient -> (amount in one serving or None, the foods of which its number is missing). foods: [(name, its Nutrition)] of what weighs enough to matter"""
    if nutrient in SALTY and 'salt' in food and food['salt'][1] / people > MOST_SALT:
        return None, ('salt',)
    gaps = [k.names[l.options[0]] if l.options else l.text for l in out if not next_to_nothing(k, l, nutrient)]
    gaps += [name for name, profile in foods if nutrient not in profile.values]
    return food[nutrient][1] / people if nutrient in food else None, tuple(dict.fromkeys(gaps))


def next_to_nothing(k, line, nutrient):
    """A line without a weight that cannot change this nutrient much: "pepper to taste", or oil when you ask for iron. A food without a number is never one."""
    if not line.options or nutrient in SALTY and 'salt' in line.options:
        return False
    return all(k.group[o] in SEASONING or o in A_LITTLE or has_little(k, o, nutrient) for o in line.options)


def has_little(k, ingredient, nutrient):
    profile = k.nutrition(ingredient)
    return bool(profile and nutrient in profile.values and nutrient in DAY and profile.values[nutrient][1] * MATTERS / 100 < LITTLE * DAY[nutrient])
