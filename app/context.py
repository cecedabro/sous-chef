"""What every page needs: the knowledge, your kitchen, and the way to show a page."""
import collections
import re
from pathlib import Path
from urllib.parse import quote

from fastapi import HTTPException, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from markdown_it import MarkdownIt
from markupsafe import Markup

from engine import recipe as recipes
from engine.encyclopedia import Encyclopedia
from engine.knowledge import Knowledge
from engine.methods import Methods
from engine.safety import Safety
from engine.scale import nice
from engine.units import metric
from .door import host
from .logic.filters import Filters
from .logic.find import FREE, Finder
from .logic.helper import config
from .logic.accounts import Accounts, Person
from .logic.kitchen import PRIVATE
from .logic.kitchens import Kitchens, Mine, asking
from .logic.passkeys import domain_of
from .links import links
from .judge import Judge
from .logic.tonight import Tonight
from .pictures import Pictures
from engine.words import Words

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FACES = ('meat', 'fish', 'vegetable', 'fruit', 'plant protein and pulse', 'dairy and egg', 'grain, pasta and bread', 'nut and seed', 'herb', 'wild plant')    # what a dish looks like, in this order


def above(path, query=''):
    """The main page above this one, for the back button. '' on a main page itself: the five parts and Me"""
    if path == '/learn':
        return '/learn' if {'q', 'kind', 'group'} & set(re.findall(r'(\w+)=[^&]', query)) else ''
    if path.startswith('/judge'):                                                                             # /judge/x/all -> /judge/x -> /judge -> Me
        return path.rpartition('/')[0] or '/me'
    if path in ('/', '/cook', '/shopping', '/week', '/me'):
        return ''
    return '/cook' if path.startswith(('/recipe', '/exact', '/idea', '/surprise', '/saved')) else '/learn' if path.startswith(('/learn', '/read', '/sources')) else '/me' if path == '/elements' else '/'


def cite(reasons):
    """The reasons as short text; a long source becomes a link with its name"""
    out = Markup('')
    for n, reason in enumerate(reasons):
        m = re.match(r'source: (.+?)(?: \((?:.*?)\))?: (https?://\S+)$', reason)
        link = Markup('<a href="{}" target="_blank" rel="noreferrer noopener">{}</a>').format(m[2], m[1].split(' (')[0]) if m else reason
        out += (Markup('; ') if n else Markup('')) + link
    return out


def plain(reason):
    """'18 of our 134 recipes with lemon have it, 14.1 times as often as by chance' -> without the statistics. Those are in the sources."""
    m = re.match(r'(\d+) of our (\d+) recipes', reason)
    if m:
        return f'together in {m[1]} of {m[2]} recipes'
    text = re.sub(r' \(catalogue/\S+\)|, by chance [\d.]+|, more than usual', '', reason)
    text = re.sub(r'FlavorGraph link [\d.]+, strong from [\d.]+', 'often together in a collection of a million recipes', text)
    text = text.replace(', and no link in FlavorGraph', '').replace('. New for our data; someone may well have made it', '. Somebody may well have made it')
    return 'often together in other recipe collections' if 'FlavorGraph' in text else text


def number(x):
    """12.4 -> 12, 1.24 -> 1.2, 0.0312 -> 0.03: enough to read, not more exact than it is"""
    return f'{x:,.0f}' if abs(x) >= 10 else f'{x:.1f}'.removesuffix('.0') if abs(x) >= 1 else f'{x:.2g}'


def spoons(x):
    """4.1 -> 4, 0.6 -> ½, 0.05 -> a pinch"""
    return 'a pinch' if x < .125 else nice(round(x * 4) / 4 or .125) if x < 3 else f'{x:.0f}'


def ago(days):
    """0 -> today, 9 -> 9 days ago, 33 -> 4 weeks ago"""
    return {0: 'today', 1: 'yesterday'}.get(days) or f'{span(days)} ago'


def span(days):
    """How long, short enough for a picture: 1 day, 12 days, 3 weeks, 5 months, 2 years"""
    for size, name in ((365, 'year'), (61, 'month'), (21, 'week')):
        if days >= size:
            n = days // {'month': 30}.get(name, 7 if name == 'week' else size)
            return f'{n} {name}{"s" * (n != 1)}'
    return f'{days} day{"s" * (days != 1)}'


