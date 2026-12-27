"""What the open cookbook says about an ingredient: how to choose and keep it, its season, what can replace it.

The words are theirs, cut out of catalogue/ingredients/*.md, and every piece keeps its page and revision. We add nothing.
"""
import collections, re
from dataclasses import dataclass
from engine.matching import key
from .cards import LINKS, ROOT
from .link import read as rows

TOPICS = {
    'choose-and-keep': r'selection(?: and storage)?|storage|buying|purchasing',
    'season': r'seasonality|season',
    'swap': r'substitutions?|substitutes?|replacements?',
    'prepare': r'preparation|techniques|cooking',
    'use': r'uses?|usage|culinary uses?',
    'what-it-is': r'characteristics|description|flavou?r',
}


@dataclass
class Guide:
    ingredient: str
    topic: str
    text: str
    file: str
    url: str
    revision: str


def sections(text):
    """The headings of the second level with what is below them"""
    parts = re.split(r'(?m)^## (.+)$', text)
    return list(zip(parts[1::2], (p.strip() for p in parts[2::2])))


def read(alias):
    """Every article whose title is exactly one of our names"""
    never = {(r['ingredient'], r['topic']) for r in rows(LINKS/'never-guides.csv')}
    out, seen = [], set()
    for f in sorted((ROOT/'catalogue/ingredients').glob('*.md')):
        text = f.read_text(encoding='utf-8')
        head = dict(re.findall(r'(?m)^(title|source|revision): "?(.*?)"?$', text.split('\n---\n')[0]))
        ingredient = alias.get((key(head.get('title', '')), 'en'))
        if not ingredient or 'source' not in head:
            continue
        for heading, body in sections(text):
            topic = next((t for t, pattern in TOPICS.items() if re.fullmatch(pattern, heading.strip(), re.I)), None)
            if topic and len(body) > 30 and (ingredient, topic) not in seen and not {(ingredient, topic), (ingredient, '')} & never:
                body = re.sub(r"\*'\*'|\*'|'\*", "'", body)                    # leftovers of the wiki marks
                seen.add((ingredient, topic))
                out.append(Guide(ingredient, topic, body, f'catalogue/ingredients/{f.name}', head['source'], head.get('revision', '')))
    return out


# "leeks may be substituted FOR onions": then the page is about the leek, but the swap goes the other way.
AWAY = re.compile(r'(?i)\b(?:substitut\w+|replace\w*|stand in|used|swapped|exchanged)\b[^.]{0,25}?\b(?:for|instead of|in place of)\b|\b(?:can|may) replace\b')
SAYS_SWAP = re.compile(r"(?i)substitut|replac|\bswap|\binstead\b|\balternative|\bin place of|\bwork(?:s)?\b|\bstand in|can't (?:get|find)|\bone-to-one\b|\bequal amounts?\b|\bused similarly|\bused (?:pretty much )?identically|\blooking for another\b|\bpotential options?\b")
OTHER_POINT = re.compile(r'(?i)\bmade (?:with|from|by)\b|\bbased on\b|\bexamples? of\b|\blower in\b|\bdue to the\b|\bcomponent of\b|\bcooking with\b|\bin the texture\b|\bin the wine\b')
TOO_VAGUE = {'sweetener', 'savory', 'seaweed', 'fish', 'meat', 'spice', 'herb', 'corn', 'orange', 'water', 'fondant'}
NOT = re.compile(r"(?i)\b(?:not|never|(?:is|are|was|do|does|did|should|wo|would|could)n't|can't (?:be|simply|just|always)|no good|poor|cannot|avoid|unlike|different from|nothing|losing|lose)\b")


def direction(ingredient, others, sentence, named):
    """Who replaces whom in this sentence on the page of `ingredient`? -> [(this, can be replaced by that)]

    "Use shallots instead": the ingredient of the page is replaced. "Leeks may be substituted for onions", on the page of the leek: the other way.
    """
    away = AWAY.search(sentence)
    if not away:
        return [(ingredient, o) for o in others]
    before, after = named(sentence[:away.start()]), named(sentence[away.end():])
    if ingredient in after:                                      # "shallots can be used instead of onions", on the page of the onion
        return [(ingredient, o) for o in others if o in before]
    if ingredient in before or not before:                       # "it can be used instead of onions"
        return [(o, ingredient) for o in others if o in after]
    return []                                                    # it is about two other things


def swaps(guides, matcher):
    """Ingredients named in the text about swaps: (ingredient, can be replaced by, the sentence, guide). Only clear sentences."""
    names = sorted(matcher.names, key=len, reverse=True)
    pattern = re.compile(r'\b(' + '|'.join(re.escape(n) for n in names if len(n) > 2) + r')\b')
    named = lambda text: list(dict.fromkeys(matcher.names[m] for m in pattern.findall(key(text))))
    never = {(r['ingredient'], r['instead']) for r in rows(LINKS/'never-swaps.csv')}
    without_links = lambda text: re.sub(r'\[([^\]]*)\]\([^)]*\)|[*_]', lambda m: m[1] or '', text)
    out = {}
    for g in guides:
        if g.topic != 'swap':
            continue
        for sentence in re.split(r'(?<=[.!?])\s+|\n+', without_links(g.text)):
            if NOT.search(sentence) or OTHER_POINT.search(sentence) or not SAYS_SWAP.search(sentence):
                continue
            others = [i for i in named(sentence) if i != g.ingredient and i not in TOO_VAGUE and not i.startswith('mixed-')]
            if not 0 < len(others) <= 6:
                continue
            for pair in direction(g.ingredient, others, sentence, named):
                if pair not in never:
                    out.setdefault(pair, (sentence.strip(' -'), g))
    return [(a, b, s, g) for (a, b), (s, g) in out.items()]
