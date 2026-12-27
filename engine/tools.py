"""Which kitchen tools a recipe asks for, each with the sentence that proves it. The words are in knowledge/tools.yaml.

Three answers for a tool: needed, one of (a blender or a food processor: one is enough), optional.
It reads the equipment list and the steps, not the notes: "you can also do this in a slow cooker" is another dish.
"""
import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from .answer import NO, UNKNOWN, YES, Answer
from .recipe_text import read_recipe

WORDS = yaml.safe_load((Path(__file__).resolve().parent.parent/'knowledge/tools.yaml').read_text(encoding='utf-8'))
TOOLS = WORDS['tools']                                      # tool -> its names and words
WAYS = re.compile(WORDS['ways'], re.I)
_vessels = yaml.safe_load((Path(__file__).resolve().parent/'vessels.yaml').read_text(encoding='utf-8'))
VESSELS = _vessels['vessels']                              # the same for pans and trays. Never asked about, and no filter: only to show what a dish needs
NEEDED, ONE_OF, OPTIONAL = 'needed', 'one of', 'optional'
CLAUSE = re.compile(r'[,;()]|\bthen\b')
SENTENCE = re.compile(r'(?<=[.!?])\s+(?=[A-Z0-9(*])|(?<=;)\s+')
OR = {'en': r'(?:or|/)', 'nl': r'(?:of|/)'}


@dataclass(frozen=True)
class Need:
    """One tool of one recipe"""
    tool: str
    need: str                       # needed, one of, optional
    one_of: int | None              # tools with the same number: one of them is enough
    how: str                        # 'named', or 'action': the word "puree" asks for a blender or something like it
    where: str                      # 'equipment', 'step' or 'title'
    sentence: str                   # the words of the recipe


@dataclass(frozen=True)
class Mention:
    """A tool in a sentence, before we compare it with the rest of the recipe"""
    tool: str
    need: str
    group: tuple                    # the tools that can do the same here, this one too
    instead: bool = False           # optional because a thing that everybody has does it too: "a wok or a pan"


def any_of(some, whole=True):
    joined = '|'.join(f'(?:{w})' for w in some)
    return rf'\b(?:{joined})(?!\w)' if whole else rf'(?:{joined})'


