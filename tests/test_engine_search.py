"""The search box of Cook against the list in searches.txt: what somebody types, and what must be in the first five.

    .venv/bin/python -m tests.test_engine_search        how many are right now, and which are not
"""
import re
import unittest
from html import unescape
from pathlib import Path

from app.logic.find import Finder
from app.logic.kitchen import Kitchen
from app.logic.search import Search as Reader
from app.web import create
from engine import dutch
from engine.answer import YES
from engine.knowledge import Knowledge
from fastapi.testclient import TestClient

LIST = Path(__file__).with_name('searches.txt')
GOOD = {'all': .97, 'typed with a mistake, English': .9, 'typed with a mistake, Dutch': .9, 'dishes by their Dutch name': .9, 'food in the kitchen, as it works now': 1,
        'a mistake in what must not be in it: say it, never guess': 1}      # the least that must be right, and per part of the list


def cases():
    part = ''
    for line in LIST.read_text(encoding='utf-8').splitlines():
        if line.startswith('## '):
            part = line[3:].strip()
        elif '|' in line and not line.startswith('#'):
            typed, checks = line.split('|', 1)
            yield part, typed.strip(), [c.strip() for c in checks.split(' & ')]


class Page:
    def __init__(self):
        self.finder = Finder(Knowledge())
        self.web = TestClient(create(Kitchen(':memory:')), base_url='http://localhost', headers={'origin': 'http://localhost'})
        self.cuisines = self.finder.k.every_cuisine

    def get(self, typed):
        """-> (the first five dishes, the words of the page)"""
        page = self.web.get('/cook', params={'q': typed}).text
        return re.findall(r'class="dish" data-key="([^"]+)"', page)[:5], unescape(page)

    def holds(self, check, five, page):
        f, kind, x = self.finder, check[0], check[1:]
        titles = [f.info[r]['title'] for r in five]
        if check == 'none':
            return not five
        if kind == '~':
            return any(re.search(x, t, re.I) for t in titles)
        if kind == '"':
            return check[1:-1] in page
        if kind == '=':
            return bool(five) and all(re.search(x, t, re.I) for t in titles)
        if kind in '+-':
            found = [f.contains(r, x) for r in five]
            return bool(five) and (all(found) if kind == '+' else not any(found))
        name, x = check.split(':')
        is_ = {'c': lambda r: r in self.cuisines.get(x, ()), 't': lambda r: f.minutes[r] and f.minutes[r] <= int(x),
               'm': lambda r: f.meal[r] == x, 'd': lambda r: f.suits(r, x).says == YES}[name]
        return bool(five) and all(map(is_, five))

    def score(self):
        """-> {part: [(typed, right?, the titles that came)]}"""
        out = {}
        for part, typed, checks in cases():
            five, page = self.get(typed)
            out.setdefault(part, []).append((typed, all(self.holds(c, five, page) for c in checks), [self.finder.info[r]['title'] for r in five]))
        return out


def share(rows):
    return sum(right for _, right, _ in rows) / len(rows)


