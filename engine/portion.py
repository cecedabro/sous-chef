"""What is in one serving of a dish. The amounts are of the raw food, times what is left after cooking where a table says it (heat.py). What we do not know is named, never counted as nothing.

`python3 -m pipeline build` counts every recipe once and keeps it in the database, so a filter can ask it of all dishes at the same time.
"""
import re
from dataclasses import dataclass, field, replace
from pathlib import Path

import yaml

from . import amounts, heat
from .recipe_text import servings


def load(name):
    return yaml.safe_load((Path(__file__).resolve().parent.parent/'knowledge'/name).read_text(encoding='utf-8'))


HEAVY = {'meat', 'fish', 'plant protein and pulse', 'grain, pasta and bread', 'potato', 'sweet-potato', 'coconut-milk', 'cream', 'cheese'}      # without these a total says nothing
RICH = {'flour', 'sugar', 'butter'}                     # the same, when the recipe names an amount that we cannot weigh
BONELESS = re.compile(r'(?i)boneless|filet|fillet|ontbeend|zonder (?:been|bot)|meat|vlees|cooked|gekookt|peeled|gepeld|shelled|minced|gehakt|breast|borst')
IN_SHELL = re.compile(r'(?i)\b(?:scrubbed|de-?bearded|beards?|live|alive|(?:met|in)(?: de| hun)? schelp\w*|in (?:the |their )?shells?)\b|^\W*[\d.,/½¼¾ ]+(?:kg|kilo\w*|lbs?|pounds?|pond)\b')     # shellfish by the kilo or pound is bought alive
NO_SHELL = re.compile(r'(?i)\b(?:cooked|gekookte?|shucked|shelled|canned|tinned|frozen|smoked|gerookte?|zonder schelp\w*|blik\w*|meat|vlees)\b')
HOT_OIL = re.compile(r'(?i)\bheat (?:the |some )?(?:\w+ )?oil\b|\boil .{0,30}(?:skillet|frying pan|deep)')
HALF_A_DAY = load('daily-intake.yaml')['amounts']['energy-kcal'][0] / 2               # kcal in one serving. More: doubtful
HEAVY_PLATE = 1000                                      # grams in one serving. More: doubtful
MOST_SALT = 10                                          # grams in one serving. More: it is the brine, or an amount we read wrongly
MATTERS = 25                                            # grams in one serving. A food of less may miss a number without being named
SMALL = re.compile(r'(?i)\b(?:tsp|teaspoons?|tbsp|tablespoons?|theelepels?|tl|eetlepels?|el|drops?|druppels?|squeeze|splash|drizzle|scheutje|leaf|leaves|blaadjes?)\b')
ORDINARY = 150                                          # grams that a line without a weight can be, when it is not small: "3 avocados"
LITTLE = .05                                            # a line without a weight is not named for a nutrient, when so much of that food (25 g for a spoon or a garnish) has less than this part of a day
DAY = {n: v[0] for n, v in load('daily-intake.yaml')['amounts'].items()}      # one day, on the EU food label
DAY |= {'retinol': DAY['vitamin-a'], 'fibre': load('weekly-goals.yaml')['nutrients']['fibre']['efsa'][0]['men']}                    # the label has none for these
SEASONING = {'spice', 'herb'}                           # groups that weigh next to nothing when the recipe gives no amount
A_LITTLE = {'water', 'ice', 'sparkling-water', 'garlic', 'ginger', 'chili-pepper', 'green-chili-pepper', 'red-chili-pepper', 'lemon-zest', 'lime-zest', 'orange-zest', 'yeast', 'dry-yeast', 'baking-powder', 'baking-soda', 'cooking-spray', 'vanilla-extract', 'food-coloring'}
ASIDE = re.compile(r'(?i)\b(?:optional|optioneel|eventueel|if desired|if you like|(?:to|for) serv(?:e|ing)|(?:to|for|as) (?:a )?garnish\w*|for sprinkling|to taste|as needed|naar smaak|naar behoefte|om te serveren|voor erbij|ter garnering)\b')     # beside the dish: without an amount it does not stop the numbers, but it is named
ON_THE_BOARD = re.compile(r'(?i)\b(?:for|to|voor|om) (?:the |de |het )?(?:dust|dredg|roll|coat|knead|greas|surface|work|pan\b|tin\b|bestui|bestrooi|invet|werkblad|vorm)\w*')      # flour on the board: a spoon or two
PINCH = re.compile(r'(?i)\b(?:pinch|dash|snufje|mespunt\w*)\b')
USUAL = 4                                               # a dish that does not say for how many people it is: only to decide which foods are big enough to name. Never to divide by
MOST_IN_A_DISH = 20_000                                 # kcal in a whole dish. More: we read an amount wrongly
LIQUID = {'drink and liquid', 'stock and soup'}
DRY = {'pasta', 'rice', 'oats', 'whole grain', 'lentil', 'dried pulse'}         # kinds in knowledge/cooking.yaml that take up water
BIG_PART = .25                                          # a line that we are not sure of stops the numbers when it is so much of the weight of the dish
MAY_MISS = .2                                           # so much of the weight of a dish may be without a weight or numbers, or there are no numbers per 100 g
PACK = 500                                              # grams that a can, bag or bottle without a size can be
IN_A_PACK = re.compile(r'(?i)\b(?:cans?|tins?|packs?|packages?|packets?|bags?|jars?|box(?:es)?|bottles?|blik\w*|pak\w*|pot(?:je)?|zak\w*|fles\w*)\b')
AS_NEEDED = re.compile(r'(?i)\b(?:as needed|naar behoefte)\b')
NOT_EATEN = re.compile(r'(?i)\b(?:brine|pekel)\b|\b(?:discard|throw (?:away|out)|gooi)\b[^.;]{0,60}\b(?:marinade|solids|pulp)\b|\b(?:remove|take|lift|drain|haal|neem)\b[^.;]{0,50}\bmarinade\b')
KEPT = re.compile(r'(?i)\breserv\w+|\bsave the\b|\bbewaar|\bdiscard the brine from the (?:can|jar)')     # "and keep the marinade for the sauce"
TOO_LITTLE = 50                                         # kcal. Less, and a food is missing: then what is missing is the dish
SALTY = {'salt', 'sodium'}                              # "salt to taste" does count for these