class Reader:
    """All patterns of one language, for the tools or for the vessels"""
    def __init__(self, lang, vessels=False):
        w, self.vessels = WORDS, vessels
        self.tools = {t: re.compile(any_of(x['words'][lang])) for t, x in (VESSELS if vessels else TOOLS).items()}
        self.other = re.compile(any_of(_vessels['not a vessel'][lang] if vessels else w['not a tool'][lang]))
        self.actions = [(a['tools'], re.compile(any_of(a[lang], whole=False)), re.compile(a['unless']) if a.get('unless') else None) for a in w['actions'] if a[lang] and not vessels]
        self.start = re.compile(rf"^\W*{any_of(w['optional'][lang]['start'])}")
        self.near = re.compile(any_of(w['optional'][lang]['near']))
        self.aside = re.compile(self.near.pattern + r'(?:\W+\w+){0,2}\W*')
        self.way = re.compile(rf"^\W*{any_of(w['other way'][lang], whole=False)}")
        self.without = re.compile(rf"\b{any_of(w['without'][lang], whole=False)}(?:\w+ ){{0,2}}$")
        self.no_owner = re.compile(r"(?:not|n't) (?:have|own)|instead of|in place of|than|in plaats van")
        self.oder = re.compile(rf"(?:\b|(?<=\W)){OR[lang]}(?:\b|(?=\W))")
        plain = any_of([_vessels['everyday']] if vessels else w['everyday'][lang]) + r'(?!\s+gril)'              # "stovetop grill pan" is a grill pan
        self.after = re.compile(rf"^[\s,(]*(?:\w+ )?{OR[lang]} ?(?:[\w-]+[ -]){{0,4}}?{plain}")
        self.trailing = re.compile(rf'[\s,]*{OR[lang]} (?:other|another|some|ander)')
        self.listed = re.compile(rf"^[^.;,]{{0,40}},[^.;,]{{0,40}}, {OR[lang]} (?:\w+ )?(?:(?:on|in|with|by|op|met) )?(?:an? |the |een |de |het )?{plain}")      # "in a microwave, a pressure cooker, or slowly on a stove"
        self.before = re.compile(rf"{plain}[\s,)]*{OR[lang]} (?:\w+[ -]){{0,4}}$|{OR[lang]} (?:use|gebruik) (?:an? |the |een |de )?(?:\w+ )?$")

    def spots(self, text):
        """[(start, end, tool)], the longest name first: a dutch oven is no oven"""
        text = self.other.sub(lambda m: '_' * len(m[0]), text)
        found = [(m.start(), m.end(), t) for t, p in self.tools.items() for m in p.finditer(text)]
        out = []
        for s, e, t in sorted(found, key=lambda x: (x[0] - x[1], x[0])):
            if not any(s < e2 and s2 < e for s2, e2, _ in out):
                out.append((s, e, t))
        return sorted(out)

    def chains(self, text, spots):
        """Tools with "or" between them: [[blender, food processor], [oven]]. "a, b or c" is one chain, "a, b and c" is three."""
        runs, choice = [], []
        for spot in spots:
            gap = text[runs[-1][-1][1]:spot[0]] if runs else '.'
            either = len(gap) < 45 and not re.search(r'[.:]', gap) and bool(self.oder.search(gap))
            if either or re.fullmatch(r'\s*,\s*(?:an? |the |een |de )?(?:\w+ )?', gap):
                runs[-1].append(spot)
                choice[-1] |= either
            else:
                runs.append([spot])
                choice.append(False)
        out = []
        for run, either in zip(runs, choice):
            either |= bool(self.trailing.match(text[run[-1][1]:]))              # "a food processor, blender or other method"
            out += [run] if either else [[spot] for spot in run]
        return out

    def sentence(self, text, earlier=()):
        """-> [Mention]. earlier: the tools that the same step named before this sentence"""
        text = text.lower().replace('’', "'")
        spots = self.spots(text)
        chains = self.chains(text, spots)
        out = []
        for chain in chains:
            group = tuple(dict.fromkeys(t for _, _, t in chain))
            for s, e, tool in chain:
                before, after = text[:s], text[e:]
                if m := self.without.search(before):
                    if self.no_owner.search(m[0]):
                        out.append(Mention(tool, OPTIONAL, ()))
                    continue
                clause = CLAUSE.split(before)[-1] + text[s:e] + CLAUSE.split(after)[0]
                aside = re.match(r'\s*\(([^)]*)\)|\s*,\s*([^,.;]*)', after)
                loose = (re.search(r'\b(?:if|when|als) (?:you are |you\'re |je )?$', before) or self.start.search(text) or self.near.search(clause) or aside and self.aside.fullmatch((aside[1] or aside[2] or '').strip()))
                instead = not (self.vessels and len(chain) > 1) and bool(self.after.search(after) or self.listed.search(after) or self.before.search(before))      # the "pan" of "or a roasting pan" is no plain pan
                if self.way.search(text) and earlier and tool not in earlier:
                    out.append(Mention(tool, ONE_OF, (*earlier, tool)))
                elif loose or instead or self.way.search(text) and tool not in earlier:
                    out.append(Mention(tool, OPTIONAL, (), instead))
                elif len(group) > 1:
                    out.append(Mention(tool, ONE_OF, group))
                else:
                    out.append(Mention(tool, NEEDED, ()))
        return out

    def acts(self, text):
        """[tools] that a word like "bake" or "puree" asks for"""
        low = self.other.sub(lambda m: '_' * len(m[0]), text.lower())
        return [tools for tools, asks, unless in self.actions if asks.search(low) and not (unless and unless.search(low)) and not self.start.search(low)]


READERS = {lang: Reader(lang) for lang in ('en', 'nl')}
VESSEL_READERS = {lang: Reader(lang, vessels=True) for lang in ('en', 'nl')}


def equipment(text):
    """The lines of the list under "Equipment", when the recipe has one"""
    part = re.search(r'(?ims)^##+ [^\n]*equipment[^\n]*\n(.*?)(?=^##|\Z)', text)
    return [re.sub(r'\*\*?|\[([^\]]*)\]\([^)]*\)', lambda m: m[1] or '', x).strip() for x in re.findall(r'(?m)^\s*(?:[-*]|\d+\.)\s+(.+)', part[1])] if part else []


def of_recipe(text, language='en'):
    """-> [Need], or None when the recipe has no steps we can read: then the tools are not known.

    The first time a tool is named decides: "in a blender or food processor" and later "run the blender" stays one of the two.
    But what was optional and is later simply used, is needed.
    """
    steps = read_recipe(text)[1]
    if not steps:
        return None
    found = read(equipment(text), [s for _, s in steps], READERS[language])
    title = re.search(r'(?m)^# (.+)', text)
    for tool in WORDS['in the title'] if title else ():
        if tool not in found and re.search(WORDS['title words'].get(tool) or READERS[language].tools[tool].pattern, title[1].lower()):
            found[tool] = Need(tool, NEEDED, None, 'named', 'title', title[1])
    ways = list(dict.fromkeys(h for h, _ in steps if WAYS.search(h.strip('* '))))
    if len(ways) > 1:
        two_ways(found, [{t for t, n in read([], [s for h, s in steps if h == way], READERS[language]).items() if n.need != OPTIONAL} for way in ways])
    return sorted(tidy(found), key=lambda n: ((NEEDED, ONE_OF, OPTIONAL).index(n.need), n.one_of or 0, list(TOOLS).index(n.tool)))


