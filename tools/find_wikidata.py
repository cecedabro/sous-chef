#!/usr/bin/env python3
"""Find the Wikidata item of every ingredient. Usage: find_wikidata.py CACHE_DIR

Asks Wikipedia for a page with our English and our Dutch name, then Wikidata for the items. Writes data/sources/wikidata/items.json and data/links/wikidata.csv.
An item only counts when its own name is one of our names and it is about food, a plant or an animal. So "quark" is not the particle, and "beef liver" is not "liver".
Lines in the link file that end with "hand" are kept as they are. Run it again to continue.
"""
import csv, hashlib, json, re, sys, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT))
from engine.matching import key, load_list                                 # noqa: E402

C = Path(sys.argv[1]); LINKS, OUT = ROOT/'data/links/wikidata.csv', ROOT/'data/sources/wikidata/items.json'
FOOD = re.compile(r'''(?i)food|edible|cuisine|culinary|cook|dish|sauce|spice|herb|condiment|season|flavou?r|cheese|milk|dairy|cream|butter|meat|sausage|\bham\b|bacon|\bcut\b|beef|pork|lamb|veal|poultry|\begg|fish|seafood|shellfish|crustacean|mollus[ck]|shrimp|roe\b|
    fruit|vegetable|berry|berries|\bnut\b|\bnuts\b|seed|\bbean|legume|pulse|lentil|pea\b|grain|cereal|wheat|\brice\b|flour|starch|bread|pastry|dough|pasta|noodle|cake|biscuit|cookie|cracker|sugar|syrup|sweet|confection|candy|chocolate|dessert|honey|jam\b|
    \boil\b|\bfat\b|vinegar|drink|beverage|\btea\b|coffee|juice|wine|beer|liqueur|liquor|spirit|brandy|whisk|\brum\b|\bgin\b|vodka|alcohol|distilled|water|plant|species|genus|cultivar|variety|tree|shrub|flower|leaf|leaves|root|tuber|mushroom|fung|alga|seaweed|
    chil[il]i|pepper|onion|cabbage|lettuce|squash|pumpkin|melon|citrus|apple|plum|cherr|tomato|potato|animal|bird|mammal|livestock|additive|thicken|gelling|leaven|yeast|ferment|salt|acid|extract|powder|paste|mixture|blend|topping|spread|broth|soup|stock|ice|marinade|dressing|brand''', re.X)
NOT = re.compile(r'(?i)\b(?:film|album|song|band|city|town|village|commune|municipality|river|island|surname|given name|company|football|novel|video game|particle|software|person|politician|singer|actor|disambiguation|ship|colou?r|dog breed|tribe|people)\b')

def ask(host, **p):
    url = f'https://{host}/w/api.php?' + urllib.parse.urlencode({**p, 'format': 'json', 'formatversion': 2, 'maxlag': 5})
    for a in range(8):
        try:
            r = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'CookbookCatalogueBot/0.1 (generic research client)'}), timeout=40))
            if 'error' not in r: return r
        except (urllib.error.URLError, TimeoutError): pass
        time.sleep(20 * (a + 1))
    raise SystemExit('gave up; run again later')

def pages(names, lang, found):
    """name -> the Wikidata number of the Wikipedia page with that name, also through a redirect"""
    names = [n for n in dict.fromkeys(names) if f'{lang}:{n}' not in found]
    for at in range(0, len(names), 50):
        part = names[at:at + 50]; r = ask(f'{lang}.wikipedia.org', action='query', prop='pageprops|description', ppprop='wikibase_item|disambiguation', redirects=1, titles='|'.join(part))['query']
        to = {x['from']: x['to'] for k in ('normalized', 'redirects') for x in r.get(k, [])}; page = {p['title']: p for p in r['pages']}
        for n in part:
            t = n
            for _ in range(4): t = to.get(t, t)
            p = page.get(t, {}); q = p.get('pageprops', {}); found[f'{lang}:{n}'] = None if not p or 'missing' in p else [t, q.get('wikibase_item'), 'disambiguation' in q, p.get('description', '')]
        (C/'w1.json').write_text(json.dumps(found)); time.sleep(1.5)