@dataclass(frozen=True)
class Line:
    """One ingredient line of a recipe"""
    text: str
    sure: bool                                          # did we understand it?
    options: tuple                                      # ingredients. More than one = or
    cooked: heat.Cooked | None = None                   # how, by the steps. None: we do not know. Filled by weigh


@dataclass(frozen=True)
class Weighed:
    """How heavy a whole dish is, about: everything that goes in, and the water that rice or pasta takes up. Before water evaporates, because no recipe says how much: cooked, 100 g holds a little more than we say"""
    grams: float | None                                 # None: we do not know, and why says so
    unweighed: float = 0                                # what can be missing at most, in grams: lines without a weight, or without numbers
    why: str = ''


@dataclass(frozen=True)
class Counted:
    """One recipe, counted. why: the sentence that says why there are no numbers; '' = there are"""
    servings: int | None
    why: str
    lines: int                                          # how many ingredient lines it has
    left_out: tuple                                     # the lines that are not in the numbers
    amounts: dict                                       # nutrient -> (amount in one serving or None, the foods of which its number is missing). With a missing one the real amount is this or more
    whole: dict = field(default_factory=dict)          # the same of the WHOLE dish, only when the recipe does not say for how many people it is. Never show it as a serving, or next to a day

    pieces: int | None = None                           # "makes 12 muffins": then whole / 12 is one muffin
    piece: str = ''                                     # what one is called, as the recipe says it: 'muffins'
    weighed: Weighed = Weighed(None)                    # the whole dish

    def in_100(self, nutrient):
        """100 g of the dish -> (amount or None, the foods of which its number is missing, the least it can be). None: no numbers per 100 g, weighed.why or why says why

        With a food missing the real amount can be more, but also less: what is missing has a weight too. The least counts it as if it had none of this."""
        if not self.per or not self.weighed.grams:
            return None
        amount, missing = (self.amounts or self.whole)[nutrient]
        if amount is None:
            return None, missing, None
        whole = amount * (self.servings if self.amounts else 1) * 100
        return whole / self.weighed.grams, missing, whole / (self.weighed.grams + self.weighed.unweighed)

    @property
    def doubt(self):
        """Why one serving of this recipe is not a normal plate. '' = nothing strange, or no serving"""
        kcal = self.amounts.get('energy-kcal', (None,))[0] or 0
        grams = (self.weighed.grams or 0) / (self.servings or 1) if self.amounts else 0
        if kcal > HALF_A_DAY:
            return f'one serving would be {kcal:,.0f} kcal, more than half of what an adult needs in a day. The recipe may be for more people than it says'
        if grams > HEAVY_PLATE:
            return f'one serving would weigh {grams / 1000:.1f} kg. The recipe may be for more people than it says'
        return ''

    @property
    def per(self):
        """What the numbers are for: 'serving', 'dish', or '' when there are none"""
        return 'serving' if self.amounts else 'dish' if self.whole else ''


