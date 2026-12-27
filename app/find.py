"""Find a dish in the catalogue. Plain code, no AI: it counts what you have and what is missing."""
import collections, re
from dataclasses import dataclass

from engine import amounts
from engine.knowledge import DB
from engine.matching import words

FREE = {'water', 'ice'}                 # everybody has these
QUALITY = {'A': 0, 'B': 1, 'C': 2}

@dataclass(frozen=True)
class Line:
    text: str
    sure: bool
    options: tuple      # ingredients. More than one = or

@dataclass(frozen=True)
class Hit:
    id: str
    title: str
    have: int
    missing: tuple      # the texts of the ingredients that you do not have
    almost: tuple       # "lemon juice: you have lemon"
    unsure: int         # lines the app did not understand
    soon: tuple         # uses something that must be used soon
    allergens: tuple    # why it is not for you

class Finder:
    def __init__(self, k):
        self.k = k; self.lines = collections.defaultdict(list); self.info = k.recipe_info()
        for r, _, text, sure, options in k.recipe_lines(): self.lines[r].append(Line(text, sure, options))
        self.search = {i: ' '.join(re.findall(r'\w+', x['title'].lower())) for i, x in self.info.items()}

    def named(self, text):
        """The ingredients somebody names in a sentence, in Dutch or English: "ik wil mijn zalm opmaken" -> [salmon]"""
        out, w = [], words(text); at = 0
        while at < len(w):
            for size in range(min(4, len(w) - at), 0, -1):
                n = ' '.join(w[at:at + size]); i = self.k.aliases.get((n, 'nl')) or self.k.aliases.get((n, 'en'))
                if i: out.append(i); at += size; break
            else: at += 1
        return list(dict.fromkeys(out))

    def at_home(self, options, home):
        """The thing in your kitchen that fits this line, or None. Cheddar is cheese, but cheese is not cheddar."""
        for h, family in home.items():
            if set(options) & family: return h
        return None
    def maybe(self, options, stock): return next((s for o in options for s in self.k.made_from.get(o, ()) if s in stock), None)
    def home(self, stock): return {i: set(self.k.family(i)) for i in stock}

    def allergens(self, recipe, mine):
        """[(ingredient, allergen)] that this recipe certainly has. Empty is no proof that it is safe."""
        if not mine: return ()
        return tuple((self.k.names[l.options[0]], a) for l in self.lines[recipe] if l.options for a, level in self.k.allergens(l.options[0]) if a in mine and level == 'contains')

    def fits(self, recipe, diet):
        """vegan or vegetarian, as far as we can see: every line understood, and every ingredient known to fit. One doubt = no."""
        return all(l.sure and l.options and self.k.diet(l.options[0]).get(diet) == 'yes' for l in self.lines[recipe] if not FREE & set(l.options))

    def find(self, stock, want=(), text='', mine=(), soon=(), limit=24, most_missing=None):
        """Best first: has what you ask for, least missing, uses what must go soon, best quality."""
        home, out = self.home(stock), []; asked = [w for w in re.findall(r'\w+', text.lower())]
        for r, lines in self.lines.items():
            if self.info[r]['quality'] == 'C': continue
            if want and not all(any(w in self.k.family(o) for l in lines if l.sure for o in l.options) for w in want): continue
            if asked and not all(w in self.search[r].split() for w in asked): continue
            need = [l for l in lines if l.sure and not FREE & set(l.options)]
            if len(need) < 2: continue
            got = [(l, self.at_home(l.options, home)) for l in need]; hint = {l: self.maybe(l.options, stock) for l, h in got if not h}
            missing = tuple(' or '.join(self.k.names[o] for o in l.options) for l, h in hint.items() if not h); almost = tuple(f'{self.k.names[l.options[0]]}: you have {self.k.names[h]}' for l, h in hint.items() if h)
            if most_missing is not None and len(missing) > most_missing: continue
            bad = self.allergens(r, mine)
            if bad: continue
            out.append(Hit(r, self.info[r]['title'], len(need) - len(hint), tuple(dict.fromkeys(missing)), tuple(dict.fromkeys(almost)), sum(not l.sure for l in lines), tuple(dict.fromkeys(h for _, h in got if h in soon)), bad))
        return sorted(out, key=lambda h: (len(h.missing) + len(h.almost) / 4 + h.unsure / 2 - len(h.soon) - .2 * min(h.have, 8), QUALITY[self.info[h.id]['quality']], h.title))[:limit]

    def page(self, recipe):
        """Everything of one recipe: the original text and what we understand of it."""
        text = (DB.parent.parent/'catalogue'/self.info[recipe]['file']).read_text(encoding='utf-8')
        body = re.sub(r'^---.*?^---', '', text, flags=re.S | re.M); part = re.search(r'^## (?:Procedure|Method|Preparation|Directions|Instructions)\b.*?$(.*?)(?=^## |\Z)', body, re.M | re.S)
        plain = lambda s: re.sub(r'\*\*?|\[([^\]]*)\]\([^)]*\)', lambda m: m[1] or '', s).strip()
        steps, head = [], ''
        for l in (part[1] if part else body).split('\n'):
            if m := re.match(r'^#+ (.+)', l): head = m[1] if part else ''
            elif m := re.match(r'^\s*\d+\.\s+(.+)', l): steps.append((head, plain(m[1])))
        intro = re.search(r'^# .+?\n+([^#|\n-][^\n]{30,})', body, re.M)
        return {**self.info[recipe], 'steps': steps, 'intro': plain(intro[1]) if intro else '', 'lines': [(l, amounts.grams(self.k, l.options[0], l.text) if l.sure and l.options else None) for l in self.lines[recipe]]}

def servings(text):
    """'6–8' -> 6. None when the recipe does not say how many people it is for."""
    m = re.match(r'\s*(\d+)(?:\s*[–-]\s*\d+)?\s*(?:servings?|persons?|people|portions?)?\s*$', text or ''); return int(m[1]) if m and int(m[1]) else None

def minutes(text):
    """'bake for 25–30 minutes' -> 25, for the timer. The first time in the step."""
    m = re.search(r'(\d+)(½)?(?:\s*(?:-|–|to)\s*\d+½?)?\s*(minutes?|mins?|hours?|hrs?)\b', text)
    return (int(m[1]) + (.5 if m[2] else 0)) * (60 if m[3].startswith('h') else 1) if m else None