def vessels_of(text, language='en'):
    """-> [Need] of the pans and trays that matter, or None when the recipe has no steps we can read. A list that says "large pot" is a need; "a pan" is not in it."""
    steps = [s for _, s in read_recipe(text)[1]]
    if not steps:
        return None
    found = tidy(read(equipment(text), steps, VESSEL_READERS[language]))
    return sorted(found, key=lambda n: ((NEEDED, ONE_OF, OPTIONAL).index(n.need), n.one_of or 0, list(VESSELS).index(n.tool)))


def two_ways(found, ways):
    """In the oven, or on the stove: a tool that not every way uses is a choice, or optional when one way needs nothing special"""
    only = {t for way in ways for t in way if not all(t in other for other in ways)}
    choice = all(way & only for way in ways)
    number = max((n.one_of or 0 for n in found.values()), default=0) + 1
    for t in only & set(found):
        n = found[t]
        found[t] = Need(t, ONE_OF if choice else OPTIONAL, number if choice else None, n.how, n.where, n.sentence)


def read(equipment_lines, steps, reader):
    """-> {tool: Need} of these lines"""
    found = Found()
    for where, texts in (('equipment', equipment_lines), ('step', steps)):
        for whole in texts:
            earlier = []
            for sentence in SENTENCE.split(whole):
                said = reader.sentence(sentence, tuple(dict.fromkeys(earlier)))
                for m in said:
                    found.add(m, where, sentence.strip())
                earlier += [m.tool for m in said if m.need != OPTIONAL]
    for sentence in (s for whole in steps for s in SENTENCE.split(whole)):
        for tools in reader.acts(sentence):
            if not set(tools) & set(found.needs) and not (tools == ['oven'] and HEATS & set(found.needs)):
                group = tuple(tools) if len(tools) > 1 else ()
                for t in tools:
                    found.add(Mention(t, ONE_OF if group else NEEDED, group), 'step', sentence.strip(), 'action')
    return found.needs


HEATS = {'microwave', 'grill', 'waffle-iron', 'bread-machine', 'slow-cooker', 'air-fryer', 'griddle', 'dutch-oven', 'broiler'}      # "bake" can be in one of these


class Found:
    """What we know of one recipe so far. Every new mention is put next to what was said before."""

    def __init__(self):
        self.needs = {}                 # tool -> Need
        self.choices = 0                # how many groups of "one of these" there are
        self.replaceable = set()        # "a wok or a pan": and later "the wok" is still that one

    def add(self, m, where, sentence, how='named'):
        old = self.needs.get(m.tool)
        if m.instead:
            self.replaceable.add(m.tool)
        if not old:
            need, number = self.choice(m, sentence) if m.need == ONE_OF else (m.need, None)
        elif where == 'step' and old.where == 'equipment' and old.need == NEEDED and m.need != ONE_OF:
            need, number = m.need, None                      # the step says what the list does not: "if desired, use a stick blender"
        elif where == 'step' and old.where == 'step' and old.need == OPTIONAL and m.need == NEEDED and m.tool not in self.replaceable:
            need, number = NEEDED, None
        else:
            return
        self.needs[m.tool] = Need(m.tool, need, number, how, where, sentence)

    def choice(self, m, sentence):
        """-> (one of, its number). Optional when another tool of the choice is needed anyway: "oven or microwave", and the cake goes in the oven"""
        partners = [self.needs[t] for t in m.group if t != m.tool and t in self.needs]
        if any(p.need == NEEDED for p in partners):
            return OPTIONAL, None
        for p in partners:
            if p.need == ONE_OF and p.sentence == sentence:
                return ONE_OF, p.one_of
        self.choices += 1
        return ONE_OF, self.choices


def tidy(found):
    """A choice with one tool left in it is no choice: its other half is needed or optional by another sentence"""
    sizes = {}
    for n in found.values():
        sizes[n.one_of] = sizes.get(n.one_of, 0) + 1
    return [n if n.need != ONE_OF or sizes[n.one_of] > 1 else Need(n.tool, OPTIONAL, None, n.how, n.where, n.sentence) for n in found.values()]


def enough(needs, have):
    """Can you make it with your tools? needs: what of_recipe gave. have: {tool: True or False}; a tool you were never asked about is not in it.

    A no wins from an unknown: without an oven there is no cake, whatever else we do not know.
    """
    if needs is None:
        return Answer(UNKNOWN, ('we could not read the steps of this recipe',))
    name = lambda t: TOOLS[t]['en']
    groups = {}
    for n in needs:
        if n.need != OPTIONAL:
            groups.setdefault(n.one_of or n.tool, []).append(n)
    missing, unsure = [], []
    for some in groups.values():
        said = [have.get(n.tool) for n in some]
        if not any(said):
            words = ' or '.join(name(n.tool) for n in some)
            (unsure if None in said else missing).append(f'{words}: "{some[0].sentence}"')
    if missing:
        return Answer(NO, tuple(f'you do not have: {x}' for x in missing))
    if unsure:
        return Answer(UNKNOWN, tuple(f'you did not say if you have: {x}' for x in unsure))
    return Answer(YES, ('you have every tool it names',) if groups else ('it names no special tool',))
