"""Open Food Facts: a second opinion on our allergens, and vegan or vegetarian. Made by volunteers; never used to call something free from."""
import collections
import gzip
import re

from engine.matching import key
from .cards import SOURCES

SOURCE = 'open-food-facts'
OURS = {'gluten': 'gluten', 'crustaceans': 'crustacean', 'eggs': 'egg', 'fish': 'fish', 'peanuts': 'peanut', 'soybeans': 'soy', 'milk': 'milk', 'nuts': 'nut', 'celery': 'celery', 'mustard': 'mustard', 'sesame-seeds': 'sesame',
        'sulphur-dioxide-and-sulphites': 'sulphite', 'lupin': 'lupin', 'molluscs': 'mollusc'}
FROM_ANIMALS = {'fish', 'crustacean', 'mollusc'}
NOT_VEGETARIAN = {'parmesan': 'made with rennet from calves, always (the rules of the protected name)'}
LEVEL = {'no': 0, 'maybe': 1, 'yes': 2}


class Taxonomy:
    """Their ingredient tree. One block for each: "< en: parent" above its names, "name:en: value" below. Values go down to the children."""

    def __init__(self):
        text = gzip.decompress((SOURCES/SOURCE/'ingredients.txt.gz').read_bytes()).decode('utf-8')
        self.entries, self.by_name = {}, {}
        for block in re.split(r'\n\s*\n', text):
            e = {'parents': []}
            for line in block.split('\n'):
                if line.startswith('<'):
                    e['parents'].append(line[1:].split(':', 1)[1].strip())
                elif m := re.match(r'([a-z_0-9]+(?::[a-z]+)?): *(.*)', line):
                    e.setdefault(m[1], m[2].strip())
            if 'en' in e:
                e['names'] = [x.strip() for x in e['en'].split(',')]
                self.entries[e['names'][0]] = e
                for name in e['names']:
                    self.by_name.setdefault(name.lower(), e)

    def value(self, entry, what, seen=()):
        """(the value of this ingredient, or else of its nearest parent; where it stands: "soy sauce > light soy sauce")"""
        name = entry['names'][0]
        if entry.get(what):
            return entry[what], name
        for p in entry['parents']:
            parent = self.by_name.get(p.lower())
            if parent and p not in seen and (found := self.value(parent, what, (*seen, p)))[0]:
                return found[0], f'{found[1]} > {name}'
        return None, None


def linked(tree, alias):
    """{our ingredient: their entry}, by the first three names of each"""
    out = {}
    for e in tree.entries.values():
        ours = next((i for name in e['names'][:3] if (i := alias.get((key(name), 'en')))), None)
        if ours:
            out.setdefault(ours, e)
    return out


def add(db, alias, log):
    tree = Taxonomy()
    draft = set(db.execute('SELECT ingredient_id, allergen FROM allergen'))
    parents = collections.defaultdict(list)
    for a, b in db.execute("SELECT from_id, to_id FROM relation WHERE type = 'kind_of'"):
        parents[a].append(b)

    def known(i, allergen):
        return (i, allergen) in draft or any(known(p, allergen) for p in parents[i])

    links, new = linked(tree, alias), []
    for i, e in links.items():
        said, where = tree.value(e, 'allergens:en')
        for a in filter(None, map(OURS.get, re.findall(r'en:([a-z-]+)', said or ''))):
            if (i, a) in draft:
                db.execute('UPDATE allergen SET source_id = ?, record = ? WHERE ingredient_id = ? AND allergen = ?', (SOURCE, where, i, a))
                continue
            if not known(i, a):                                  # only they say so: read the label
                new.append(f'{i}: {a}')
            db.execute('INSERT INTO allergen VALUES (?,?,?,?,?)', (i, a, 'contains' if known(i, a) else 'may_contain', SOURCE, where))
        for diet in ('vegan', 'vegetarian'):
            answer, where = tree.value(e, diet + ':en')
            if answer in LEVEL:
                db.execute('INSERT INTO diet VALUES (?,?,?,?,?)', (i, diet, answer, SOURCE, where))
    strict_diet(db)
    log['open food facts'] = f'Open Food Facts knows {len(links)} of our ingredients; allergens that only they name (now "read the label"): {", ".join(new) or "none"}'


def strict_diet(db):
    """The strictest answer wins: with milk, egg, fish, crab or mussel in it nothing is vegan, and with the last three nothing is vegetarian."""
    most = {(i, 'vegetarian'): 'no' for i in NOT_VEGETARIAN}
    most |= {(i, diet): 'no' for i, in db.execute("SELECT id FROM ingredient WHERE grp IN ('meat', 'fish')").fetchall() for diet in ('vegan', 'vegetarian')}
    for i, a, level in db.execute('SELECT ingredient_id, allergen, level FROM allergen').fetchall():
        for diet, bad in (('vegan', FROM_ANIMALS | {'milk', 'egg'}), ('vegetarian', FROM_ANIMALS)):
            if a in bad and most.get((i, diet)) != 'no':
                most[i, diet] = 'no' if level == 'contains' else 'maybe'
    said = {(i, diet): answer for i, diet, answer in db.execute('SELECT ingredient_id, diet, answer FROM diet')}
    for (i, diet), answer in most.items():
        if LEVEL[answer] < LEVEL.get(said.get((i, diet)), 3):
            db.execute("INSERT OR REPLACE INTO diet VALUES (?,?,?,'our own draft',NULL)", (i, diet, answer))
