#!/usr/bin/env python3
"""Turn downloaded source texts into catalogue/. Standard library only.

Usage: build_catalogue.py CACHE_DIR
CACHE_DIR holds: wb.json (Wikibooks Cookbook pages), wp/*.json (Wikipedia), wd/*.json (Wikidata), pg/*.txt (Gutenberg).
See catalogue/README.md for where each comes from. Texts are converted, never rewritten.
"""
import collections, html, json, re, shutil, sys, unicodedata, urllib.parse
from pathlib import Path

CACHE = Path(sys.argv[1]); OUT = Path(__file__).resolve().parent.parent / 'catalogue'
LIC = 'CC BY-SA 4.0'
unknown = collections.Counter()

def slug(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z0-9]+', '-', s).strip('-') or 'x'

# ---------- cuisines: slug | demonyms | country names in Wikidata ----------
CUIS = {}
for line in '''french|French,Alsatian|France
italian|Italian,Italian-American|Italy,Kingdom of Italy
spanish|Spanish,Basque|Spain
portuguese|Portuguese|Portugal
greek|Greek|Greece
turkish|Turkish|Turkey,Türkiye,Ottoman Empire
dutch|Dutch|Netherlands,Kingdom of the Netherlands
belgian|Belgian|Belgium
german|German|Germany
austrian|Austrian|Austria,Austria-Hungary
swiss|Swiss|Switzerland
british|British,English,Cornish,Welsh,Manx,Northern Irish,Gibraltarian|United Kingdom,England,Wales,Northern Ireland,Gibraltar,Isle of Man
irish|Irish|Ireland,Republic of Ireland
scottish|Scottish|Scotland
danish|Danish|Denmark
swedish|Swedish|Sweden
norwegian|Norwegian|Norway
finnish|Finnish|Finland
icelandic|Icelandic|Iceland
polish|Polish|Poland
czech|Czech|Czech Republic,Czechia
slovak|Slovak|Slovakia
hungarian|Hungarian|Hungary
romanian|Romanian|Romania
bulgarian|Bulgarian|Bulgaria
serbian|Serbian|Serbia
croatian|Croatian|Croatia
slovenian|Slovenian|Slovenia
albanian|Albanian|Albania
bosnian|Bosnian|Bosnia and Herzegovina
estonian|Estonian|Estonia
latvian|Latvian|Latvia
lithuanian|Lithuanian|Lithuania
maltese|Maltese|Malta
cypriot|Cypriot|Cyprus
ukrainian|Ukrainian|Ukraine
belarusian|Belarusian|Belarus
russian|Russian|Russia,Soviet Union,Russian Empire
georgian|Georgian|Georgia
armenian|Armenian|Armenia
azerbaijani|Azerbaijani|Azerbaijan
lebanese|Lebanese|Lebanon
syrian|Syrian|Syria
palestinian|Palestinian|Palestine,State of Palestine
israeli|Israeli|Israel
jordanian|Jordanian|Jordan
iraqi|Iraqi|Iraq
iranian|Iranian,Persian|Iran
yemeni|Yemeni|Yemen
saudi-arabian|Saudi Arabian|Saudi Arabia
egyptian|Egyptian|Egypt
moroccan|Moroccan|Morocco
algerian|Algerian|Algeria
tunisian|Tunisian|Tunisia
libyan|Libyan|Libya
sudanese|Sudanese|Sudan
ethiopian|Ethiopian|Ethiopia
eritrean|Eritrean|Eritrea
somali|Somali|Somalia
kenyan|Kenyan|Kenya
tanzanian|Tanzanian|Tanzania
ugandan|Ugandan|Uganda
rwandan|Rwandan|Rwanda
zambian|Zambian|Zambia
malawian|Malawian|Malawi
zimbabwean|Zimbabwean|Zimbabwe
nigerian|Nigerian,National Nigerian,Hausa,Yoruba,Igbo,Tiv,Efik|Nigeria
ghanaian|Ghanaian,Ghanian|Ghana
liberian|Liberian|Liberia
senegalese|Senegalese|Senegal
gambian|Gambian|The Gambia
ivorian|Ivorian|Ivory Coast,Côte d'Ivoire
cameroonian|Cameroonian|Cameroon
congolese|Congolese|Democratic Republic of the Congo,Republic of the Congo
angolan|Angolan|Angola
mozambican|Mozambican|Mozambique
south-african|South African|South Africa
malagasy|Malagasy|Madagascar
indian|Indian,South Indian,Bengali,Punjabi,Sindhi,Gujarati,Goan,Kashmiri|India
pakistani|Pakistani,Pashtun|Pakistan
bangladeshi|Bangladeshi,Sylheti|Bangladesh
sri-lankan|Sri Lankan|Sri Lanka
nepalese|Nepali,Nepalese|Nepal
afghan|Afghan|Afghanistan
uzbek|Uzbek|Uzbekistan
kazakh|Kazakh|Kazakhstan
mongolian|Mongolian|Mongolia
tibetan|Tibetan|Tibet
chinese|Chinese,Sichuan,Cantonese|People's Republic of China,China,Hong Kong
taiwanese|Taiwanese|Taiwan
japanese|Japanese|Japan
korean|Korean|South Korea,Korea,North Korea
vietnamese|Vietnamese|Vietnam
thai|Thai|Thailand
lao|Lao|Laos
cambodian|Cambodian|Cambodia
burmese|Burmese|Myanmar
malaysian|Malaysian|Malaysia
singaporean|Singaporean|Singapore
indonesian|Indonesian,Javanese,Sundanese,Padang,Balinese|Indonesia
filipino|Filipino|Philippines
mexican|Mexican|Mexico
guatemalan|Guatemalan|Guatemala
salvadoran|Salvadoran|El Salvador
cuban|Cuban|Cuba
jamaican|Jamaican|Jamaica
haitian|Haitian|Haiti
puerto-rican|Puerto Rican|Puerto Rico
dominican|Dominican|Dominican Republic
trinidadian|Trinidadian and Tobagonian|Trinidad and Tobago
surinamese|Surinamese|Suriname
colombian|Colombian|Colombia
venezuelan|Venezuelan|Venezuela
ecuadorian|Ecuadorian|Ecuador
peruvian|Peruvian|Peru
bolivian|Bolivian|Bolivia
brazilian|Brazilian|Brazil
argentine|Argentine|Argentina
chilean|Chilean|Chile
uruguayan|Uruguayan|Uruguay
paraguayan|Paraguayan|Paraguay
american|American,United States,Southern U.S.,Southwestern,Midwestern U.S.,Californian,Texas,Tex-Mex,Louisiana,Louisiana Creole,Cajun,Creole,Native American,Hawaiian|United States,United States of America,Hawaii
canadian|Canadian|Canada
australian|Australian|Australia
new-zealand|New Zealand|New Zealand
mauritian|Mauritian|Mauritius
burundian|Burundian|Burundi
moldovan|Moldovan|Moldova
luxembourgish|Luxembourgish|Luxembourg
guyanese|Guyanese|Guyana
bahamian|Bahamian|The Bahamas,Bahamas
costa-rican|Costa Rican|Costa Rica
motswana|Botswanan|Botswana
micronesian|Micronesian|Federated States of Micronesia,Chuuk
jewish|Jewish,Jewish Yemenite,Sephardic Jewish,Ashkenazi Jewish|'''.splitlines():
    s, d, c = line.split('|'); CUIS[s] = (d.split(','), [x for x in c.split(',') if x])