def items(ids, have):
    ids = [q for q in dict.fromkeys(ids) if q not in have]
    for at in range(0, len(ids), 50):
        for q, e in ask('www.wikidata.org', action='wbgetentities', ids='|'.join(ids[at:at + 50]), props='labels|descriptions|aliases|claims|sitelinks', languages='en|nl', sitefilter='enwiki|nlwiki')['entities'].items():
            text = lambda what, lang: e.get(what, {}).get(lang, {}).get('value')
            latin = [c['mainsnak'].get('datavalue', {}).get('value') for c in e.get('claims', {}).get('P225', [])]
            have[q] = {'en': text('labels', 'en'), 'nl': text('labels', 'nl'), 'description': text('descriptions', 'en'), 'latin': latin[0] if latin else None, 'also_en': [a['value'] for a in e.get('aliases', {}).get('en', [])], 'also_nl': [a['value'] for a in e.get('aliases', {}).get('nl', [])],
                       'article_en': e.get('sitelinks', {}).get('enwiki', {}).get('title'), 'article_nl': e.get('sitelinks', {}).get('nlwiki', {}).get('title')}
        (C/'w3.json').write_text(json.dumps(have)); time.sleep(1.5)

def main():
    read = lambda f: json.loads((C/f).read_text()) if (C/f).exists() else {}
    ing, alias, _, _ = load_list(); up = lambda s: s[0].upper() + s[1:]; found, have = read('w1.json'), read('w3.json'); wild = yaml.safe_load((ROOT/'knowledge/wild-plants.yaml').read_text(encoding='utf-8'))
    pages([up(e) for _, e, *_ in ing] + [w['article'] for w in wild.values()], 'en', found); pages([up(n) for _, _, n, *_ in ing], 'nl', found)
    from pipeline.openfoodfacts import Taxonomy
    off = {}
    for e in Taxonomy().entries.values():
        for n in e['names']:
            i = alias.get((key(n), 'en'))
            if i and re.fullmatch(r'Q\d+', e.get('wikidata:en', '')): off.setdefault(i, e['wikidata:en'])
    def item(page): return found[page][1] if found.get(page) and not found[page][2] else None
    asked = {}
    for i, en, nl, *_ in ing:
        asks = [item('en:' + wild[i]['article']) if i in wild else None, item('en:' + up(en)), item('nl:' + up(nl)), off.get(i)]
        asked[i] = [q for q in asks if q]
    hand = {r['ingredient']: r['item'] for r in csv.DictReader(l for l in LINKS.open(encoding='utf-8') if not l.startswith('#')) if r['how'] == 'hand'} if LINKS.exists() else {}
    items([q for v in asked.values() for q in v] + [q for q in hand.values() if q], have)
    rows, used = [], {}
    for i, *_ in ing:
        if i in hand: rows.append((i, hand[i], 'hand')); continue
        for q in dict.fromkeys(asked[i]):
            x = have.get(q); text = x and (x['description'] or '')
            if not x or NOT.search(text) or not (FOOD.search(text) or x['latin']): continue
            name = {alias.get((key(re.sub(r' \(.*', '', n)), l)) for l, ns in (('en', (x['en'], x['article_en'], x['latin'])), ('nl', (x['nl'], x['article_nl']))) for n in ns if n}
            also = {alias.get((key(n), l)) for l, ns in (('en', x['also_en']), ('nl', x['also_nl'])) for n in ns}
            how = 'article' if i in wild and q == item('en:' + wild[i]['article']) else 'name' if i in name else 'other name' if i in also and not name - {None} else None
            if how and q not in used: used[q] = i; rows.append((i, q, how)); break
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({q: have[q] for q in sorted({r[1] for r in rows if r[1]}, key=lambda q: int(q[1:]))}, ensure_ascii=False, indent=0, sort_keys=True) + '\n', encoding='utf-8')
    with LINKS.open('w', encoding='utf-8') as f:
        f.write('# Which Wikidata item is which ingredient of ours. how: found by name, by another name, by the article of the wild plant, or put here by hand (kept when the script runs again).\n# Made by tools/find_wikidata.py. No clear match = no line. "hand" with an empty item: what the script finds is wrong (rose petal is also the Dutch name of a moth).\n')
        w = csv.writer(f, lineterminator='\n'); w.writerow(('ingredient', 'item', 'how')); w.writerows(rows)
    card = OUT.parent/'source.yaml'; digest = hashlib.sha256(OUT.read_bytes()).hexdigest()
    if card.exists(): card.write_text(re.sub(r'(?m)^  items\.json: .*$', f'  items.json: {digest}', card.read_text()))
    print(f'{len(rows)} of {len(ing)} ingredients have an item')

if __name__ == '__main__': main()