@dataclass(frozen=True)
class Gives:
    """What one line of a recipe gives of one nutrient"""
    ingredient: str
    name: str
    line: str                                           # as the recipe says it
    grams: float                                        # without bones and shells
    amount: float
    share: int                                          # % of the total
    food: str                                           # the food in the table
    state: str                                          # raw, cooked, dried, ...
    source: str
    url: str | None
    close: bool                                         # not the same food but the closest one
    cooked: str | None                                  # 'boiled, the water thrown away', 'not cooked'. None: we do not know how
    change: int | None                                  # what cooking does to this number in %: -25. It is in `amount` already. None: not known, so not counted. Never 0 for that
    why: str                                            # one sentence about that, always filled
    factor: str                                         # the table of that change. '' = none
    factor_row: str                                     # and the line in it
    sentence: str                                       # the words of the recipe by which we know how it is cooked


# ---- the whole dish
def on_the_plate(k, line, weight):
    """The grams without bones or shells, by the British table, when the line does not say that they are out already"""
    share = k.edible(line.options[0])
    if share and shellfish(k, line, share) and weight.because.endswith('in the recipe'):          # what one oyster weighs is without its shell already
        return weight.grams if NO_SHELL.search(line.text) else weight.grams * share[1]
    return weight.grams * share[1] if share and 'bone' in share[0] and not BONELESS.search(line.text) else weight.grams


def shellfish(k, line, share):
    return 'shell' in share[0] and k.group[line.options[0]] == 'fish'


SHELLS = {'clam', 'cockle', 'mussel', 'oyster', 'crab', 'lobster', 'crayfish', 'periwinkle', 'snail'}
WHOLE = re.compile(r'(?i)\b(?:live|alive|levende?|whole|hele|scrubbed|in (?:the |their )?shells?)\b')


def with_or_without(k, line, weight):
    """"100 g mussels": with the shells or without? That differs a factor three, so we do not know"""
    share = weight and k.edible(line.options[0])
    if weight and not share and SHELLS & set(k.family(line.options[0])) and WHOLE.search(line.text) and not NO_SHELL.search(line.text):
        return True                                     # live clams: no table says how much of them is shell
    return bool(share and shellfish(k, line, share) and weight.because.endswith('in the recipe') and not IN_SHELL.search(line.text) and not NO_SHELL.search(line.text))


def of_recipe(k, lines):
    """lines: [(Line, Weight or None)] -> (nutrients of the whole dish, how many lines counted, how many lines, the heavy things that are not in it: a name, or a whole line in quotes when we do not understand it)"""
    some = [(l, w) for l, w in lines if counts(k, l, w)]
    known = [(l.options[0], on_the_plate(k, l, w), amounts.state_of(l.text)) for l, w in some]
    dish, heavy = sum(g for i, g, _ in known if i not in A_LITTLE), []
    for l, w in lines:
        if counts(k, l, w):
            continue
        light = {k.group[o] for o in l.options} <= {'vegetable', 'fruit'}                # 100 g of some vegetable: name it, but the rest still says something
        family = {k.group[l.options[0]], *k.family(l.options[0])} if l.options else set()
        if (g := doubtful_weight(l)) >= 100 and (not l.options or not beside(l) and not light and g >= BIG_PART * (dish + g)):
            heavy.append(f'"{l.text.strip()}"' if len(l.text) <= 90 else f'"{l.text[:90].rsplit(" ", 1)[0]} ..."')
        elif family and not beside(l) and (family & HEAVY or family & RICH and re.search(r'\d', l.text)):
            heavy.append(k.names[l.options[0]])
    return amounts.nutrition(k, known, lambda at, profile, nutrient: stays(k, some[at][0], profile, nutrient).share), len(known), len(lines), list(dict.fromkeys(heavy))


