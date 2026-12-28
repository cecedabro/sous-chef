"""How each food of a recipe is cooked, read from its steps, and what is left of a nutrient after that.

A rough reading by fixed rules, no AI. It walks through the sentences and keeps what is in the pan: "fry the onion, add the carrots, simmer" = both simmered.
What it cannot read stays unknown: then the food is counted raw, and it says so. The shares that are left are data (data/fill/cooking.csv), never in here.
"""
import re
from dataclasses import dataclass

from . import dutch
from .methods import Methods

WORDS = {'boil': 'boiled', 'simmer': 'simmered', 'steam': 'steamed', 'fry': 'fried', 'bake': 'baked', 'grill': 'grilled', 'none': 'not cooked'}
WET = ('boil', 'simmer')
LIKE = {'reduce': 'simmer', 'caramelise': 'fry'}        # what these are for a food in the pan
METHODS = Methods()
PASTA = {'pasta', 'noodle', 'egg-noodle'}
ALONE = PASTA | {'rice', 'rice-noodle', 'potato'}        # boiled in their own pan: what comes to them later is not boiled with them


@dataclass(frozen=True)
class Cooked:
    """How one food is cooked"""
    method: str                                         # boil, simmer, steam, fry, bake, grill, or 'none': the recipe has no heat at all
    away: bool                                          # is the water thrown away?
    sentence: str                                       # the words of the recipe that say it. '' for 'none'

    @property
    def words(self):
        return WORDS[self.method] + (', the water thrown away' if self.away else '')


@dataclass(frozen=True)
class Left:
    """What cooking does to one number"""
    share: float                                        # 0.75: three quarters is left. 1 when it is not counted
    known: bool                                         # False: no number, so it is counted as if it is raw
    why: str                                            # one sentence, always filled
    source: str = ''                                    # the table of the share
    row: str = ''                                       # and the line in it


@dataclass(frozen=True)
class Reads:
    """The words of one language"""
    ignore: object                                      # no cooking of the food: "preheat the oven", "baking powder"
    drain: object
    them: object                                        # "cut the potatoes. Add them"
    until: object                                       # "until the chicken is done" does not mean only the chicken
    keep: object                                        # "do not drain"
    add: object
    everything: object
    rest: object
    apart: object                                       # another pan or bowl
    off: object                                         # off the heat, or at the table
    cook: object                                        # says heat, but not which
    oven: object
    fat: object                                         # hot oil or butter in a pan
    pan: object
    water: object
    out: object                                         # taken out of the pan
    other: object                                       # a heat of which no table says anything


def words(**some):
    return Reads(**{name: re.compile(x, re.I) for name, x in some.items()})