DEM = {d.lower(): s for s, (ds, _) in CUIS.items() for d in ds}
CTRY = {c.lower(): s for s, (_, cs) in CUIS.items() for c in cs}
CTRY.update({'the netherlands': 'dutch', 'the united states': 'american', 'the united kingdom': 'british', 'the philippines': 'filipino', 'quebec': 'canadian', 'ontario': 'canadian', 'the dominican republic': 'dominican', 'gambia': 'gambian', 'california': 'american', 'yucatan': 'mexican', 'jalisco': 'mexican', 'kashmir': 'indian', 'sylhet': 'bangladeshi'})

def cuisine_of(name):
    n = name.replace('_', ' ').strip().lower()
    n = re.sub(r'^cookbook:', '', n)
    m = re.match(r'cuisine of (.+)', n)
    if m: return CTRY.get(m[1])
    n = re.sub(r' (cuisines?|recipes)$', '', n)
    return DEM.get(n) or {'southern': 'american', 'midwestern': 'american', 'california': 'american', 'new england': 'american', 'new york city': 'american', 'xinjiang': 'chinese', 'liaoning': 'chinese'}.get(n)

# ---------- wikitext ----------
FR = {'1/2': '½', '1/4': '¼', '3/4': '¾', '1/3': '⅓', '2/3': '⅔', '1/8': '⅛'}
def num(s):
    s = s.strip().replace(',', '')
    m = re.fullmatch(r'(\d+)?[ +]?(\d+)/(\d+)', s)
    if m: return int(m[1] or 0) + int(m[2]) / int(m[3])
    try: return float(s)
    except ValueError: return None
UN = {'f': ('°F',), 'c': ('°C',), 'in': ('in', 2.54, 'cm'), 'inch': ('in', 2.54, 'cm'), 'cm': ('cm', 1/2.54, 'in'), 'mm': ('mm', 1/25.4, 'in'), 'ft': ('ft', .3048, 'm'), 'm': ('m', 3.281, 'ft'),
      'oz': ('oz', 28.35, 'g'), 'lb': ('lb', .4536, 'kg'), 'lbs': ('lb', .4536, 'kg'), 'g': ('g', 1/28.35, 'oz'), 'kg': ('kg', 2.2046, 'lb'), 'ml': ('ml', 1/29.574, 'US fl oz'), 'l': ('l', 1.0567, 'US qt'),
      'usfloz': ('US fl oz', 29.574, 'ml'), 'impfloz': ('imp fl oz', 28.413, 'ml'), 'floz': ('fl oz', 29.574, 'ml'), 'usqt': ('US qt', .9464, 'l'), 'qt': ('US qt', .9464, 'l'), 'uspt': ('US pt', 473.2, 'ml'), 'usgal': ('US gal', 3.785, 'l'), 'cup': ('cup', 236.6, 'ml'), 'uscup': ('US cup', 236.6, 'ml')}
def fmt(v):
    return str(int(round(v))) if abs(v) >= 20 or abs(v - round(v)) < .03 else f'{v:.1f}'.rstrip('0').rstrip('.')
def convert(a):
    a = [x.strip() for x in a if '=' not in x]
    vals, sep, i = [], '', 0
    while i < len(a):
        v = num(a[i])
        if v is not None: vals.append((a[i], v))
        elif a[i] in ('to', '-', '–', 'x', 'by', 'and', 'or', 'by'): sep = {'-': '–', 'by': ' × ', 'x': ' × '}.get(a[i], f' {a[i]} ')
        else: break
        i += 1
    if not vals or i >= len(a): return None
    u = a[i].lower().replace(' ', '').replace('°', '')
    if u not in UN: return None
    d = UN[u]; left = sep.join(x for x, _ in vals)
    if u == 'f': r = sep.join(str(int(round((v - 32) / 1.8 / 5) * 5) if v > 212 else int(round((v - 32) / 1.8))) for _, v in vals) + ' °C'
    elif u == 'c': r = sep.join(str(int(round(v * 1.8 + 32))) for _, v in vals) + ' °F'
    else: r = sep.join(fmt(v * d[1]) for _, v in vals) + ' ' + d[2]
    return f'{left} {d[0]} ({r})'