class Search(unittest.TestCase):
    def test_the_list(self):
        out = Page().score()
        out['all'] = [row for rows in out.values() for row in rows]
        for part, least in GOOD.items():
            with self.subTest(part):
                self.assertGreaterEqual(share(out[part]), least, [typed for typed, right, _ in out[part] if not right])

    def test_what_the_page_says(self):
        page = Page()
        self.assertIn('Showing "tiramisu" for "tiramasu"', page.get('tiramasu')[1])
        self.assertEqual(page.get('curry zondr pinda')[0], [])                  # never dishes with what may be the thing to leave out
        self.assertIn('curry%20zonder%20pinda', page.get('curry zondr pinda')[1])
        self.assertIn('tiramasu', page.web.get('/cook', params={'q': 'tiramasu', 'exact': '1'}).text)

    def test_the_list_of_sources(self):
        finder = Finder(Knowledge())
        some = {'dishes': [{'id': 'x', 'names': ['beef burgundy'], 'titles': ['boeuf bourguignon'], 'not': ['julia']}],
                'words': [{'names': ['doordeweeks'], 'is': {'minutes': 30}}, {'names': ['zondagse hap'], 'titles': ['lasagne']}, {'names': ['zuiders'], 'is': {'cuisine': ['italian', 'greek', 'atlantis']}}, {'names': ['raar'], 'is': {'effort': 'impossible'}}]}
        search = Reader(finder, some)
        asked = search.read('beef burgundy')
        titles = [h.title for h in finder.find({}, want=asked.want, text=' '.join(asked.words), names=asked.names, named_only=asked.only, limit=None)]
        self.assertEqual(set(titles), {'Boeuf Bourguignon'})
        self.assertEqual(search.read('doordeweeks pasta').tag('minutes'), 30)
        self.assertTrue(search.read('zondagse hap').only)
        self.assertEqual(search.read('zuiders').tag('cuisine'), ('italian', 'greek'))       # also more than one, and what we do not have is left out
        self.assertIsNone(search.read('raar').tag('effort'))

    def test_what_must_not_be_in_it_is_never_silently_ignored(self):
        """Every word that can be left out, in every way of saying it, with one typing error in the word or in the way of saying it"""
        finder = Finder(Knowledge())
        search = Reader(finder)

        def mistakes(w):
            some = [w[:i] + w[i + 1:] for i in range(len(w))] + [w[:i] + w[i + 1] + w[i] + w[i + 2:] for i in range(len(w) - 1)] + [w[:i] + w[i] + w[i:] for i in range(len(w))]
            return sorted({x for x in some if len(x) > 1 and x != w})
        ways = (('{} free cookies', 'free'), ('{}-free cookies', 'free'), ('{} vrij brood', 'vrij'), ('{}vrij brood', 'vrij'), ('{}vrije koekjes', 'vrije'), ('curry zonder {}', 'zonder'), ('curry without {}', 'without'),
                ('curry geen {}', 'geen'), ('curry free of {}', 'free'), ('allergic to {}', 'allergic'), ('allergisch voor {}', 'allergisch'), ('curry -{}', ''))
        silent = []
        for word, allergen in dutch.WORDS['leave out'].items():
            for way, mark in ways:
                template = way.replace(mark, '<>', 1) if mark else way
                put = lambda w, m: template.replace('<>', m).format(w)
                typed = [(put(word, mark), True), *((put(x, mark), False) for x in mistakes(word)), *((put(word, x), True) for x in (mistakes(mark) if mark else ()))]
                for text, word_is_right in typed:
                    a = search.read(text)
                    there = a.allergens + tuple(x for i in a.out for x in finder.allergens_in[i])
                    good = a.stop or bool(a.unknown) or (allergen in there if word_is_right else bool(a.out or a.allergens))
                    if not good:
                        silent.append(text)
        self.assertEqual(silent[:30], [], f'{len(silent)} times silent')

    def test_the_cases_of_the_main_chat(self):
        page = Page()
        for typed, meant in (('penut free cookies', 'peanut free cookies'), ('glutenvrj brood', 'glutenvrij brood'), ('notenvrje koekjes', 'notenvrij'), ('pinda vrye curry', ''), ('nut fre cake', ''), ('free of penut curry', ''),
                             ('geeen pinda curry', ''), ('wihtout pinda curry', '')):
            five, text = page.get(typed)
            self.assertEqual(five, [], typed)
            self.assertIn('we show no dishes', text, typed)
            self.assertIn(meant.replace(' ', '%20'), text, typed)
        for typed in ('curry -pinda', 'allergic to nuts', 'allergisch voor noten', 'pinda vrij'):
            a = Reader(page.finder).read(typed)
            self.assertTrue(a.allergens and not a.stop, typed)
        for typed in ('green curry', 'no bake cheesecake', 'free range chicken', 'under 20 minutes', 'spagetti bolognaise', 'chilli concarne'):
            self.assertTrue(page.get(typed)[0], typed)
        self.assertTrue(all('arne' in page.finder.info[r]['title'] for r in page.get('chilli concarne')[0]))
        for typed, way_on in (('vegetarische lasagne', 'lasagne'), ('snelle vegan curry', 'vegan%20curry')):
            five, text = page.get(typed)
            self.assertTrue(five or f'/cook?q={way_on}' in text, typed)

    def test_every_way_of_saying_no(self):
        finder = Finder(Knowledge())
        search = Reader(finder)
        for typed in ("can't eat nuts", 'can\u2019t eat nuts', 'cannot have nuts', 'no nuts please', 'ik eet geen noten', 'mag geen melk', 'kan niet tegen noten', 'niet met pinda curry', 'avoid peanuts', 'hate onions', 'i don\'t like onions'):
            a = search.read(typed)
            self.assertTrue(a.stop or a.allergens or a.out, typed)
        for typed in ('nuts not allowed', 'pinda mag niet', 'never any peanuts', 'curry but not with peanuts', 'not too much garlic'):
            a = search.read(typed)
            self.assertTrue(a.stop or a.allergens or a.out, typed)

    def test_ordinary_searches_are_not_suspected(self):
        search = Reader(Finder(Knowledge()))
        for typed in ('green curry', 'green fish curry', 'groene curry', 'nut roast', 'not too spicy curry', 'free range chicken', 'nothing fancy pasta', 'no bake cheesecake', 'peanut butter cookies', 'fried rice', 'egg fried rice',
                      'french onion soup', 'tree nut brownies', 'vrije uitloop ei', 'coffee cake', 'green beans with almonds', 'no knead bread', 'something quick with fish'):
            self.assertFalse(search.read(typed).stop, typed)


if __name__ == '__main__':
    scores = Page().score()
    for part, rows in scores.items():
        print(f'\n{part}: {sum(r for _, r, _ in rows)} of {len(rows)}')
        for typed, right, titles in rows:
            if not right:
                print(f'   {typed!r}: {titles[:5]}')
    every = [row for rows in scores.values() for row in rows]
    print(f'\nall: {sum(r for _, r, _ in every)} of {len(every)} = {share(every):.0%}')
