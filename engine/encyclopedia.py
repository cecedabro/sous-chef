"""The encyclopedia: pages built from the data, for people and for the AI. No sentence here is made up; every number names its source."""
import collections, itertools, re
from pathlib import Path
import yaml
from . import questions
from .knowledge import STRONG_LINK
from .matching import key

ROOT = Path(__file__).resolve().parent.parent
SHOW = ('energy-kcal', 'protein', 'fat', 'fat-saturated', 'carbohydrate', 'sugars', 'fibre', 'salt', 'calcium', 'iron', 'magnesium', 'potassium', 'zinc', 'iodine', 'selenium',
        'vitamin-a', 'vitamin-b1', 'vitamin-b2', 'vitamin-b3', 'vitamin-b6', 'folate', 'vitamin-b12', 'vitamin-c', 'vitamin-d', 'vitamin-e', 'vitamin-k1')
AROMA = ('spice', 'herb', 'wild plant')

def amount(v): return 'trace' if v[3] == 'trace' else f"{'below ' if v[3] else ''}{v[1]:g} {v[2]}"
def page(title): return re.sub(r'[ ()?%]', lambda m: {' ': '_', '(': '%28', ')': '%29', '?': '%3F', '%': '%25'}[m[0]], title)      # the title of a Wikipedia article in a link
def table(head, rows): return '\n'.join(['| ' + ' | '.join(head) + ' |', '|' + '---|' * len(head), *('| ' + ' | '.join(str(c) for c in r) + ' |' for r in rows)])

def care_text(rule):
    """A safety rule in one sentence"""
    if 'sign' in rule or 'text' in rule: return rule.get('sign') or rule['text']
    if 'danger' in rule: return f"mistaken for {rule['danger']}. {rule.get('tell', '')}"
    if 'freeze' in rule: return f"eaten raw: frozen first, {rule['freeze']}"
    return f"dried: soak {rule['soak_hours']} hours, new water, boil {rule['boil_minutes']} minutes"

def first_part(text, most=700):
    """Whole paragraphs of a long text, as many as fit. Without links and headings."""
    text = re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text); out = ''
    for p in (p.strip() for p in text.split('\n\n')):
        if p.startswith('#') or not p: continue
        if out and len(out) + len(p) > most: break
        out += ('\n\n' if out else '') + p
    return out