WARN = {'raw-eggs': 'Contains raw or lightly cooked egg.', 'raw eggs': 'Contains raw or lightly cooked egg.', 'raw-meat': 'Contains raw or undercooked meat.'}
DROP = set('recipe pagename subpagename reflist refbegin refend refend2 ingredient technique equipment cuisine cooknav cookstub cookwork images cookimage oscookbook metricate fact multiple_image youtube wikipedia nutritionsummary div_col div_col_end flatlist endflatlist text_default_color featured_recipe seasonality vegetable fruit spice nut seed seafood herb cheese cereal meat diet unit str strr toc notoc commons commons_category clear citation_needed citation paragraph_break isbn harvnb sfn cite_book cite_web cite_news cite_journal how_much mergeto mergefrom merge_from merge tl ipa center/top center/end commonscat okina = stub sect-stub empty_section col-3 multicol multicol-end col-begin col-end tocleft imbox under_construction wiktionary wikispecies wikipediapar dmoz pd-user unit_of_measurement sweetener gallery fat growit delete rfd expand cannabis assemblage/style-01 1881 decameron hartshorne beeton acton gutenberg household_cyclopedia'.split())
def tpl(body, meta):
    a = body.split('|'); raw = a[0].strip(); n = raw.lower().replace('_', ' '); rest = a[1:]
    pos = [x.strip() for x in rest if not re.match(r'\s*[\w ]+\s*=', x)]
    if n in ('recipe summary', 'recipesummary', 'ingredient summary'):
        for x in rest:
            if '=' in x:
                k, v = x.split('=', 1); k = k.strip().lower(); v = re.sub(r'<br ?/?>', '; ', v); v = re.sub(r'<[^>]+>', '', v)
                v = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]|'{2,}", lambda m: m[1] or '', v).strip()
                if v and k in ('category', 'servings', 'yield', 'time', 'difficulty'): meta['summary'][k] = re.sub(r'\s+', ' ', v)
        return ''
    if n == 'convert':
        r = convert(rest)
        if r: return r
        unknown['convert:' + body] += 1; return ' '.join(pos[:3])
    if n == 'convert/3':
        v = [num(x) for x in pos[0:5:2]]; u = UN.get(pos[5].lower()) if len(pos) > 5 else None
        return ' × '.join(pos[0:5:2]) + (f' {u[0]} ({" × ".join(fmt(x * u[1]) for x in v)} {u[2]})' if u and all(v) else '')
    if n == '#invoke:temperature' and len(pos) > 1: return convert([pos[1], pos[0]]) or pos[1]
    if n in ('frac', 'fraction', 'sfrac'):
        if len(pos) == 1: return '1/' + pos[0]
        if len(pos) == 2: return FR.get('/'.join(pos), '/'.join(pos))
        return pos[0] + ' ' + FR.get('/'.join(pos[1:3]), '/'.join(pos[1:3])) if len(pos) > 2 else ''
    if n in ('g', 'kg'): return (pos[0] + ' ' if pos else '') + n
    if n == 'cups': return ' '.join(pos) + ' cups'
    if n == 'cb' and pos: return pos[-1]
    if n in ('lang', 'w', 'nowrap', 'nobr', 'small', 'transl', 'sth', 'overline', 'abbr') and pos: return pos[-1] if n != 'abbr' else pos[0]
    if n == '!': return '|'
    if n in ('efn', 'note') and pos: return f' (note: {pos[0]})'
    if n in ('see also', 'main', 'distinguish'): return 'See also: ' + ', '.join(p.replace('Cookbook:', '') for p in pos) + '\n' if pos else ''
    if n in ('cquote', 'blockquote', 'quote') and pos: return '\n> ' + pos[0] + '\n'
    if n in ('warning', 'xwarning', 'info') and rest: meta['warnings'].append(plain('|'.join(rest))); return ''
    if n in WARN: meta['warnings'].append(WARN[n]); return ''
    if n == 'incomplete recipe': meta['incomplete'] = (rest[0].split('=', 1)[-1].strip() if rest else 'no reason given'); return ''
    if n in ('clarify', 'how much'): meta['unclear'] = True; return ''
    if n in ('1881', 'decameron', 'hartshorne', 'beeton', 'acton', 'gutenberg', 'household cyclopedia', "woman's institute"): meta['historical'] = True
    if n.replace(' ', '_') in DROP or n.startswith(('defaultsort', 'nutrition summary', 'cite', 'cookbook', '#isbn', 'vegetarian recipe', 'cookdp')): return ''
    unknown[n[:40]] += 1; meta['lost'].append(n[:40]); return ''

def plain(s):
    s = re.sub(r'\[\[(?:File|Image|Category):[^\]]*\]\]', '', s); s = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', s)
    return re.sub(r'\s+', ' ', html.unescape(re.sub(r"<[^>]+>|'{2,}", '', s))).strip()

def strip_files(x):
    out, i = [], 0
    for m in re.finditer(r'\[\[(?:File|Image)\s*:', x, re.I):
        if m.start() < i: continue
        d, j = 0, m.start()
        while j < len(x):
            if x.startswith('[[', j): d += 1; j += 2
            elif x.startswith(']]', j):
                d -= 1; j += 2
                if d == 0: break
            else: j += 1
        out.append(x[i:m.start()]); i = j
    return ''.join(out) + x[i:]

def table(m):
    rows, cur, head = [], None, None
    for l in m[0].split('\n')[1:]:
        l = l.strip()
        if l.startswith('|}'): break
        if l.startswith('|-'): cur = None; continue
        if l.startswith('|+'): continue
        if l[:1] in '|!' and l:
            cells = re.split(r'\|\||!!', l[1:])
            cells = [re.sub(r'^[^|\[]*?(?:style|align|width|colspan|rowspan|class|scope|bgcolor|valign)\s*=[^|]*\|(?!\|)', '', c).strip() for c in cells]
            if cur is None: cur = []; rows.append(cur)
            cur += cells
        elif cur and l: cur[-1] += ' ' + re.sub(r'^[*#]+\s*', '; ', l)
    rows = [r for r in rows if any(r)]
    if not rows: return ''
    w = max(map(len, rows)); rows = [r + [''] * (w - len(r)) for r in rows]
    link = lambda c: re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', c)      # links first: their | is not a cell border
    f = lambda r: '| ' + ' | '.join(link(c).replace('|', '/') for c in r) + ' |'
    return '\n\n' + '\n'.join([f(rows[0]), '|' + '---|' * w] + [f(r) for r in rows[1:]]) + '\n\n'