class Context:
    def __init__(self, kitchen=None, send=None, private=None):
        """kitchen: one kitchen for everybody and no accounts, for the tests. private: another folder for the accounts and the kitchens"""
        self.k = Knowledge()
        self.methods = Methods()
        self.safety = Safety(self.k)
        self.finder = Finder(self.k, self.safety)
        self.filters = Filters(self.finder)
        self.only = kitchen
        self.accounts, self.kitchens = (None, None) if kitchen else (Accounts(private), Kitchens(private))
        self.kitchen = Mine()                                              # always the kitchen of who is asking, see app/door.py
        self.book = Encyclopedia(self.k, self.safety, self.methods)
        self.pictures = Pictures()
        self.judge = Judge(private or (None if kitchen else PRIVATE))      # pictures that wait for the owner
        self.words = Words(self.k)                                         # reads what somebody types
        self.send = send                                                   # only for the tests: a pretend AI
        self.mixes = {m.id.replace('/', '-'): m for m in self.k.mixes.values()}
        self.exact = {f.stem: recipes.load(f.stem, self.k.names, self.methods) for f in sorted(recipes.FOLDER.glob('*.yaml'))}
        self.all_allergens = sorted({a for i in self.k.names for a, _ in self.k.allergens(i)})
        self.cuisines_of = collections.defaultdict(list)                   # recipe -> its cuisines
        for c, found in self.k.every_cuisine.items():
            for r in found:
                self.cuisines_of[r].append(c)
        self.tonight = Tonight(self.k, self.finder, self.cuisines_of)
        self._markdown = MarkdownIt('commonmark', {'html': False}).enable('table')
        self._pages = Jinja2Templates(HERE/'templates')
        self._pages.env.trim_blocks = self._pages.env.lstrip_blocks = True
        self._pages.env.filters.update(cite=cite, plain=plain, number=number, metric=metric, markdown=self.markdown, spoons=spoons, ago=ago, span=span, name_of=lambda i: self.k.names[i])
        self._pages.env.tests['in_kitchen'] = lambda i, home: i in FREE or bool(self.finder.at_home((i,), home))
        self._faces = {}

    @property
    def version(self):
        """Changes when the stylesheet or the script changes, so a browser may keep them for good"""
        return '-'.join(f'{(HERE/"static"/f).stat().st_mtime_ns:x}' for f in ('app.css', 'app.js'))

    def for_a_jar(self, mix):
        """Only dry things? Fresh garlic, oil and sauces do not keep, and garlic in oil can be dangerous (safety/rules.yaml)"""
        return all(self.k.group[i] in ('spice', 'herb', 'baking and sweet', 'nut and seed') and i != 'honey' and 'syrup' not in i for i in mix.items)

    def may_show(self, recipe):
        """Nothing in it that you must not have"""
        avoid = self.finder.avoid(self.kitchen)
        return not self.finder.allergens(recipe, self.mine) and not any(avoid(o) for l in self.finder.lines[recipe] for o in l.options)

    @property
    def me(self) -> Person:
        """Who is asking"""
        return asking()

    def account(self):
        """What Me shows of your account, your passkeys, and for the owner the invites and members. None for a guest"""
        return self.accounts.account(self.me) if self.accounts else None

    @property
    def mine(self):
        """The allergens you must not have"""
        return self.kitchen.get('allergies', [])

    def markdown(self, text, folder=None):
        html = self._markdown.render(text)
        return Markup(links(html, folder) if folder else links(html))

    def show(self, request: Request, template, status=200, /, **more):
        """A page. `said` and `undo` are what the last button did."""
        return self._pages.TemplateResponse(request, template + '.html', dict(
            k=self.k, names=self.k.names, me=self.me, passkeys=domain_of(host(request)), here=request.scope['path'], up=above(request.scope['path'], request.scope['query_string'].decode('latin-1')), version=self.version,
            picture=self.pictures.url, painting=self.pictures.dish, faces=self.faces,
            undo=request.query_params.get('undo'), said=request.query_params.get('said', '')[:300], again=request.query_params.get('again', '')[:200],
            to_buy=len({x['ingredient'] or x['text'] for x in self.kitchen.shopping()}), ai=self.me.owner and (config() is not None or self.send is not None), **more), status_code=status)

    @staticmethod
    def go(to, said='', undo=None, again=''):
        """Back to a page of this app, never to another website, with a line about what happened. again: words to put back in the box"""
        to = to if re.match(r'/(?![/\\])', to) else '/'
        path, _, tail = to.partition('?')
        query = [x for x in tail.split('&') if x and not x.startswith(('said=', 'undo=', 'again='))]
        if said:
            query.append(f'said={quote(said)}')
        if again:
            query.append(f'again={quote(again)}')
        if undo:
            query.append(f'undo={undo}')
        return RedirectResponse(path + ('?' + '&'.join(query) if query else ''), 303)

    def known(self, ingredient):
        if ingredient not in self.k.names:
            raise HTTPException(404)
        return ingredient

    def by_name(self, name):
        """'3 uien' or 'onion' -> onion. None when we do not know it."""
        return self.words.find(name)

    def unknown(self, names):
        """What to say about words we do not know, with a guess where there is one"""
        if not names:
            return ''
        guess = [f'{n[:40]} (do you mean {g}?)' if (g := self.words.guess(n)) else n[:40] for n in names[:5]]
        return f"I do not know: {', '.join(guess)}. Try another word."

    def going(self):
        """The dishes you are cooking now, for the line "go on with"""
        return [x for x in self.kitchen.going() if x['recipe'] in self.finder.info][:2]

    def soon(self):
        """What must be used within three days. Not what is past its date"""
        today = self.kitchen.today()
        return {i for i, x in self.kitchen.stock().items() if x.days(today) is not None and 0 <= x.days(today) <= 3}

    def faces(self, recipe, n=3):
        """The ingredients that show what a dish is, for the picture on its card: the salmon and the leek, not the salt"""
        if recipe not in self._faces:
            lines = [l.options[0] for l in self.finder.lines[recipe] if l.sure and l.options]
            title = set(self.finder.named(self.finder.info[recipe]['title']))
            group = self.k.group
            rank = lambda i: (i not in title, i in self.k.basics, FACES.index(group[i]) if group[i] in FACES else 99, lines.index(i))
            seen, best = set(), []
            for i in sorted(dict.fromkeys(lines), key=rank):                                          # lemon juice and lemon zest are one lemon
                thing = (self.k.made_from.get(i) or [i])[0]
                if thing not in seen:
                    seen.add(thing)
                    best.append(i)
            self._faces[recipe] = best[:4]
        return self._faces[recipe][:n]
