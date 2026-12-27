"""Everything we take from Wikidata about the items in data/links/wikidata.csv: names, description, Latin name, articles, and its number in other databases.

tools/find_wikidata.py decides WHICH item belongs to an ingredient. This file only reads those items again, so it can run any time.
"""
import json, time, urllib.parse
import yaml
from .cards import LINKS, ROOT


def ask(host, **p):
    from .fetch import Trouble, get
    for n in range(6):
        r = json.loads(get(f'https://{host}/w/api.php?' + urllib.parse.urlencode({**p, 'format': 'json', 'formatversion': 2, 'maxlag': 5})))
        if 'error' not in r:
            return r
        if r['error'].get('code') not in ('maxlag', 'ratelimited'):
            raise Trouble(f'{host} says: {r["error"].get("info")}')
        time.sleep(15 * (n + 1))                                 # "maxlag": their servers are busy, wait
    raise Trouble(f'{host} is too busy. Run it again later.')


def item(e, schemes):
    """What we keep of one item"""
    text = lambda what, lang: e.get(what, {}).get(lang, {}).get('value')
    also = lambda lang: [a['value'] for a in e.get('aliases', {}).get(lang, [])]
    page = lambda wiki: e.get('sitelinks', {}).get(wiki, {}).get('title')

    def claim(p):
        """The first value; the one marked as preferred goes first, one marked as outdated never counts"""
        got = [c for c in e.get('claims', {}).get(p, []) if c['rank'] != 'deprecated' and 'datavalue' in c['mainsnak']]
        got.sort(key=lambda c: c['rank'] != 'preferred')
        return got[0]['mainsnak']['datavalue']['value'] if got else None

    return {'en': text('labels', 'en'), 'nl': text('labels', 'nl'), 'description': text('descriptions', 'en'), 'latin': claim('P225'),
            'also_en': also('en'), 'also_nl': also('nl'), 'article_en': page('enwiki'), 'article_nl': page('nlwiki'),
            'ids': {p: v for p in schemes if isinstance(v := claim(p), str)}}


def items(numbers):
    schemes = yaml.safe_load((ROOT/'knowledge/other-databases.yaml').read_text(encoding='utf-8'))
    numbers, out = list(dict.fromkeys(numbers)), {}
    for at in range(0, len(numbers), 50):
        r = ask('www.wikidata.org', action='wbgetentities', ids='|'.join(numbers[at:at + 50]), props='labels|descriptions|aliases|claims|sitelinks', languages='en|nl', sitefilter='enwiki|nlwiki')
        for q, e in r['entities'].items():
            if 'missing' in e:
                raise Trouble(f'Wikidata has no item {q} (any more). Look it up and correct data/links/wikidata.csv')
            out[q] = item(e, schemes)
            for asked in numbers[at:at + 50]:                    # two items were made one: it answers under its new number
                if e.get('redirects', {}).get('from') == asked:
                    out[asked] = out[q]
        time.sleep(1)
    return out


def fetch(target):
    from .link import read
    got = items([r['item'] for r in read(LINKS/'wikidata.csv') if r['item']])
    target.write_text(json.dumps({q: got[q] for q in sorted(got, key=lambda q: int(q[1:]))}, ensure_ascii=False, indent=0, sort_keys=True) + '\n', encoding='utf-8')


def suggest(names):
    """Possible items for ingredients that have none. Prints them; you choose, and add a line "ingredient,item,hand" to data/links/wikidata.csv.

    Slow on purpose: one question at a time.
    """
    import sqlite3
    from .build import DB
    db = sqlite3.connect(f'file:{DB}?mode=ro', uri=True)
    todo = db.execute('''SELECT i.id, i.name_en, (SELECT count(DISTINCT recipe_id) FROM recipe_line_ingredient WHERE ingredient_id = i.id) AS n FROM ingredient i
                         WHERE i.id NOT IN (SELECT ingredient_id FROM identity) ORDER BY n DESC, i.id''').fetchall()
    for i, name, _ in todo:
        if names and i not in names:
            continue
        hits = ask('www.wikidata.org', action='wbsearchentities', search=name, language='en', uselang='en', type='item', limit=5)['search']
        print(i, *(f"{h['id']} {h.get('label', '')}: {h.get('description', '?')}" for h in hits), sep=' | ', flush=True)
        time.sleep(1.5)
