"""Take a recipe apart. This describes a recipe, it does not judge it: there is no total score.

Every number can be traced: each part of the result has `because` with the counts or measurements behind it.
"""
import itertools, re
from dataclasses import dataclass, field

from .cuisines import NO_FINGERPRINT, look_alike
from .matching import Matcher, ingredient_lines, load_list
from .methods import Methods

STRONG = {'sweet': 50, 'sour': 33, 'bitter': 20, 'umami': 24, 'salt': 42, 'fat': 64}     # about the top 10% of the 627 tasted foods
# Never tasted by the panel, but their main taste is what they are.
OBVIOUS = {'salt': 'salt', 'sugar': 'sweet', 'caster-sugar': 'sweet', 'powdered-sugar': 'sweet', 'brown-sugar': 'sweet', 'vinegar': 'sour',
           'white-wine-vinegar': 'sour', 'red-wine-vinegar': 'sour', 'apple-cider-vinegar': 'sour', 'rice-vinegar': 'sour', 'white-vinegar': 'sour',
           'lime-juice': 'sour', 'lemon': 'sour', 'lime': 'sour', 'msg': 'umami', 'heavy-cream': 'fat', 'lard': 'fat', 'ghee': 'fat'}

@dataclass
class Part:
    text: str
    because: list = field(default_factory=list)

@dataclass
class Analysis:
    title: str
    known: list                 # ingredients we are sure about
    unsure: list                # lines we could not match with certainty
    tastes: dict                # sense -> Part
    familiar: Part
    unusual: Part
    cuisines: Part
    methods: Part

def read_markdown(text):
    """-> title, ingredient lines, step text. The format of catalogue/recipes and private recipes."""
    title = re.search(r'^#\s+(.+)$', text, re.M)
    block = re.search(r'^##\s+Ingredients\s*$(.*?)(?=^##\s|\Z)', text, re.M | re.S)
    lines = re.findall(r'^\s*[-*]\s+(.+)$', block[1], re.M) if block else []
    return title[1] if title else 'Recipe', list(ingredient_lines(lines)), text

def pair_shares(k, items, without=None):
    """How many pairs are common, seen, new or unknown. The basics are left out: salt goes with everything."""
    pairs = {(a, b): k.pair(a, b, without) for a, b in itertools.combinations(sorted(set(items) - k.basics), 2) if not k.related(a, b)}
    return pairs, {s: [p for p, v in pairs.items() if v.status == s] for s in ('common', 'seen', 'new', 'unknown')}

def taste_sources(k, items):
    out = {}
    for sense, limit in STRONG.items():
        because = []
        for i in items:
            best = max((t for t in k.tastes(i) if t.sense == sense), key=lambda t: t.score, default=None)
            if best and best.score >= limit: because.append(f'{k.names[i]}: up to {best.score:.0f} of 100, tasted as "{best.food}" ({best.state}), Dutch taste database no. {best.code}')
            elif OBVIOUS.get(i) == sense: because.append(f'{k.names[i]}: by nature, not measured')
        out[sense] = Part(f'{len(because)} strong source{"" if len(because) == 1 else "s"}' if because else 'no strong source found', because)
    return out

def analyse(k, title, lines, steps, recipe_id=None):
    matcher, methods = Matcher(load_list()[1]), Methods()
    known, unsure = [], []
    for line in lines:
        hits, how = matcher.line(line)
        if how == 'sure': known += [h for h in hits if h not in known]
        else: unsure.append(line)
    n = lambda i: k.names[i]
    pairs, by = pair_shares(k, known, recipe_id); total = len(pairs)
    pct = lambda s: f'{100 * len(by[s]) / total:.0f}%' if total else 'unknown'
    closest = sorted((p for p in by['common'] if pairs[p].recipes >= 3), key=lambda p: -pairs[p].recipes / pairs[p].expected)[:3]
    familiar = Part(f'{pct("common")} of the combinations are common, {pct("seen")} were seen before, {pct("new")} are new to us, {pct("unknown")} unknown' if total else 'too few ingredients to say',
                    [f'{n(a)} + {n(b)}: in {pairs[a, b].recipes} of our recipes, by chance it would be {pairs[a, b].expected:.1f}' for a, b in closest])
    rare = sorted(by['new'], key=lambda p: -pairs[p].expected)[:3]
    unusual = Part(', '.join(f'{n(a)} + {n(b)}' for a, b in rare) if rare else 'nothing new',
                   [f'{n(a)} is in {len(k.used_in.get(a, ()))} recipes and {n(b)} in {len(k.used_in.get(b, ()))}, never together (by chance: {pairs[a, b].expected:.1f}); no link in FlavorGraph' for a, b in rare])
    guess = look_alike(k, known, recipe_id)[:3] if len(known) >= 3 else []
    note = [f'compared with {len(k.cuisines) - len(NO_FINGERPRINT)} cuisines, without American; the first guess is right about half the time'] if guess else []
    cuisines = Part(', '.join(f'{c} {100 * s:.0f}%' for c, s, _ in guess) or 'too few ingredients to say',
                    [f'{c}: because of {", ".join(map(n, why))}' for c, _, why in guess if why] + note)
    found = methods.in_recipe(steps); heat = {methods.heat(m) for m in found}
    kind = 'dry and wet heat' if {'dry', 'wet'} <= heat else 'dry heat' if 'dry' in heat else 'wet heat' if 'wet' in heat else 'no heat found'
    return Analysis(title, known, unsure, taste_sources(k, known), familiar, unusual, cuisines,
                    Part(f'{", ".join(sorted(found)) or "none found"} ({kind})', ['found by word in the steps, see knowledge/methods.yaml']))

def show(k, a):
    out = [a.title, '=' * len(a.title), f'Recognised: {", ".join(k.names[i] for i in a.known)}']
    if a.unsure: out.append(f'Not sure about: {"; ".join(a.unsure)}. These do not count below.')
    out += ['', 'TASTE: strong sources per taste. It does not say how the finished dish tastes.']
    for sense, p in a.tastes.items(): out += [f'  {sense:<7}{p.text}'] + [f'         - {b}' for b in p.because]
    for name, p in (('FAMILIAR', a.familiar), ('UNUSUAL', a.unusual), ('LOOKS LIKE', a.cuisines), ('METHODS', a.methods)):
        out += ['', f'{name}: {p.text}'] + [f'         - {b}' for b in p.because]
    return '\n'.join(out)