ENGLISH = words(
    ignore=r'\b(?:pre-?heat|heat) (?:the |an |your |a )?(?:oven|grill|broiler|barbecue)\b[^.;]*?(?=,? (?:and|then) |[.;]|$)|\bpre-?heated\b|\bbaking (?:powder|soda|sheets?|dish(?:es)?|trays?|pans?|tins?|paper|parchment|stones?)|\bmicrowave oven'
           r'|\b(?:fried|roasted|toasted|grilled|boiled|steamed|baked) (?=\w)|\b(?:roasting|frying|grill|broiler) (?:pans?|tins?|rack|tray)|\bboiling (?=water|hot|stock|broth|liquid)|\bsteam(?:ing)? (?:escape|hot|vents?)|\bsalt and (?:black )?pepper|\b(?:black|ground|white) pepper',
    drain=r'\bdrain|\bcolander|\b(?:discard|pour (?:off|out|away)|throw (?:away|out)|tip (?:off|out|away)) (?:all |any |most of )?(?:the )?(?:excess )?(?:cooking |boiling |hot )?(?:water|liquid)|\bslotted spoon',
    keep=r"\b(?:do not|don't|without|no need to) drain|\bdrain\w* (?:off |away )?(?:the |any |excess |of )*(?:fat|grease|oil)|(?:paper|kitchen) towels?|absorbent paper",
    them=r'\b(?:them|it|these)\b', until=r'\buntil .*', add=r'\b(?:add|season|rub|coat|marinate|stir|mix|combine|pour|put|place|return|toss|throw|tip|sprinkle|drop|blend|fold|transfer|layer|arrange|include|immerse|crumble|squeeze|whisk|beat|spread|lay|cover)\w*\b',
    everything=r'\ball (?:of )?(?:the |other |your )?(?:\w+ )?ingredients\b|\beverything\b|\bthe ingredients\b', rest=r'\b(?:remaining|other|rest of the|dry|wet|liquid) (?:\w+ )?ingredients\b',
    apart=r'\bmeanwhile\b|\bin the meantime\b|\b(?:another|separate|different|second|clean) (?:\w+ )?(?:pan|pot|bowl|saucepan|skillet|wok|dish)\b|\bseparately\b',
    off=r'^cool\b|\b(?:garnish|serve|serving|top(?:ped)? with|off the heat|(?:turn|switch) off|from (?:the )?(?:heat|oven|stove|grill|pan)|(?:let|allow|leave) .{0,25}cool|to cool|chill|refrigerat\w+|cool (?:completely|slightly|down))',
    cook=r'\b(?:cook(?:s|ed|ing)?(?! spray)|(?<![a-z] )brown(?= )|brown(?:ed|ing)?(?= (?:the|it|them|on|in|all|both|meat|beef))|until (?:golden|browned|softened|translucent|tender|soft)|over (?:a )?(?:low|medium|high|gentle|moderate)|on (?:a )?(?:low|medium|high|gentle) (?:heat|flame))\b',
    oven=r'\b(?:in|into|to) (?:the |a |an )?(?:hot |very |moderate |\d+ ?°? ?[CF]? )*oven\b', fat=r'\b(?:heat|melt|warm)\w* .{0,40}\b(?:oil|butter|ghee|lard|fat|margarine)\b|\bin (?:the |some |a little |hot )*(?:\w+ )?(?:oil|butter|ghee|lard)\b',
    pan=r'\b(?:skillet|frying pan|griddle|wok|saut[eé] pan)\b', water=r'\b(?:water|stock|broth|bouillon|milk|wine|passata|chopped tomatoes)\b', out=r'\bset \w* ?aside|\b(?:remove|take|lift)\b.{0,30}\b(?:from|out)\b|\bremove (?:the )?\w+ and|\b(?:paper|kitchen) towels?|absorbent paper', other=r'\b(?:microwave|smoke[rd]?|smoking|sous[- ]vide)\b')
DUTCH = words(
    ignore=r'\b(?:verwarm|warm|verhit|zet)\w* (?:de |een )?(?:oven|grill)\b[^.;]*?(?=,? en |[.;]|$)|\b(?:oven|grill) (?:voor)?verwarmen\b[^.;]*|\bvoorverwarmde?\b|\bbak(?:poeder|papier|blik|vorm|plaat)\w*|\bbraad(?:slee|pan)\w*|\bbakmeel|\bkokend[e]? (?=water|heet)|\bkookvocht|\bkookpan'
           r'|\b(?:gebakken|geroosterde?|gekookte?|gegrilde?|gefrituurde?) (?=\w)|\bmagnetron ?oven|\b(?:zout en )?(?:zwarte )?peper\b',
    drain=r'\b(?:giet|goot|gegoten) .{0,30}\baf\b|\bafgieten|\bafgiet|\bafgegoten|\buitlekken|\bvergiet\b|\blaat .{0,30}uitlek',
    keep=r'\bniet af\b|keukenpapier|\bzonder af te gieten|(?:giet|vet|olie) .{0,20}\bvet .{0,10}af',
    them=r'\b(?:ze|die|deze|hem|het)\b(?! \w+ (?:in|op|aan|van)\b)', until=r'\btot(?:dat)? .*', add=r'\b(?:voeg|kruid|bestrooi|marineer|wrijf|roer|meng|vermeng|doe|leg|schep|strooi|giet|schenk|toevoegen|verdeel|klop|bedek|mix|erbij|bij)\w*\b',
    everything=r'\balle ingredi|\balles\b|\bde ingredi', rest=r'\b(?:overige|rest van de|resterende|andere|droge|natte) ingredi', apart=r'\bintussen\b|\bondertussen\b|\b(?:andere|aparte|schone|tweede) (?:\w+ )?(?:pan|kom|schaal|koekenpan)\b',
    off=r'\b(?:borden|elk bord|garneer|serveer|serveren|opdienen|dien .{0,15}op|van het (?:vuur|gas)|uit de (?:oven|pan)|afkoelen|koelkast|vuur uit)', cook=r'\b(?:gaar|garen|bruin|goudbruin|verhit|verwarm|op (?:een )?(?:laag|zacht|hoog|matig|middelhoog) vuur|glazig)\w*',
    oven=r'\bin (?:de |een )?(?:\w+ )?oven\b', fat=r'\b(?:verhit|verwarm|smelt)\w* .{0,40}(?:olie|boter|vet|margarine)\b|\bin (?:de |het |wat |hete )*(?:\w*olie|\w*boter)\b', pan=r'\b(?:koekenpan|bakpan|hapjespan|wok)\b',
    water=r'\b(?:water|bouillon|melk|wijn|\w*bouillon)\b', out=r'\bapart\b|\bopzij\b|\buit de pan\b|keukenpapier', other=r'\b(?:magnetron|rook|gerookt|sous[- ]vide)\w*')