def stays(k, line, profile, nutrient):
    """What is left of this nutrient after cooking -> heat.Left"""
    return heat.left(k, line.options[0], profile.state, line.cooked, nutrient, amounts.state_of(line.text) in ('cooked', 'tinned'))


def beside(line):
    """Rice to serve with it, flour for the board, a pinch of sugar, something optional: without its weight the rest of the dish still says something"""
    return bool(PINCH.search(line.text) or re.search('(?i)optional|optioneel|eventueel', line.text) or not re.search(r'[\d½¼¾⅓⅔⅛]', line.text) and (ASIDE.search(line.text) or ON_THE_BOARD.search(line.text)))


def counts(k, line, weight):
    """Is this line in the numbers?"""
    return bool(line.sure and weight and k.nutrition(line.options[0]))


def plain(text):
    """"1 package (17 oz (482 g)) prepared beef tips" -> "package prepared beef tips": a line that we do not understand, short enough to name"""
    while (shorter := re.sub(r'\s*\([^()]*\)', '', text)) != text:
        text = shorter
    return re.sub(rf'^(?:[\d\W]+(?:{"|".join(amounts.GRAMS)})?\b)+[\W\d]*|\(.*', '', text)[:40].strip() or text[:40].strip()


def after_cooking(k, line, in_liquid):
    """How many times its weight a food is after cooking, or None. in_liquid: the recipe names the liquid, so what the food takes up or loses is in the dish already"""
    i, state = line.options[0], amounts.state_of(line.text)
    kind, profile = k.cooking_kind.get(i), amounts.profile(k, i, state)
    if not profile or profile.state in ('cooked', 'tinned') or state in ('cooked', 'tinned'):
        return 1
    if kind in DRY and not line.cooked:
        return None                                     # dry pasta: how is it cooked?
    if not line.cooked or line.cooked.method in heat.WET and in_liquid and not line.cooked.away:
        return 1
    known = k.cooking_weight.get((kind, line.cooked.method))
    if kind in DRY and line.cooked.method in heat.WET:
        known = known or amounts.when_cooked(k, i, state)
        return known if known > 1 else None             # no table has it dry and cooked
    return known or 1


def dish_weight(k, lines, frying=(), steps=()):
    """lines, frying: from weigh. steps: [(heading, step)] -> Weighed. Oil to fry in is not in it, and neither is what stands beside the dish"""
    wet = [l for l, w in lines if l.sure and l.options and k.group[l.options[0]] in LIQUID]
    unknown = lambda why: Weighed(None, 0, why)
    if left := next((s for _, s in steps for s in re.split(r'(?<=[.;])\s', s) if NOT_EATEN.search(s) and not KEPT.search(s)), None):
        return unknown(f'a part of what goes in is not eaten, and we do not know how much: "{left.strip()[:90]}"')
    total = missing = 0
    for l, w in lines:
        if l.text in frying or not re.search(r'[a-z]', l.text, re.I):
            continue
        most = at_most(k, l, w)
        if most is None:
            return unknown(f'we do not know how much this is: "{l.text.strip()[:90]}"')
        missing += most
        if not (l.sure and l.options and w):
            continue
        if l.cooked and l.cooked.away and any('water' in k.family(x.options[0]) for x in wet):
            return unknown(f'we do not know if the water is thrown away after cooking the {k.names[l.options[0]]}')
        becomes = after_cooking(k, l, bool(wet))
        if not becomes:
            return unknown(f'we do not know how much water the {k.names[l.options[0]]} takes up')
        total += on_the_plate(k, l, w) * becomes
    if missing > MAY_MISS * total:
        return unknown('too much of it has no weight that we know')
    return Weighed(total, missing) if total else unknown('nothing in it has a weight that we know')