def wiki(x):
    meta = {'summary': {}, 'warnings': [], 'lost': []}
    x = re.sub(r'(?s)<!--.*?-->', '', x); x = re.sub(r'(?s)<ref[^>/]*/>|<ref.*?</ref>', '', x)
    x = re.sub(r'(?is)<gallery.*?</gallery>|<references.*?</references>|<references[^>]*>|<categorytree.*?</categorytree>', '', x)
    x = re.sub(r'</?nowiki ?/?>|__\w+__', '', x); x = strip_files(x)
    meta['cats'] = [c.strip().replace('_', ' ') for c in re.findall(r'\[\[Category:([^\]|]+)', x)]
    meta['links'] = re.findall(r'\[\[(Cookbook:[^\]|]+)', x)
    m = re.search(r'\{\{\s*recipe\s*(?:\|[^{}]*)?\}\}([^\n]*)', x, re.I)
    meta['nav'] = re.findall(r'\[\[(Cookbook:[^\]|]+)', m[1]) if m else []
    if m: x = x[:m.start()] + x[m.end():]
    x = re.sub(r'\[\[(?:Category|[a-z]{2,3}):[^\]]*\]\]', '', x)
    for _ in range(12):
        y = re.sub(r'\{\{((?:[^{}]|\{(?!\{)|\}(?!\}))*)\}\}', lambda m: tpl(m[1], meta), x)
        if y == x: break
        x = y
    x = re.sub(r'\[\[Cookbook:([^\]|]+)\]\]', r'[[Cookbook:\1|\1]]', x)
    x = re.sub(r'(?ms)^[:*#\s]*\{\|.*?^\s*\|\}', table, x)
    x = re.sub(r'\[\[(?:[^\]|]*\|)?([^\]]*)\]\]', r'\1', x); x = re.sub(r'\[(?:https?:)?//\S+ ([^\]]+)\]', r'\1', x); x = re.sub(r'\[https?://\S+\]', '', x)
    x = re.sub(r'<br ?/?>', ' ', x, flags=re.I); x = re.sub(r'<li>', '\n* ', x); x = re.sub(r'</?[a-zA-Z][^>]*>', '', x); x = html.unescape(x)
    x = re.sub(r'(?m)^\s*\}\}\s*', '', x)
    out = []
    for l in x.split('\n'):
        l = l.rstrip().replace('\xa0', ' ')
        m = re.match(r'^\s*(=+)\s*(.+?)\s*=+\s*$', l)
        if m: out += ['', '#' * min(max(len(m[1]), 2), 5) + ' ' + m[2].strip('* '), '']; continue
        m = re.match(r'^([*#:;]+)\s*(.*)$', l)
        if m:
            k, t = m[1], m[2]
            if not t.strip(): continue
            if k == ';': out += ['', '**' + t.strip('* ') + '**', '']; continue
            ind = '   ' * (len(k) - 1)
            out.append(ind + {'*': '- ', '#': '1. ', ':': '', ';': ''}[k[-1]] + t); continue
        if out and out[-1].lstrip().startswith(('- ', '1. ')) and l.strip() and not l.startswith('|'): out.append('')
        out.append(l.strip())
    s = '\n'.join(out)
    s = re.sub(r"'{5}(.+?)'{5}", r'***\1***', s); s = re.sub(r"'{3}(.+?)'{3}", r'**\1**', s); s = re.sub(r"''(.+?)''", r'*\1*', s); s = re.sub(r"'{2,}", '', s)
    s = re.sub(r'\n{3,}', '\n\n', s).strip()
    # drop empty and link-only sections
    s = re.sub(r'(?ms)^## (?:References|External links|Gallery|See also|Further reading|Nutrition|Visual Procedure)\s*\n.*?(?=^## |\Z)', '', s + '\n')
    s = re.sub(r'(?m)^(#+) .*\n\s*(?=^#{1,2} |\Z)', lambda m: m[0] if len(m[1]) == 1 else '', s)
    return s.strip(), meta

# ---------- recipe checks ----------
ALL = {'gluten': r'flour|wheat|bread|pasta|spaghetti|noodle|macaroni|barley|\brye\b|couscous|semolina|bulgur|cracker|tortilla|pastry|phyllo|filo|\bbeer\b|soy sauce|seitan|biscuit|\bmalt|panko|spelt|vermicelli|cake',
 'milk': r'(?<!coconut )(?<!almond )(?<!soy )(?<!oat )\bmilk\b|(?<!peanut )(?<!nut )(?<!cocoa )(?<!almond )\bbutter\b|(?<!coconut )\bcream\b(?! of tartar)|cheese|yogh?urt|curd|\bghee|parmesan|mozzarella|cheddar|ricotta|feta|paneer|buttermilk|crème|custard|half-and-half',
 'egg': r'\beggs?\b|\byolks?\b|mayonnaise|meringue', 'fish': r'\bfish|anchov|salmon|tuna|\bcod\b|haddock|sardine|mackerel|trout|worcestershire|herring|halibut|tilapia|bonito|dashi|surimi',
 'crustaceans': r'shrimp|prawn|crab|lobster|crayfish|crawfish|krill', 'molluscs': r'clam|mussel|oyster|squid|scallop|octopus|calamari|snail|conch|cuttlefish',
 'peanut': r'peanut|groundnut', 'nuts': r'almond|walnut|hazelnut|cashew|pecan|pistachio|brazil nut|macadamia|marzipan|praline|frangipane|\bnuts\b', 'soy': r'soy|tofu|tempeh|miso|edamame|tamari',
 'sesame': r'sesame|tahini|halva', 'mustard': r'mustard', 'celery': r'celery|celeriac', 'lupin': r'lupin', 'sulphites': r'\bwine\b|dried apricot|raisin|sultana'}