# ---- reading the steps
def in_order(text, language):
    """The ways of cooking that these words name, in order"""
    found = []
    if language == 'nl':
        found = [(m.start(), name) for name, stem in dutch.STEMS.items() for m in stem.finditer(text)]
    else:
        found = [(m.start(), METHODS.by_word[m[0].lower()]) for m in re.finditer(r'[a-zé]+', text, re.I) if m[0].lower() in METHODS.by_word]
    return [LIKE.get(name, name) for _, name in sorted(found) if LIKE.get(name, name) in WORDS]


def forms(name):
    """The words by which the steps call it: "red onion" -> "red onion", "onion", "onions" """
    return {f for w in {name.lower(), name.lower().split()[-1]} if len(w) > 1 for f in (w, w + 's', w + 'es', w + 'en', w[:-1] + 'ies' if w.endswith('y') else w, w[:-1] + 'ves' if w.endswith('f') else w)}


def called(k, line, language):
    """A pattern that finds this line in a step"""
    family = [f for f in k.family(line.options[0]) if f in k.names]
    names = [k.dutch[f] for f in family if k.dutch.get(f)] if language == 'nl' else [k.names[f] for f in family]
    group = k.group[line.options[0]]
    some = {f for n in names for f in forms(n)}
    if group in ('meat', 'vegetable'):
        some |= {'meat': {'meat', 'vlees'}, 'vegetable': {'vegetables', 'veggies', 'groenten', 'groente'}}[group]
    return re.compile(rf'(?i)\b(?:{"|".join(sorted(map(re.escape, some), key=len, reverse=True))})\b')