def at_most(k, line, weight):
    """The most grams that this line can add to what we counted. 0 = it is counted, or too little to matter. None = it can be anything"""
    if counts(k, line, weight) or line.sure and line.options and weight and 'water' in k.family(line.options[0]):
        return 0
    if weight:                                          # it has a weight, but no numbers
        return weight.grams
    liquid = any(k.group[o] in LIQUID or 'water' in k.family(o) for o in line.options)
    if beside(line) and not (liquid and AS_NEEDED.search(line.text)) or line.options and not matters(k, line) and not liquid:
        return 0
    text = amounts.tidy(line.text)
    said = amounts.said_weight(text)
    if said:
        return None if said is amounts.UNSURE else said.grams
    first = re.match(r'\W*' + amounts.NUMBER + amounts.RANGE + r'\s*([a-zA-Z]+)?', text)
    if first:
        n, unit = amounts.number(first), (first[9] or '').lower()
        size = amounts.VOLUME.get(unit) or amounts.VOLUME.get(unit.rstrip('s'))
        return n * size * 100 if size else n * (PACK if IN_A_PACK.search(text) else ORDINARY)
    if SMALL.search(line.text) or line.options and all(k.group[o] == 'oil and fat' for o in line.options):
        return MATTERS                                  # "olive oil": a spoon or two
    return None if not line.options or liquid or IN_A_PACK.search(text) else ORDINARY


def doubtful_weight(line):
    """The grams that stand in a line that we are not sure of: "1 package (482 g) beef tips with gravy" is more than some gravy. 0 = no weight in it"""
    said = None if line.sure else amounts.said_weight(line.text)
    return 0 if not said else 100 if said is amounts.UNSURE else said.grams


def weigh(k, recipe, lines, steps):
    """-> ([(Line, Weight or None)], the lines with oil that stays in the pan). steps: [(heading, step)]"""
    ways = heat.cooked_in(k, lines, steps, 'nl' if recipe.startswith('nl/') else 'en')
    lines = [replace(l, cooked=c) for l, c in zip(lines, ways)]
    out = [(l, amounts.grams(k, l.options[0], l.text) if l.sure and l.options else None) for l in lines]
    in_the_pan = any(HOT_OIL.search(s) for _, s in steps)
    frying = [l.text for l, w in out if stays_in_the_pan(k, recipe, l, w, in_the_pan)]
    return [(l, None if l.text in frying or with_or_without(k, l, w) else w) for l, w in out], frying


def stays_in_the_pan(k, recipe, line, weight, in_the_pan=False):
    """Oil to fry in: most of it is not eaten, so it does not count"""
    if not (line.sure and line.options and k.group[line.options[0]] == 'oil and fat'):
        return False
    return bool(re.search(r'(?i)\bfor (?:deep[- ]|shallow[- ])?(?:fat )?frying|to fry|deep[- ]fry', line.text)) or bool(weight and weight.grams >= 200 and (in_the_pan or 'fry' in k.recipe_methods.get(recipe, ())))


# ---- one serving, or the whole dish
NO_PEOPLE = 'the recipe does not say for how many people it is'


def count(k, says, lines):
    """says: what the recipe says about how many people it is for. lines: from weigh. -> Counted"""
    people = servings(says)
    food, _, total, heavy = of_recipe(k, lines)
    real = [(l, w) for l, w in lines if matters(k, l) and re.search(r'[a-z]', l.text, re.I)]
    good = sum(counts(k, l, w) for l, w in real)
    out = [l for l, w in lines if not counts(k, l, w) and re.search(r'[a-z]', l.text, re.I)]                    # a line can be only "0"
    if heavy:
        unread, names = [x for x in heavy if x.startswith('"')], [x for x in heavy if not x.startswith('"')]
        why = ', and '.join([*([f'we do not know how much {", ".join(names)} is in it'] if names else []),
                             *([f'we do not understand {"this line, and it weighs" if len(unread) == 1 else "these lines, and they weigh"} too much to leave out: {", ".join(unread[:3])}{f" and {len(unread) - 3} more" if len(unread) > 3 else ""}'] if unread else [])])
    elif good * 2 < len(real) or not good:
        why = f'only {good} of its {len(real)} foods that matter have a weight that we know'
    elif 'energy-kcal' in food and food['energy-kcal'][1] > MOST_IN_A_DISH:
        why = f'by these amounts the dish has more than {MOST_IN_A_DISH:,} kcal, so we read something wrongly'
    else:
        why = ''
    foods = [(k.names[l.options[0]], amounts.profile(k, l.options[0], amounts.state_of(l.text))) for l, w in lines if not why and counts(k, l, w) and on_the_plate(k, l, w) / (people or USUAL) >= MATTERS]
    if not why:
        kcal = one(k, 'energy-kcal', food, people, foods, out)
        unknown = [k.names[l.options[0]] if l.options else plain(l.text) for l, w in real if not counts(k, l, w)]
        if unknown and (kcal[0] or 0) < TOO_LITTLE:
            why = f'what we can weigh of it is almost nothing: we do not know how much {", ".join(unknown[:3])} is in it'
    numbers = {} if why else {n: one(k, n, food, people, foods, out) for n in k.nutrients}
    if people:
        return Counted(people, why, total, tuple(l.text for l in out), numbers)
    return Counted(None, NO_PEOPLE + (f', and {why}' if why else ''), total, tuple(l.text for l in out), {}, numbers)


