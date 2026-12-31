"""The encyclopedia: pages built from the data, for people and for the AI. No sentence here is made up; every number names its source."""
import collections, itertools, math, re
from pathlib import Path
import yaml
from . import ingredient_page, questions
from .ingredient_page import table
from .matching import key

ROOT = Path(__file__).resolve().parent.parent
AROMA = ('spice', 'herb', 'wild plant')
HEAT = {'dry': 'Dry heat: pan, oven, grill or hot fat. It can brown food.', 'wet': 'Wet heat: water or steam. Not hotter than about 100 °C, so nothing browns.', 'none': 'No heat.'}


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
    def recipe(self, r): return f'[{self.k.titles[r]}](../../catalogue/{"" if r.startswith(("own/", "public-domain/", "boston/")) else "recipes/"}{r}.md)'

    def look_up(self, name):
        """The page about anything we know, or None. This is what the AI gets to read. Berbere is an ingredient and a mix: then you get both."""
        n = key(name); i = self.k.aliases.get((n, 'en')) or self.k.aliases.get((n, 'nl'))
        pages = [self.ingredient(i)] if i else []
        pages += [self.mix_page(m) for m in self.k.mixes.values() if key(m.title) == n]
        if pages: return '\n\n'.join(pages)
        if n in self.k.cuisines: return self.cuisine_page(n)
        if n in self.k.world: return self.world_page(n)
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
        return questions.what_is(self.k, self.safety, i)[1:] + [questions.Finding('ok', text[0].upper() + text[1:], cited) for text, cited in self.safety.advice(i, heat=False)]

    def ingredient(self, i): return ingredient_page.page(self, i)
    def by_name(self, name): return self._ids[name]

    def like(self, m, n=5):
        """The mixes that share most ingredients: shared / all."""
        plain = {i for i in self.k.names if i in self.k.basics or self.k.group[i] == 'oil and fat'}       # salt and oil are in everything
        inside = lambda x: set(x.items) - plain
        a, got = inside(m), []
        for o in self.k.mixes.values():
            if o.id != m.id and len(both := a & inside(o)) >= 2:
                got.append((len(both) / len(a | inside(o)), o.title, o))
        return [(s, o) for s, _, o in sorted(got, key=lambda x: (-x[0], x[1]))[:n]]

    def as_ingredient(self, m):
        """Garam masala is a mix, and also something you buy: the ingredient with this name, or None"""
        name = key(re.sub(r'(?i)^homemade |\s*\(.*|\s+I+$', '', m.title))
        return self.k.aliases.get((name, 'en')) or self.k.aliases.get((name, 'nl'))

    def mixes_named(self, i):
        return [m for m in self.k.mixes.values() if self.as_ingredient(m) == i]

    def mix_page(self, m):
        out = [f'# {m.title}', '']
        if any(m.items.values()): out += [table(('Ingredient', 'Share'), [(self.ing(i), '?' if s is None else f'{s:.0%}') for i, s in sorted(m.items.items(), key=lambda x: -(x[1] or 0))]), '', 'Share of the spoons or grams in the recipe, not of the flavour.']
        else: out += [('Named in the article, without amounts: ' if m.kind == 'article' else 'Without amounts we can compare: ') + ', '.join(self.ing(i) for i in m.items) + '.']
        out += ['', f'Source: [{m.title}](../../{m.file}).' + (' A script picked the names from the text, so read the article for the details and variants.' if m.kind == 'article' else '')]
        like = self.like(m)
        if like: out += ['', '## Looks like', '', *(f'- {self.mix(o)}: shares {", ".join(self.k.names[i] for i in m.items if i in o.items)}' for _, o in like)]
        return '\n'.join(out)

    def known_for(self, c, n=8):
        """[(ingredient, how often its article names it, in how many of all articles)]: often in this article and seldom in the others comes first"""
        special = lambda x: x[1] * math.log(len(self.k.world) / x[2])
        some = [x for x in self.k.cuisine_words.get(c, ()) if x[0] not in self.k.basics]
        often = [x for x in some if x[1] >= 2]
        return sorted(often if len(often) >= 4 else some, key=lambda x: (-special(x), x[0]))[:n]

    def world_page(self, c):
        """A cuisine we have an article about, and too few recipes to count"""
        title, file, _ = self.k.world[c]
        out = [f'# {title}', '', f'Counted in [the article]({"../../" + file}), next to those about {len(self.k.world) - 1} other cuisines. It says what the article writes about, not what people eat most.', '']
        return '\n'.join(out + [f'- {self.ing(i)}: named {times} time{"s" if times > 1 else ""}, and in {articles - 1} other articles' for i, times, articles in self.known_for(c, 12)])

    def dishes_like(self, c, n=6):
        """Our dishes that use at least three things this cuisine is known for, two of them seldom named elsewhere: [(recipe, [ingredients])]. The dish itself can be from anywhere."""
        known = [i for i, _, _ in self.known_for(c, 12)]
        own = {i for i, _, articles in self.known_for(c, 12) if articles < len(self.k.world) / 4}      # cheese and wine are from everywhere
        got = {r: [i for i in known if any(i in self.k.family(x) for x in items)] for r, items in self.k.recipes.items()}
        return sorted(((r, some) for r, some in got.items() if len(some) >= 3 and len(own & set(some)) >= 2 and set(known[:4]) & set(some)), key=lambda x: (-len(x[1]), len(self.k.recipes[x[0]]), x[0]))[:n]

    def cuisine_page(self, c):
        """What we counted in the recipes of one cuisine"""
        k, here = self.k, self.k.cuisines[c]
        out = [f'# {c.title()} cuisine', '', f'Counted in our own {len(here)} open recipes, so this shows what those cooks do, not a whole country. Background: [article](../../catalogue/cuisines/{c}.md).']
        others = {g for g in k.group.values() if g not in AROMA}
        for title, group in (('Spices and herbs', AROMA), ('Other ingredients', others)):
            if some := self.signature(c, group):
                out += ['', f'## {title} that stand out', '']
                for times, i, n in some:
                    out.append(f'- {self.ing(i)}: in {n} recipes, ' + ('and in no other cuisine we have' if n == len(k.used_in[i]) else (f'{times:.0f} times' if times >= 3 else f'{times:.1f} times') + ' as often as in all recipes'))
        if threes := self.groups_of_three(here):
            out += ['', '## Flavours that return in threes', '', *(f"- {' + '.join(self.ing(x) for x in three)}: {n} recipes" for three, n in threes)]
        heated = self.count_methods(here, only_heat=True)
        anywhere = self.count_methods(k.recipes)
        most = sorted(heated.items(), key=lambda x: (-x[1], x[0]))[:6]
        out += ['', '## Methods', '', *(f'- [{x}](../methods/{x}.md): {n / len(here):.0%} of the recipes ({anywhere[x] / len(k.recipes):.0%} overall)' for x, n in most)]
        return '\n'.join(out)

    def count_methods(self, recipes, only_heat=False):
        """{method: in how many of these recipes}"""
        return collections.Counter(x for r in recipes for x in self.k.recipe_methods.get(r, ()) if not only_heat or self.methods.heat(x) != 'none')

    def method_page(self, x):
        """What we counted about one method, such as frying"""
        k, method = self.k, self.methods.all[x]
        rs = {r for r in k.recipes if x in k.recipe_methods.get(r, ())}
        out = [f'# {x}', '', HEAT[method['heat']], '', f"Words we look for: {', '.join(method['words'])}. Named in {len(rs)} of {len(k.recipes)} recipes."]
        if rs:
            overall = len(rs) / len(k.recipes)
            often = sorted(((len(mine & rs) / len(mine) / overall, i) for i, mine in k.used_in.items() if len(mine) >= 15 and len(mine & rs) >= 5), reverse=True)[:15]
            out += ['', '## Ingredients that get this most', '', ', '.join(f'{self.ing(i)} ({len(k.used_in[i] & rs)} of {len(k.used_in[i])})' for times, i in often if times > 1.1)]
            where = sorted(((len(rs & r) / len(r), n) for n, r in k.cuisines.items()), reverse=True)[:5]
            out += ['', '## Cuisines that do it most', '', ', '.join(f'[{n}](../cuisines/{n}.md) ({share:.0%})' for share, n in where)]
        stems = '|'.join(re.escape(w.removesuffix('e')) for w in method['words'])                  # bake -> bak(ing)
        articles = [f for f in sorted((ROOT/'catalogue/techniques').glob('*.md')) if re.match(rf'({stems})\w*(?:-|$)', f.stem)]
        if articles:
            out += ['', '## Read more', '', *(f'- [{f.stem.replace("-", " ")}](../../catalogue/techniques/{f.name})' for f in articles)]
        return '\n'.join(out)

    def mix_pairs(self, n):
        """[((a, b), in how many mixes)]: spices and herbs that sit together most"""
        aroma = lambda m: sorted(i for i in m.items if self.k.group[i] in AROMA and i not in self.k.basics)
        pairs = collections.Counter(p for m in self.k.mixes.values() for p in itertools.combinations(aroma(m), 2) if not self.k.related(*p))
        return sorted(pairs.items(), key=lambda x: (-x[1], x[0]))[:n]

    def mixes_index(self):
        """The list of all mixes, with the spices and the pairs that return most"""
        k, mixes = self.k, sorted(self.k.mixes.values(), key=lambda m: m.title.lower())
        aroma = lambda m: [i for i in m.items if k.group[i] in AROMA and i not in k.basics]
        single = collections.Counter(i for m in mixes for i in aroma(m))
        pairs = collections.Counter(p for m in mixes for p in itertools.combinations(sorted(aroma(m)), 2) if not k.related(*p))
        most = lambda counted, n: sorted(counted.items(), key=lambda x: (-x[1], x[0]))[:n]
        rows = []
        for m in mixes:
            inside = ', '.join(k.names[i] for i in list(m.items)[:9]) + (' ...' if len(m.items) > 9 else '')
            rows.append((self.mix(m).replace('../mixes/', ''), 'with amounts' if any(m.items.values()) else 'names', inside))
        return '\n'.join([
            f'# Spice mixes, marinades and flavour bases ({len(rows)})', '', '## What returns most', '',
            'Spices and herbs: ' + ', '.join(f'{self.ing(i)} ({n})' for i, n in most(single, 20)) + '.', '',
            'Salt and black pepper are in most of them and are left out here. Pairs that sit together in the most mixes:', '',
            *(f'- {self.ing(a)} + {self.ing(b)}: {n} mixes' for (a, b), n in most(pairs, 25)), '',
            '## All of them', '', table(('Mix', 'Kind', 'In it'), rows)])