class Encyclopedia:
    def __init__(self, k, safety, methods):
        self.k, self.safety, self.methods = k, safety, methods
        self.wild = yaml.safe_load((ROOT/'knowledge/wild-plants.yaml').read_text(encoding='utf-8'))
        self.articles = {m[1]: f.name for f in (ROOT/'catalogue/wild').glob('*.md') if (m := re.search(r'^asked_for: "?(.+?)"?$', f.read_text(encoding='utf-8'), re.M))}
        self._ids = {n: i for i, n in k.names.items()}
        self.in_mix = collections.defaultdict(list)
        for m in k.mixes.values():
            for i in m.items: self.in_mix[i].append(m)

    # links between pages, from a page that is one folder deep
    def ing(self, i): return f'[{self.k.names[i]}](../ingredients/{i}.md)'
    def mix(self, m): return f'[{m.title}](../mixes/{m.id.replace("/", "-")}.md)'
    def recipe(self, r): return f'[{self.k.titles[r]}](../../catalogue/recipes/{r}.md)'

    def look_up(self, name):
        """The page about anything we know, or None. This is what the AI gets to read. Berbere is an ingredient and a mix: then you get both."""
        n = key(name); i = self.k.aliases.get((n, 'en')) or self.k.aliases.get((n, 'nl'))
        pages = [self.ingredient(i)] if i else []
        pages += [self.mix_page(m) for m in self.k.mixes.values() if key(m.title) == n]
        if pages: return '\n\n'.join(pages)
        if n in self.k.cuisines: return self.cuisine_page(n)
        x = self.methods.by_word.get(n)
        return self.method_page(x) if x else None

    def article(self, name): return f'[{name}](../../catalogue/wild/{self.articles[name]})' if name in self.articles else f'*{name}*'

    def cuisines_of(self, i, n=5):
        """Where it is used more than elsewhere: share of the recipes there, against the share in all recipes."""
        mine = self.k.used_in.get(i, set()); overall = len(mine) / len(self.k.recipes); out = []
        for c, rs in self.k.cuisines.items():
            hit = len(mine & rs)
            if hit >= 3 and hit / len(rs) > 1.5 * overall: out.append((hit / len(rs), c, hit, len(rs)))
        return sorted(out, reverse=True)[:n]

    def signature(self, c, group=None, n=12):
        """What a cuisine uses clearly more than the rest."""
        rs = self.k.cuisines[c]; out = []
        for i, mine in self.k.used_in.items():
            hit = len(mine & rs)
            if hit >= 3 and (group is None or self.k.group[i] in group): out.append((hit / len(rs) / (len(mine) / len(self.k.recipes)), i, hit))
        return [x for x in sorted(out, reverse=True) if x[0] > 1.5][:n]

    def groups_of_three(self, recipes, only=None, n=10, at_least=3):
        """Three flavours that return together. Basics such as salt and onion are left out."""
        c = collections.Counter()
        for r in recipes:
            items = sorted(i for i in self.k.recipes.get(r, ()) if i not in self.k.basics and self.k.group[i] in (only or ('spice', 'herb', 'vegetable', 'fruit', 'sauce and condiment', 'nut and seed')))
            c.update(t for t in itertools.combinations(items, 3) if not any(self.k.related(a, b) for a, b in itertools.combinations(t, 2)))
        return [(t, x) for t, x in sorted(c.items(), key=lambda x: (-x[1], x[0])) if x >= at_least][:n]

    def care(self, i):
        """What to watch out for: our safety rules and the allergens, each with its official source"""
        rules = [r for kind in ('cook_through', 'boil_dried', 'raw_fish', 'look_alike', 'needs_heat') for r in self.safety.find(kind, i)]
        return questions.what_is(self.k, self.safety, i)[1:] + [questions.Finding('ok', care_text(r), self.safety.cite(r)) for r in rules]

    def ingredient(self, i):
        k = self.k; out = [f'# {k.names[i]}', '', f'*{self.k.dutch[i]}*, {self.k.group[i]}. ' + ('Family: ' + ' → '.join(k.names[x] for x in k.family(i)) + '.' if len(k.family(i)) > 1 else '')]
        x = k.identity(i)
        if x:
            links = [f'[{n}](https://{lang}.wikipedia.org/wiki/{page(t)})' for n, lang, t in (('Wikipedia', 'en', x.article_en), ('Nederlands', 'nl', x.article_nl)) if t] + [f'[Wikidata {x.wikidata}](https://www.wikidata.org/wiki/{x.wikidata})']
            out += ['', '## What it is', '', ((x.description[0].upper() + x.description[1:] + '. ') if x.description else '') + (f'Latin: *{x.latin}*. ' if x.latin else '') + ' · '.join(links)]
        w = k.portions(i)
        if w: out += ['', '## What it weighs', '', '; '.join(f'{u}: about {g:g} g ([{k.sources[s][0]}](../../data/sources/{s}/source.yaml), "{food}")' for u, g, food, s in w) + '.']
        d = k.diet(i)
        if d: out += ['', '## Diet', '', ', '.join(f'{n}: {a}' for n, a in sorted(d.items())) + '. Source: [Open Food Facts](../../data/sources/open-food-facts/source.yaml), made by volunteers.']
        care = self.care(i)
        if i in self.wild:
            w = self.wild[i]; out += ['', '## In the wild', '', f"{self.article(w['article'])}{', a common garden weed' if w['weed'] else ''}. Usually eaten: {w['part']}. *(draft)*", '', '**Only eat it when you are completely sure which plant it is.** See [picking wild plants](../wild/README.md).']
        if care: out += ['', '## Safety', '', *(f'- {f.text}' + ''.join(f' ([{s.split(": ")[1].split(",")[0]}]({s.rsplit(": ", 1)[1]}))' for s in f.because if s.startswith('source: ')) for f in care)]
        t = k.tastes(i)
        if t:
            by = collections.defaultdict(dict)
            for x in t: by[x.state].setdefault(x.sense, x.score)
            senses = ('sweet', 'sour', 'bitter', 'umami', 'salt', 'fat')
            out += ['', '## Taste', '', table(('How', *senses), [(s, *(f'{v[x]:.0f}' if x in v else '' for x in senses)) for s, v in by.items()]), '', '0 to 100, by a trained Dutch panel ([Dutch taste database](../../data/sources/dutch-taste-database/source.yaml)). Empty = not tested.']
        good = questions.goes_with(k, i, 12) if i in k.used_in else []
        if good: out += ['', '## Goes with', '', *(f'- **{self.ing(self.by_name(f.text))}**: ' + '; '.join(f.because) for f in good)]
        trio = [(t, n) for t, n in self.groups_of_three(k.used_in.get(i, ()), n=40) if i in t][:6]
        if trio: out += ['', '## In threes', '', *(f"- {' + '.join(self.ing(x) for x in t)}: {n} recipes" for t, n in trio)]
        m = self.in_mix.get(i)
        if m: out += ['', '## In spice mixes and flavour bases', '', ', '.join(self.mix(x) for x in sorted(m, key=lambda x: x.title)[:40])]
        guides = k.guides(i)
        for topic, title in (('choose-and-keep', 'Choosing and keeping'), ('season', 'Season')):
            if topic in guides: out += ['', f'## {title}', '', first_part(guides[topic][0]), '', f'From the [Wikibooks Cookbook]({guides[topic][1]}), CC BY-SA 4.0.']
        swaps = k.swaps(i)
        if swaps: out += ['', '## Instead of it', '', *(f'- **{self.ing(x)}**: "{text}" ([Wikibooks]({url}))' for x, text, url in swaps)]
        c = self.cuisines_of(i)
        if c: out += ['', '## Cuisines that use it most', '', *(f'- [{x}](../cuisines/{x}.md): in {hit} of {all_} recipes' for _, x, hit, all_ in c)]
        out += ['', '## Nutrition per 100 g', '']
        n = k.nutrition(i)
        if n: out += [f'{n.food} ({n.state}; {n.note}).', '', table(('What', 'Amount'), [(n.values[x][0], amount(n.values[x])) for x in SHOW if x in n.values and not (x == 'sodium' and 'salt' in n.values) and not (x == 'alpha-tocopherol' and 'vitamin-e' in n.values)]), '', f'Source: [{k.sources[n.source][0]}](../../data/sources/{n.source}/source.yaml), food {n.code.split(":")[-1]}. A nutrient that is not listed is not known.']
        else: out += ['Not known: no clear match in our nutrition tables.']
        foot = k.footprints(i)
        if foot: out += ['', '## Footprint', '', *(f"- {f['co2']:.1f} kg CO2 equivalents per kilo, up to the {f['stage']}: [{k.sources[f['source_id']][0]}](../../data/sources/{f['source_id']}/source.yaml), \"{f['name_en']}\"" for f in foot), '', 'Averages with wide margins. RIVM asks not to use them to compare one food with another.']
        ids = k.elsewhere(i)
        if ids: out += ['', '## The same in other databases', '', ' · '.join(f'[{n} {v}]({u.replace(" ", "%20")})' for n, v, u in ids)]
        rs = sorted(k.used_in.get(i, ()), key=lambda r: (len(k.recipes[r]), r))[:8]
        if rs: out += ['', f'## Recipes ({len(k.used_in[i])})', '', *(f'- {self.recipe(r)}' for r in rs)]
        return '\n'.join(out)
    def by_name(self, name): return self._ids[name]

    def like(self, m, n=5):
        """The mixes that share most ingredients: shared / all."""
        a = set(m.items); got = [(len(a & set(o.items)) / len(a | set(o.items)), o.title, o) for o in self.k.mixes.values() if o.id != m.id and len(a & set(o.items)) >= 2]
        return [(s, o) for s, _, o in sorted(got, key=lambda x: (-x[0], x[1]))[:n]]
    def mix_page(self, m):
        out = [f'# {m.title}', '']
        if any(m.items.values()): out += [table(('Ingredient', 'Share'), [(self.ing(i), '?' if s is None else f'{s:.0%}') for i, s in sorted(m.items.items(), key=lambda x: -(x[1] or 0))]), '', 'Share of the spoons or grams in the recipe, not of the flavour.']
        else: out += [('Named in the article, without amounts: ' if m.kind == 'article' else 'Without amounts we can compare: ') + ', '.join(self.ing(i) for i in m.items) + '.']
        out += ['', f'Source: [{m.title}](../../{m.file}).' + (' A script picked the names from the text, so read the article for the details and variants.' if m.kind == 'article' else '')]
        like = self.like(m)
        if like: out += ['', '## Looks like', '', *(f'- {self.mix(o)}: shares {", ".join(self.k.names[i] for i in m.items if i in o.items)}' for _, o in like)]
        return '\n'.join(out)

    def cuisine_page(self, c):
        k = self.k; rs = k.cuisines[c]; out = [f'# {c.title()} cuisine', '', f'Counted in our own {len(rs)} open recipes, so this shows what those cooks do, not a whole country. Background: [article](../../catalogue/cuisines/{c}.md).']
        for title, group in (('Spices and herbs', AROMA), ('Other ingredients', {g for g in k.group.values() if g not in AROMA})):
            s = self.signature(c, group)
            if s: out += ['', f'## {title} that stand out', '', *(f'- {self.ing(i)}: in {n} recipes, ' + ('and in no other cuisine we have' if n == len(k.used_in[i]) else f'{x:.1f} times as often as in all recipes') for x, i, n in s)]
        t = self.groups_of_three(rs)
        if t: out += ['', '## Flavours that return in threes', '', *(f"- {' + '.join(self.ing(x) for x in y)}: {n} recipes" for y, n in t)]
        m = collections.Counter(x for r in rs for x in k.recipe_methods.get(r, ()) if self.methods.heat(x) != 'none'); allm = collections.Counter(x for r in k.recipes for x in k.recipe_methods.get(r, ()))
        out += ['', '## Methods', '', *(f'- [{x}](../methods/{x}.md): {n / len(rs):.0%} of the recipes ({allm[x] / len(k.recipes):.0%} overall)' for x, n in sorted(m.items(), key=lambda x: (-x[1], x[0]))[:6])]
        return '\n'.join(out)

    def method_page(self, x):
        k = self.k; rs = {r for r in k.recipes if x in k.recipe_methods.get(r, ())}; m = self.methods.all[x]
        out = [f'# {x}', '', {'dry': 'Dry heat: pan, oven, grill or hot fat. It can brown food.', 'wet': 'Wet heat: water or steam. Not hotter than about 100 °C, so nothing browns.', 'none': 'No heat.'}[m['heat']], '', f"Words we look for: {', '.join(m['words'])}. Named in {len(rs)} of {len(k.recipes)} recipes."]
        if rs:
            got = sorted(((len(k.used_in[i] & rs) / len(k.used_in[i]) / (len(rs) / len(k.recipes)), i) for i in k.used_in if len(k.used_in[i]) >= 15), reverse=True)[:15]
            out += ['', '## Ingredients that get this most', '', ', '.join(f'{self.ing(i)} ({len(k.used_in[i] & rs)} of {len(k.used_in[i])})' for v, i in got if v > 1.1)]
            c = sorted(((len(rs & r) / len(r), n) for n, r in k.cuisines.items()), reverse=True)[:5]
            out += ['', '## Cuisines that do it most', '', ', '.join(f'[{n}](../cuisines/{n}.md) ({s:.0%})' for s, n in c)]
        articles = [f for f in sorted((ROOT/'catalogue/techniques').glob('*.md')) if re.match(rf'({"|".join(re.escape(w[:-1] if w.endswith("e") else w) for w in m["words"])})\w*(?:-|$)', f.stem)]
        if articles: out += ['', '## Read more', '', *(f'- [{f.stem.replace("-", " ")}](../../catalogue/techniques/{f.name})' for f in articles)]
        return '\n'.join(out)

    def mixes_index(self):
        together = collections.Counter(p for m in self.k.mixes.values() for p in itertools.combinations(sorted(i for i in m.items if self.k.group[i] in AROMA and i not in self.k.basics), 2) if not self.k.related(*p))
        single = collections.Counter(i for m in self.k.mixes.values() for i in m.items if self.k.group[i] in AROMA and i not in self.k.basics)
        rows = [(self.mix(m).replace('../mixes/', ''), 'with amounts' if any(m.items.values()) else 'names', ', '.join(self.k.names[i] for i in list(m.items)[:9]) + (' ...' if len(m.items) > 9 else '')) for m in sorted(self.k.mixes.values(), key=lambda m: m.title.lower())]
        return '\n'.join([f'# Spice mixes, marinades and flavour bases ({len(rows)})', '', '## What returns most', '', 'Spices and herbs: ' + ', '.join(f'{self.ing(i)} ({n})' for i, n in sorted(single.items(), key=lambda x: (-x[1], x[0]))[:20]) + '.', '',
                          'Salt and black pepper are in most of them and are left out here. Pairs that sit together in the most mixes:', '', *(f'- {self.ing(a)} + {self.ing(b)}: {n} mixes' for (a, b), n in sorted(together.items(), key=lambda x: (-x[1], x[0]))[:25]), '', '## All of them', '', table(('Mix', 'Kind', 'In it'), rows)])