def matters(k, line):
    """Not salt, nutmeg or water: those may miss their weight, and the numbers still say something"""
    return not line.options or not all(k.group[o] in SEASONING or o in A_LITTLE or o == 'salt' for o in line.options)


def breakdown(k, lines, nutrient, people=None):
    """Which line gives how much of it. lines: from weigh. people: None = of the whole dish. -> (Gives, ...), the most first. Together they are the total of count()"""
    some = []
    for l, w in lines:
        p = counts(k, l, w) and amounts.profile(k, l.options[0], amounts.state_of(l.text))
        if p and nutrient in p.values:
            _, per_100, _, note = p.values[nutrient]
            s = stays(k, l, p, nutrient)
            some.append((l, p, on_the_plate(k, l, w) / (people or 1), (0 if note == 'below' else per_100) * s.share, s))
    total = sum(g * v / 100 for _, _, g, v, _ in some)
    out = []
    for l, p, g, v, s in some:
        f = p.filled.get(nutrient)
        out.append(Gives(l.options[0], k.names[l.options[0]], l.text, g, g * v / 100, round(g * v / total) if total else 0, f.food if f else p.food, p.state, f.source if f else p.source,
                         f.url if f else k.food_url(p.code), p.note != 'same food' or bool(f and f.match == 'close'),
                         l.cooked and l.cooked.words, round(s.share * 100) - 100 if s.known else None, s.why, s.source, s.row, l.cooked.sentence if l.cooked else ''))
    return tuple(sorted(out, key=lambda x: -x.amount))


def one(k, nutrient, food, people, foods, out):
    """One nutrient -> (amount in one serving or None, the foods of which its number is missing). foods: [(name, its Nutrition)] of what weighs enough to matter"""
    if nutrient in SALTY and 'salt' in food and food['salt'][1] / (people or USUAL) > MOST_SALT:
        return None, ('salt',)
    gaps = [k.names[l.options[0]] if l.options and doubtful_weight(l) < MATTERS else plain(l.text) if l.options else l.text for l in out if not next_to_nothing(k, l, nutrient)]
    gaps += [name for name, profile in foods if nutrient not in profile.values]
    return food[nutrient][1] / (people or 1) if nutrient in food else None, tuple(dict.fromkeys(gaps))


def next_to_nothing(k, line, nutrient):
    """A line without a weight that cannot change this nutrient much: "pepper to taste", or oil when you ask for iron. A food without a number is never one."""
    if not line.options or nutrient in SALTY and 'salt' in line.options or doubtful_weight(line) >= MATTERS:
        return False
    if PINCH.search(line.text):
        return True
    if beside(line) and not ON_THE_BOARD.search(line.text) and HEAVY & {k.group[line.options[0]], *k.family(line.options[0])}:                 # rice to serve with it is more than 25 g
        return False
    most = MATTERS if SMALL.search(line.text) or ON_THE_BOARD.search(line.text) or beside(line) else ORDINARY
    return all(k.group[o] in SEASONING or o in A_LITTLE or has_little(k, o, nutrient, most) for o in line.options)


def has_little(k, ingredient, nutrient, grams=MATTERS):
    profile = k.nutrition(ingredient)
    return bool(profile and nutrient in profile.values and nutrient in DAY and profile.values[nutrient][1] * grams / 100 < LITTLE * DAY[nutrient])