AMT = re.compile(r'[\d½¼¾⅓⅔⅛⅜⅝⅞]|\b(?:a|an|one|two|three|four|half|pinch|dash|some|few|to taste|as needed|handful|for (?:frying|serving|garnish|dusting|greasing)|oil|salt|pepper|water)\b', re.I)
def section(t, pat):
    m = re.search(r'(?ims)^## (?:' + pat + r')\b[^\n]*\n(.*?)(?=^## (?!#)|\Z)', t); return m[1] if m else ''
def assess(t, meta):
    ing = section(t, 'ingredients?|components'); pro = section(t, 'procedures?|instructions?|directions?|method|preparation|steps')
    il = [l for l in ing.split('\n') if re.match(r'\s*(- |1\. |\|(?!-))', l)]
    steps = len(re.findall(r'(?m)^\s*(?:1\. |- )', pro)) or len(re.findall(r'[.!]\s', pro))
    share = sum(bool(AMT.search(l)) for l in il) / len(il) if il else 0
    metric = bool(re.search(r'\d\s?(?:g|kg|ml|mL|l|dl|cl|grams?)\b', ing))
    low = (ing + ' ' + pro).lower(); f = []
    def flag(n, p, s=low):
        if re.search(p, s): f.append(n)
    flag('raw-or-soft-egg', r'raw egg|softly set|mayonnaise|tiramis') if 'egg' in ing.lower() else None
    if meta['warnings'] and any('raw' in w.lower() and 'egg' in w.lower() for w in meta['warnings']) and 'raw-or-soft-egg' not in f: f.append('raw-or-soft-egg')
    flag('raw-fish-or-meat', r'sashimi|sushi-grade|ceviche|tartare|carpaccio|raw (?:fish|beef|meat|salmon|tuna)\b')
    flag('dry-kidney-beans', r'(?:dry|dried)[^\n]{0,25}(?:kidney|red|cannellini) beans?|(?:kidney|cannellini) beans?[^\n]{0,30}(?:dried|dry|soak)')
    flag('garlic-or-herb-oil', r'(?:garlic|herb|chil[ie]+)[- ](?:infused )?oil[^\n]{0,80}(?:store|keep|jar|bottle)')
    flag('long-at-room-temperature', r'(?:overnight|\b(?:8|10|12|24|48) hours|days?)[^\n.]{0,30}room temperature|room temperature[^\n.]{0,30}(?:overnight|\b(?:8|10|12|24|48) hours|days)')
    flag('washing-raw-poultry', r'(?:rinse|wash)[^\n.]{0,25}(?:chicken|turkey|duck|poultry)')
    flag('home-curing-or-fermenting', r'curing salt|pink salt|sodium nitrite|saltpet|prague powder|ferment')
    flag('cassava', r'cassava|\byuca\b|manioc'); flag('foraged', r'wild (?:mushroom|garlic)|elderberr|forag|stinging nettle|fiddlehead')
    flag('alcohol', r'\b(?:wine|beer|rum|brandy|whisk[e]?y|vodka|sherry|cognac|liqueur|bourbon|port|marsala|sake|stout)\b')
    if re.search(r'chicken|turkey|duck|poultry', low):
        for m in re.finditer(r'(\d{2,3})\s*°?\s*F\b', pro):
            if 120 <= int(m[1]) < 167 and re.search(r'internal|inside|thickest|thermometer|core', pro[max(0, m.start() - 120):m.end() + 60], re.I): f.append('poultry-below-75C'); break
    g = 'C'
    if len(il) >= 2 and steps >= 2 and share >= .7 and not meta.get('unclear') and not meta['lost']: g = 'A' if metric and steps >= 3 else 'B'
    al = [k for k, p in ALL.items() if re.search(p, ing.lower())]
    return ing, pro, il, g, f, al

H = 'diet page with health claims'
DROP_PAGES = {**dict.fromkeys(['Atkins Diet Cooking', 'Zone Diet', 'Antioxidants', 'High Protein Diet', 'Karma-Free Diet', 'Eat-Clean Diet', 'Eat Clean Diet', 'Paleo Diet', 'Raw Diet', 'Low-GI Diet', 'Low-Calorie Diet', 'Low-Carb', 'Eating for Health', 'Special Diets', 'Nutrition', 'Low-Sodium Cooking'], H),
    'Low-Allergen Cooking': 'allergy advice needs an official source (rule S6)', 'Cooking for Children': 'child feeding advice needs an official source', 'Marinating': 'joke content and claims without a source; the Wikipedia article is used instead',
    'Charcuterie': 'needs tested food safety guidance (rule S8)', 'Brewing': 'not cooking', 'Thermal Cooking': 'holding food warm for hours needs tested guidance (rule S8)', 'Resources': 'link list', 'Introduction': 'about the Wikibooks project', 'Ethics': 'not cooking', 'Stomach Sweetbread': 'stub'}
def bad_temps(t):
    out = []
    for m in re.finditer(r'(\d{2,3})\s*°\s*([FC])\s*(?:\(|/|or|=)\s*~?(\d{2,3})\s*°\s*([FC])', t):
        a, u, b, v = float(m[1]), m[2], float(m[3]), m[4]
        if u == v: continue
        f, c = (a, b) if u == 'F' else (b, a)
        if abs((f - 32) / 1.8 - c) > 7.5: out.append(f'{m[0].strip()}: {f:.0f} °F is {(f - 32) / 1.8:.0f} °C')
    return out
