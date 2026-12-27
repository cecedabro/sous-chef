"""Read the name of a food in a table: which food is it, and in what state?

    'Beans, kidney, red, mature seeds, raw'  ->  words {bean, kidney, red}, state raw

Tables write names back to front and full of details. We take the words apart, put the state aside, drop words that never change WHICH food it is,
and what is left must be exactly one of our names. One word too many means: not this food. So we rather miss a link than make a wrong one.
"""
import re
from engine.matching import words

STATES = {
    'raw': 'raw uncooked',
    'cooked': 'boiled cooked steamed baked roasted grilled stewed microwaved poached braised simmered broiled',
    'dried': 'dried dehydrated dry',
    'tinned': 'canned tinned jarred',
    'smoked': 'smoked',
}
STATE = {w: state for state, line in STATES.items() for w in line.split()}
# Pieces of text that say nothing about WHICH food it is, or that hide a word that does ("fat" in "lean and fat").
NOISE = re.compile(r'''(?x)\b(?:mature\ seeds? | trimmed\ to\ [^,]*fat | separable\ (?:lean\ and\ fat|lean\ only|lean|fat) | lean\ and\ fat | flesh(?:\ and\ skin|\ only|\ without\ skin)? | with(?:out)?\ skin | skin\ not\ eaten |
    (?:in|with)\ (?:unsalted\ |salted\ )?water | with(?:out)?\ (?:added\ )?(?:salt|bones?)(?:\ added)? | (?:no|without)\ (?:added\ )?(?:salt|sugar|fat)(?:\ added)? | \d+(?:[.,]\d+)?\s*%\ (?:fat|vol) | in\ brine | not\ further\ defined | year\ round | type\ \d+ | drained\ solids?)\b''')
HARMLESS = set('''average fresh prepared unprepared all variety type commercial commercially regular plain natural unspecified generic mature edible portion ripe purchased only added of the and or solid liquid drained imported
 domestic nfs ns as to eaten pan lean trimmed retail cut grade choice select ready eat heat washed peeled unpeeled skinless boneless unenriched enriched unsalted
 pasteurized pasteurised conventional sample mean fillet spice herb table stick block hard'''.split())
# With one of these it became another food. Only fine when our own name says it too.
OTHER = re.compile(r'''(?ix)\b(?:fried | breaded | battered | oil | fat | seeds? | skin | stuffing | sweetened | sugared | filled | stuffed | flavou?red | mix | dish | babyfood | infant | imitation | substitute | light | low | reduced | free | fortified |
    homemade | recipe | restaurant | sandwich | soup | salad | condensed | powder(?:ed)? | juice | sauce | paste | flour | cake | pie | bread | snacks? | candies | cereal | concentrated? | peel | leaves | leaf | sprout(?:ed|s)? |
    kernel | liver | heart | nectar | ice | mashed | pur[eé]e | crisps | drink | gravy | blood | bran | germ | syrup | dressing | butter | cheese | milk | cream | vinegar | wine | sugar | salt | water | tea | pickled | candied | glazed)\b''')
# With one of these it is never the plain food, whatever our name says.
NEVER = re.compile(r'(?i)\bin [^,]*\b(?:sauce|syrup|oil|juice|vinegar|batter|sugar|cream|jelly)\b|\bwith (?!(?:peel|germ|bran|rind)\b)|evapora?ted\)|\balohol|babyfood|baby food|fast food|\bmeal\b.*\bready|\bpatties|\bskin only|\bfat only')


def plain(name):
    """The name without brackets and noise."""
    name = re.sub(r'(?i)\bdry[- ](?:roasted|grilled|heat|fried)\b', 'roasted', re.sub(r'\([^)]*\)', ' ', name))           # that is not dried
    name = re.sub(r'(?i)\b(wine|sherry|vermouth|cider)\b(.*?)\bdry\b', r'\1\2', name)                                                # nor is this
    return NOISE.sub(' ', name)


def read(name):
    """-> (the words that name the food, the state or None)"""
    said = words(plain(name))
    states = [STATE[w] for w in said if w in STATE]
    return [w for w in said if w not in STATE], 'cooked' if 'cooked' in states else next(iter(states), None)               # stewed dried figs are cooked


def index(alias):
    """All our English names by their words, in any order."""
    out = {}
    for (name, lang), i in alias.items():
        if lang == 'en':
            out.setdefault(frozenset(name.split()), set()).add(i)
    return {w: next(iter(i)) for w, i in out.items() if len(i) == 1}           # two ingredients with the same words: no guess


def find(name, known):
    """-> (ingredient, state) or None. `known` comes from index()."""
    if NEVER.search(re.sub(NOISE, ' ', name)):
        return None
    said, state = read(name)
    everything = frozenset(words(plain(name)))
    for these in (everything, everything - HARMLESS, frozenset(said), frozenset(said) - HARMLESS):       # first with the state: "smoked salmon" is a name of ours
        if these in known:
            hit = known[these]
            break
    else:
        return None
    ours = {w for names, i in known.items() if i == hit for w in names}
    if any(not set(words(m[0])) <= ours for m in OTHER.finditer(plain(name))):
        return None
    return hit, state or 'as-sold'