def cooked_in(k, lines, steps, language='en'):
    """-> [Cooked or None] for each line. lines: engine.portion.Line. steps: [(heading, step)]. None: we do not know"""
    r = DUTCH if language == 'nl' else ENGLISH
    names = {n: called(k, l, language) for n, l in enumerate(lines) if l.sure and l.options}
    done = {n: [] for n in names}                       # per line: [[method, away, sentence]]
    dish, seen, last, now, wet, any_heat, baked = set(), set(), set(), None, False, False, False
    for sentence in (s.strip() for _, step in steps for s in re.split(r'(?<=[.;!])\s+', step) if s.strip()):
        text = r.ignore.sub(' ', sentence)
        named = r.until.sub(' ', text)
        said = {n for n, name in names.items() if name.search(named)}
        said |= ({n for n in names if not done[n]} or set(names)) if r.everything.search(text) else set(names) - seen if r.rest.search(text) else set()
        if not said and r.add.search(text) and r.them.search(named):
            said = set(last)
        last = said or last
        found = in_order(text, language)
        if r.oven.search(text) or language == 'nl' and 'bake' in found:
            found = [m for m in found if m != 'fry']                            # "bakken" in the oven
            if not {'bake', 'grill'} & set(found):
                found.append('bake')
        adds, table = bool(r.add.search(text)), bool(r.off.search(text))
        if r.apart.search(text) or baked and table:                            # another pan, or the cake is out of the oven: what follows is something else
            dish, now, wet, baked = set(), None, False, False
        if r.other.search(text):
            any_heat = True
        if not found and r.fat.search(text) and not table:
            now, wet, any_heat = 'fry', False, True
        if r.water.search(text) and (adds or 'boil' in found):
            wet = True
        if not found and r.cook.search(text):                                   # "cook until soft": in what?
            any_heat = True
            pasta = said and all(ALONE & set(k.family(lines[n].options[0])) for n in said) and not adds
            method = 'boil' if pasta or r.water.search(text) and not now else 'fry' if r.pan.search(text) or r.fat.search(text) else ('simmer' if wet and now != 'bake' else now)
            found = [method] if method else []
        if found:
            any_heat = True
            whole = adds or not said
            targets = said | dish if whole else said
            if 'bake' in found and whole:
                targets = seen | said                                           # what goes into the oven is what was made before
            for n in targets:
                for method in found:
                    done[n].append([method, False, sentence])
            dish = targets
            alone = targets and all(ALONE & set(k.family(lines[n].options[0])) for n in targets)
            now, baked = None if table or alone or found[-1] in ('bake', 'grill') else found[-1], 'bake' in found
            wet = wet or found[-1] in WET
        elif said:
            if table:
                now = None
            elif now and adds:
                for n in said:
                    done[n].append([now, False, sentence])
            if adds or not dish:
                dish = dish | said
        elif table:
            now = None
        if r.drain.search(text) and not r.keep.search(text):
            for n in said or dish:
                if done[n] and done[n][-1][0] in WET:
                    done[n][-1][1] = True
                    if sentence not in done[n][-1][2]:
                        done[n][-1][2] += ' … ' + sentence
            now, wet = None, False
        if said and not r.off.search(text) and r.out.search(text):
            dish = dish - said
        seen |= said
    out = []
    for n, l in enumerate(lines):
        ways = done.get(n)
        if ways:
            away = next((w for w in ways if w[1]), None)                        # cooked twice counts once: the water thrown away takes the most, else the last way
            method, thrown, sentence = away or ways[-1]
            if method == 'boil' and PASTA & set(k.family(l.options[0])) and re.search(r'(?i)\bcook|\bboil|\bkook', sentence) and not r.add.search(sentence):
                thrown = True                                                   # pasta by itself: nobody drinks the water
            out.append(Cooked(method, thrown, sentence))
        else:
            out.append(Cooked('none', False, '') if n in names and steps and not any_heat else None)
    return out


# ---- what is left
def left(k, ingredient, state, cooked, nutrient, sold_cooked=False):
    """-> Left. state: that of the food in the table. sold_cooked: the line says "cooked" or "a tin of" """
    if state in ('cooked', 'tinned'):
        return Left(1, False, 'measured in cooked food, so cooking is in the number already')
    if not cooked:
        return Left(1, False, 'we could not read in the steps how it is cooked, so it is counted raw')
    if cooked.method == 'none':
        return Left(1, True, 'not cooked')
    if sold_cooked:
        return Left(1, False, 'it is cooked already before it goes in, and we count that as raw')
    kind = k.cooking_kind.get(ingredient)
    if not kind:
        return Left(1, False, f'{cooked.words}, but we have no number for what that does to this food')
    x = 'sodium' if nutrient == 'salt' else nutrient                            # salt is counted from sodium
    got = k.stays.get((kind, cooked.method, 'away' if cooked.away else 'kept', x)) or k.stays.get((kind, cooked.method, '', x))
    if not got:
        return Left(1, False, f'{cooked.words}, but the tables do not say what that does to this nutrient')
    share, source, row = got
    return Left(share, True, f'{cooked.words}: about {share:.0%} is left', source, row)