BAN = {'placenta': 'human placenta', 'cannabis': 'drug', 'marijuana': 'drug', 'grilled dog': 'dog meat'}
def excluded(title, t, meta, ing, pro, il):
    tl = title.lower()
    for k, r in BAN.items():
        if k in tl or (k in ('cannabis', 'marijuana') and k in t.lower()): return r
    c = ' '.join(meta['cats']).lower()
    if 'pet recipes' in c: return 'pet food'
    if 'home canning' in c or (re.search(r'\bjars?\b', t.lower()) and re.search(r'pressure cann|canning jar|canner|process (?:the )?jars|sterili[sz]ed? (?:the )?(?:canning |glass |hot )*jars|jars[^.\n]{0,60}(?:boiling water|water bath)|water bath[^.\n]{0,60}jars', t.lower())): return 'home canning (rule S8)'
    if meta.get('incomplete'): return 'marked incomplete at Wikibooks: ' + plain(meta['incomplete'])[:120]
    if not il or len(pro.strip()) < 40: return 'no usable ingredient list or method'
    if tl.startswith('policy') or re.search(r'template|requested recipes', tl): return 'not a recipe'

def yamlv(v): return json.dumps(v, ensure_ascii=False)
def front(d): return '---\n' + '\n'.join(f'{k}: {yamlv(v)}' for k, v in d.items() if v not in (None, '', [])) + '\n---\n\n'
def wburl(t): return 'https://en.wikibooks.org/wiki/' + urllib.parse.quote(t.replace(' ', '_'), safe=':/(),')
def wpurl(t): return 'https://en.wikipedia.org/wiki/' + urllib.parse.quote(t.replace(' ', '_'), safe=':/(),')
def write(p, s): p.parent.mkdir(parents=True, exist_ok=True); p.write_text(s.rstrip() + '\n', encoding='utf-8')
def demote(t): return re.sub(r'(?m)^(#+) ', r'#\1 ', t)

def main():
    for d in ('recipes', 'cuisines', 'techniques', 'ingredients', 'equipment', 'guides', 'books', 'dishes', 'mixes', 'wild'):
        if (OUT / d).exists(): shutil.rmtree(OUT / d)
    pages = json.loads((CACHE / 'wb.json').read_text())['p']
    temps, rec, bad, cwb, used = [], [], [], collections.defaultdict(list), collections.Counter()
    counts = collections.Counter()
    skip = re.compile(r'feature requests|contributors|requested|taskbox|FAQ|placenta|help|template|recipes$|disambig|/|policy|manual of style|to do|index|table of contents', re.I)
    def uniq(folder, title):
        s = slug(title); used[folder, s] += 1
        return s if used[folder, s] == 1 else f'{s}-{used[folder, s]}'
    for p in pages:
        x = p['x']; title = p['t'].split(':', 1)[1]
        has = lambda n: re.search(r'\{\{\s*' + n + r'\s*(\||\}|\n)', x, re.I)
        body, m = wiki(x)
        base = {'title': title, 'source': wburl(p['t']), 'revision': int(p['rev']), 'license': LIC}
        if not has('ingredient[ _]summary') and not has('cuisine') and (has('recipe') or (re.search(r'(?im)^## ingredients?\b', body) and re.search(r'(?im)^## (?:procedures?|instructions?|directions?|method|preparation)\b', body))):
            ing, pro, il, g, f, al = assess(body, m); why = excluded(title, body, m, ing, pro, il)
            if why: bad.append((title, why)); continue
            cs = sorted({c for c in map(cuisine_of, m['nav'] + [c for c in m['cats'] if c.endswith(' recipes')]) if c})
            diets = [d for d in ('vegan', 'vegetarian') if any(c.lower() == d + ' recipes' for c in m['cats'])]
            s = uniq('r', title); path = f'recipes/{slug(title)[0]}/{s}.md'
            if bad_temps(body): f.append('temperature-mismatch'); temps.extend((title, q) for q in bad_temps(body))
            fm = {**base, 'cuisines': cs, 'category': m['summary'].get('category'), 'servings': m['summary'].get('servings') or m['summary'].get('yield'), 'time': m['summary'].get('time'),
                  'labelled': diets, 'allergens_found': al, 'quality': g, 'check': f, 'historical': m.get('historical')}
            w = ''.join(f'> **Warning (from the source):** {plain(q)}\n\n' for q in m['warnings'])
            write(OUT / path, front(fm) + f'# {title}\n\n' + w + body)
            rec.append({**{k: v for k, v in fm.items() if v not in (None, '', []) and k not in ('license', 'revision')}, 'file': path, 'ingredients': [re.sub(r'^\s*(?:- |1\. )', '', l).strip() for l in il]}); continue
        if title in DROP_PAGES: bad.append((title, DROP_PAGES[title])); continue
        if skip.search(title) or len(body) < 250: counts['skipped small or admin pages'] += 1; continue
        if has('cuisine') or re.search(r'cuisine', title, re.I):
            c = cuisine_of(title)
            if c: cwb[c].append((title, p, body)); continue
            fo = 'guides'
        elif has('ingredient[ _]summary') or has('ingredient'): fo = 'ingredients'
        elif has('technique'): fo = 'techniques'
        elif has('equipment'): fo = 'equipment'
        else: fo = 'guides'
        if re.search(r'canning|sprouting|cheesemaking|curing', title, re.I): bad.append((title, 'needs tested food safety guidance (rule S8)')); continue
        if bad_temps(body): base['check'] = ['temperature-mismatch']; temps.extend((title, q) for q in bad_temps(body))
        write(OUT / fo / (uniq(fo, title) + '.md'), front(base) + f'# {title}\n\n' + body); counts[fo] += 1
    # Wikipedia articles
    art = json.loads((CACHE / 'wp/articles.json').read_text())
    cwp = collections.defaultdict(list)
    def wpbody(a):
        t = re.sub(r'(?m)^(=+) (.+?) =+$', lambda m: '#' * len(m[1]) + ' ' + m[2], a['text'])
        t = re.sub(r'(?ms)^## (?:See also|References|Notes|External links|Further reading|Bibliography|Citations|Sources|Gallery)\s*\n.*?(?=^## |\Z)', '', t + '\n')
        for _ in range(3): t = re.sub(r'(?m)^(#+) [^\n]*\n\s*(?=^(#+) |\Z)', lambda m: '' if not m[2] or len(m[2]) <= len(m[1]) else m[0], t)
        return re.sub(r'\n{3,}', '\n\n', re.sub(r'(?m)^(#+ .*)$', r'\n\1\n', t)).strip()
    seen = set()
    for k, a in art.items():
        if a['title'] in seen: continue
        seen.add(a['title']); b = wpbody(a)
        if k.endswith('_cuisine'):
            n = k[:-8].replace('_', ' '); c = DEM.get(n.lower()) or {'Dominican Republic': 'dominican', 'Trinidad and Tobago': 'trinidadian', 'Hunan': 'chinese', 'Shandong': 'chinese', 'Fujian': 'chinese', 'Hong Kong': 'chinese'}.get(n)
            if c: cwp[c].append((a, b)); continue
        write(OUT / 'techniques' / (uniq('techniques', a['title'] + ' wikipedia') + '.md'), front({'title': a['title'], 'source': wpurl(a['title']), 'revision': a['rev'], 'license': LIC}) + f"# {a['title']}\n\n{b}"); counts['techniques'] += 1
    # spice mixtures, flavour bases and wild plants: one Wikipedia article per page
    for name, about in (('mixes', 'Spice mixtures and flavour bases'), ('wild', 'Wild herbs and weeds')):
        f, rows = CACHE / f'wp/{name}.json', []
        for asked, a in (json.loads(f.read_text()).items() if f.exists() else ()):
            if a['title'] in {t for t, _ in rows}: continue
            s = uniq(name, a['title']); rows.append((a['title'], s)); counts[name] += 1
            write(OUT / name / f'{s}.md', front({'title': a['title'], 'asked_for': asked.replace('_', ' '), 'source': wpurl(a['title']), 'revision': a['rev'], 'license': LIC}) + f"# {a['title']}\n\n{wpbody(a)}")
        write(OUT / name / 'README.md', f'# {about}\n\nTexts from Wikipedia, CC BY-SA 4.0.' + (' **Never eat a plant because of this page**: read [the safety rules](../../safety/README.md) first.' if name == 'wild' else '') + '\n\n' + '\n'.join(f'- [{t}]({s}.md)' for t, s in sorted(rows, key=lambda x: x[0].lower())))
    # dishes
    lab = json.loads((CACHE / 'wd/labels.json').read_text()); intro = json.loads((CACHE / 'wp/dishes.json').read_text())
    load = lambda n: json.loads((CACHE / f'wd/{n}.json').read_text()) if (CACHE / f'wd/{n}.json').exists() else []
    org, ingr = collections.defaultdict(set), collections.defaultdict(set)
    for r in load('origin'): org[r['d']['value']].add(r['cl']['value'])
    for r in load('ingr'): ingr[r['d']['value']].add(r['il']['value'])
    D = {}
    for r in lab:
        q = r['d']['value']
        if q in D: continue
        a = urllib.parse.unquote(r['a']['value'].split('/wiki/')[1]) if 'a' in r else None; w = intro.get(a) if a else None
        name, desc = r['l']['value'], r.get('desc', {}).get('value', '')
        if re.search(r'placenta|cannabis|\bband\b|\bfilm\b|\balbum\b|\bcompany\b|museum|in the collection of|object number|inventory number|dynasty', name + ' ' + desc, re.I): continue
        txt = re.sub(r'\s+', ' ', w['text']).strip() if w else ''
        ori = sorted(org[q]); cs = {CTRY[o.lower()] for o in ori if o.lower() in CTRY}
        if not cs: cs = {DEM[d] for d in DEM if len(d) > 2 and re.search(r'\b' + re.escape(d) + r'\b', (desc + ' ' + txt[:300]).lower())} if (desc or txt) else set()
        e = {'name': name, 'cuisines': sorted(cs), 'origin': ori, 'ingredients': sorted(ingr[q]), 'description': desc, 'about': txt[:1500], 'wikidata': q.rsplit('/', 1)[1]}
        if w: e['wikipedia'] = wpurl(w['title']); e['revision'] = w['rev']
        D[q] = {k: v for k, v in e.items() if v}
    dishes = sorted(D.values(), key=lambda e: e['name'].lower())
    useful = [d for d in dishes if d.get('about') or d.get('description')]
    (OUT / 'dishes').mkdir(parents=True, exist_ok=True)
    write(OUT / 'dishes/dishes.jsonl', '\n'.join(json.dumps(d, ensure_ascii=False) for d in useful))
    write(OUT / 'recipes/index.jsonl', '\n'.join(json.dumps(r, ensure_ascii=False) for r in sorted(rec, key=lambda r: r['file'])))
    # cuisine pages
    rows = []
    for c in sorted(CUIS):
        rs = sorted([r for r in rec if c in r.get('cuisines', [])], key=lambda r: r['title']); ds = [d for d in useful if c in d.get('cuisines', [])]
        if not (rs or ds or cwp[c] or cwb[c]): continue
        nm = c.replace('-', ' ').title(); t = [f'# {nm} cuisine\n']; src = []
        for a, b in cwp[c]:
            src.append(wpurl(a['title'])); t.append(f"## {a['title']} (Wikipedia)\n\nSource: [{a['title']}]({wpurl(a['title'])}), revision {a['rev']}, {LIC}, shortened.\n\n{demote(b)}\n")
        for ti, p, b in cwb[c]:
            src.append(wburl(p['t'])); t.append(f"## {ti} (Wikibooks)\n\nSource: [{ti}]({wburl(p['t'])}), revision {p['rev']}, {LIC}, converted.\n\n{demote(b)}\n")
        if rs: t.append(f'## Recipes in this catalogue ({len(rs)})\n\n' + '\n'.join(f"- [{r['title']}](../{r['file']}) ({r['quality']})" for r in rs) + '\n')
        if ds:
            def one(d):
                s = d.get('description') or re.split(r'(?<=[.])\s', d['about'])[0]; s = s[:200].replace('\n', ' ')
                n = f"[{d['name']}]({d['wikipedia']})" if d.get('wikipedia') else d['name']; return f'- **{n}**: {s}'
            t.append(f'## Dishes ({len(ds)})\n\nFrom Wikidata (CC0) and Wikipedia ({LIC}); longer texts are in `dishes/dishes.jsonl`.\n\n' + '\n'.join(map(one, ds)))
        write(OUT / f'cuisines/{c}.md', front({'title': nm + ' cuisine', 'sources': src, 'license': LIC}) + '\n'.join(t)); rows.append((c, nm, bool(src), len(rs), len(ds)))
    write(OUT / 'cuisines/README.md', '# Cuisines\n\nA recipe or dish can count for more than one cuisine.\n\n| Cuisine | Background text | Recipes | Dishes |\n|---|---|---|---|\n' + '\n'.join(f"| [{n}]({c}.md) | {'yes' if s else 'no'} | {r} | {d} |" for c, n, s, r, d in rows))
    # books
    B = {71395: ('A Guide to Modern Cookery', 'Auguste Escoffier', '1907', 'French sauces, stocks and classic dishes'), 65061: ('The Boston Cooking-School Cook Book', 'Fannie Merritt Farmer', '1896 and later', 'American home cooking with level measures'),
         9935: ("Woman's Institute Library of Cookery, vol. 1", "Woman's Institute", '1918 to 1923', 'Essentials, cereals, bread'), 9936: ("Woman's Institute Library of Cookery, vol. 2", "Woman's Institute", '1918 to 1923', 'Milk, butter, cheese, eggs, vegetables'),
         9937: ("Woman's Institute Library of Cookery, vol. 3", "Woman's Institute", '1918 to 1923', 'Soup, meat, poultry, fish'), 9938: ("Woman's Institute Library of Cookery, vol. 4", "Woman's Institute", '1918 to 1923', 'Salads, cold desserts, cakes, pastry'),
         9939: ("Woman's Institute Library of Cookery, vol. 5", "Woman's Institute", '1918 to 1923', 'Fruit, drinks, meal planning'), 69370: ('Leaves from our Tuscan Kitchen', 'Janet Ross', '1899', 'Vegetables the Tuscan way'),
         64339: ('Nieuw volledig Oost-Indisch kookboek', 'J. M. J. Catenius-van der Meijden', '1902', 'Indonesian and Dutch East Indies cooking, in Dutch'), 75027: ('La Cuisine Creole', 'Lafcadio Hearn', '1885', 'New Orleans Creole cooking'),
         76573: ('Chinese recipes', 'Nellie C. Wong', 'early 20th century', 'Chinese home cooking'), 25914: ('The Khaki Kook Book', 'Mary Kennedy Core', '1917', 'Indian cooking for a Western kitchen'),
         8102: ('The Forme of Cury', 'The master-cooks of King Richard II, edited by Samuel Pegge', 'about 1390, printed 1780', 'English court cooking of the Middle Ages, in Middle English'),
         26567: ('Le Viandier de Taillevent', 'Guillaume Tirel, called Taillevent', '14th century, old print', 'French court cooking of the Middle Ages, in old French')}
    br = []
    for i, (ti, au, yr, wh) in B.items():
        t = (CACHE / f'pg/{i}.txt').read_text(encoding='utf-8-sig').replace('\r', '')
        m = re.search(r'\*\*\* ?START OF[^\n]*\n(.*?)\*\*\* ?END OF', t, re.S); assert m, i
        t = re.sub(r'(?im)^.*(?:Project Gutenberg|Distributed Proofread|pgdp\.net).*$\n?', '', m[1]); t = re.sub(r'\n{4,}', '\n\n\n', t).strip()
        s = slug(ti); write(OUT / f'books/{s}.txt', f'{ti}\n{au}, {yr}\nPublic domain. Transcription: https://www.gutenberg.org/ebooks/{i}\nHISTORICAL TEXT: use for technique and flavour, never for food safety, canning, storage or health advice.\n\n{"=" * 70}\n\n{t}')
        br.append(f'| [{ti}]({s}.txt) | {au} | {yr} | {wh} | [{i}](https://www.gutenberg.org/ebooks/{i}) |')
    write(OUT / 'books/README.md', '# Public-domain cookbooks\n\nFull texts, with the Project Gutenberg header and licence text removed as its terms allow for public-domain works.\n\n**Old books: good for technique and flavour, not for safety.** Ignore their advice on canning, storage, doneness, health and feeding\nbabies or sick people. Some also use the language and views of their time.\n\n| Book | Author | Year | What | Source |\n|---|---|---|---|---|\n' + '\n'.join(br))
    write(OUT / 'excluded.md', f'# Left out on purpose\n\n{len(bad)} Wikibooks pages were left out by the build script.\n\n| Page | Why |\n|---|---|\n' + '\n'.join(f"| {a.replace('|', '/')} | {b.replace('|', '/')} |" for a, b in sorted(bad)))
    write(OUT / 'temperature-errors.md', '# Temperatures that do not match\n\nPlaces where a source gives °F and °C values that are not the same temperature. The source text is left as it is; the page has\nthe flag `temperature-mismatch`. For core temperatures always use [safety.md](safety.md).\n\n| Page | Text and the right value |\n|---|---|\n' + '\n'.join(f'| {a} | {b} |' for a, b in sorted(temps)))
    st = {'temperature_errors': len(temps), 'recipes': len(rec), 'quality': dict(collections.Counter(r['quality'] for r in rec)), 'recipes_with_cuisine': sum('cuisines' in r for r in rec), 'flags': dict(collections.Counter(f for r in rec for f in r.get('check', []))),
          'dishes': len(useful), 'dishes_with_text': sum('about' in d for d in useful), 'dishes_with_cuisine': sum('cuisines' in d for d in useful), 'cuisines': len(rows), 'cuisines_with_text': sum(r[2] for r in rows), 'books': len(br), 'left_out': len(bad), **counts}
    write(OUT / 'stats.json', json.dumps(st, indent=1)); print(json.dumps(st)); print('unhandled templates', unknown.most_common(40))
if __name__ == '__main__': main()
