#!/usr/bin/env python3
"""Download the open sources for the catalogue. Standard library only. Usage: fetch_sources.py CACHE_DIR [step ...]

Run it again to continue: finished parts are kept. One request at a time, and it waits when a site asks for that.
"""
import bz2, hashlib, json, sys, time, urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

C = Path(sys.argv[1]); UA = {'User-Agent': 'CookbookCatalogueBot/0.1 (generic research client)'}
CUISINES = '''French Italian Spanish Portuguese Greek Turkish Dutch Belgian German Austrian Swiss British Irish Scottish Danish Swedish Norwegian Finnish Icelandic Polish Czech Hungarian Romanian Bulgarian Serbian Croatian Ukrainian Russian Georgian Armenian Azerbaijani Lebanese Syrian Palestinian Israeli Jordanian Iraqi Iranian Yemeni Saudi_Arabian Egyptian Moroccan Algerian Tunisian Libyan Ethiopian Eritrean Somali Kenyan Tanzanian Ugandan Nigerian Ghanaian Senegalese Ivorian Cameroonian Congolese Angolan Mozambican South_African Malagasy Indian Punjabi South_Indian Bengali Gujarati Goan Kashmiri Pakistani Bangladeshi Sri_Lankan Nepalese Afghan Uzbek Kazakh Mongolian Tibetan Chinese Cantonese Sichuan Hunan Shandong Fujian Taiwanese Hong_Kong Japanese Korean Vietnamese Thai Lao Cambodian Burmese Malaysian Singaporean Indonesian Javanese Padang Balinese Filipino Mexican Guatemalan Salvadoran Cuban Jamaican Haitian Puerto_Rican Dominican_Republic Trinidad_and_Tobago Surinamese Colombian Venezuelan Ecuadorian Peruvian Bolivian Brazilian Argentine Chilean Uruguayan Paraguayan American Tex-Mex Louisiana_Creole Cajun Hawaiian Canadian Australian New_Zealand Jewish Sephardic_Jewish Ashkenazi_Jewish'''.split()
TOPICS = '''Outline_of_food_preparation Maillard_reaction Caramelization Umami Taste Seasoning Stock_(food) Mother_sauce Emulsion Roux Mirepoix Sofrito Braising Roasting Sautéing Stir_frying Deep_frying Shallow_frying Grilling Steaming Boiling Simmering Poaching_(cooking) Baking Blanching_(cooking) Confit Sous_vide Smoking_(cooking) Curing_(food_preservation) Pickling Fermentation_in_food_processing Marination Brining Deglazing_(cooking) Reduction_(cooking) Bread Sourdough Leavening_agent Pastry Gluten Custard Meringue Egg_as_food Rice Pasta Noodle Legume Spice Herb List_of_culinary_herbs_and_spices Spice_mix Salt Cooking_oil Smoke_point Starch Thickening_agent Knife Doneness Food_safety Food_allergy'''.split()
BOOKS = [71395, 65061, 9935, 9936, 9937, 9938, 9939, 69370, 64339, 75027, 76573, 25914, 8102, 26567]
MIX_CATEGORIES = ['Herb and spice mixtures', 'Masalas']
MIXES = '''Curry_paste Epis Sofrito Mirepoix Holy_trinity_(cooking) Suppengrün Włoszczyzna Recaudo Refogado Adobo Teriyaki Chimichurri Pesto Gremolata Pistou Zhug Mole_(sauce) Gochujang Doubanjiang Sambal Nam_phrik Tempering_(spices) Dashi Garum'''.split()
DISH = '?d wdt:P31/wdt:P279* wd:Q746549 .'
SPARQL = {
    'labels': 'SELECT ?d ?l ?desc ?a WHERE {' + DISH + ' ?d rdfs:label ?l. FILTER(lang(?l)="en") OPTIONAL{?d schema:description ?desc. FILTER(lang(?desc)="en")} OPTIONAL{?a schema:about ?d; schema:isPartOf <https://en.wikipedia.org/>}}',
    'origin': 'SELECT ?d ?cl WHERE {' + DISH + ' VALUES ?p {wdt:P495 wdt:P2012 wdt:P361} ?d ?p ?c. ?c rdfs:label ?cl. FILTER(lang(?cl)="en")}',
    'ingr': 'SELECT ?d ?il WHERE {' + DISH + ' ?d wdt:P527|wdt:P186 ?i. ?i rdfs:label ?il. FILTER(lang(?il)="en")}'}

def get(url, accept=None, tries=6):
    for a in range(tries):
        try:
            return urllib.request.urlopen(urllib.request.Request(url, headers={**UA, **({'Accept': accept} if accept else {})}), timeout=70).read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503): raise
            w = e.headers.get('Retry-After', ''); time.sleep(max(int(w) if w.isdigit() else 60, 15) * (a + 1))
        except (urllib.error.URLError, TimeoutError): time.sleep(15)
    raise SystemExit(f'gave up on {url[:120]}; run again later')
def save(p, d): p.parent.mkdir(parents=True, exist_ok=True); p.write_text(json.dumps(d, ensure_ascii=False))

def wikibooks():
    if (C / 'wb.json').exists(): return
    b = 'https://dumps.wikimedia.org/enwikibooks/latest/enwikibooks-latest-'; f = C / 'wb.xml.bz2'
    with urllib.request.urlopen(urllib.request.Request(b + 'pages-articles.xml.bz2', headers=UA)) as r, f.open('wb') as o:
        while chunk := r.read(1 << 20): o.write(chunk)
    want = next(l.split()[0] for l in get(b + 'sha1sums.txt').decode().splitlines() if l.endswith('pages-articles.xml.bz2'))
    if hashlib.sha1(f.read_bytes()).hexdigest() != want: raise SystemExit('dump checksum is wrong; run again')
    P, R = [], {}
    with bz2.open(f) as h:
        for _, e in ET.iterparse(h):
            if not e.tag.endswith('}page'): continue
            q = e.tag[:-4]
            if e.findtext(q + 'ns') == '102':
                t, r, v = e.findtext(q + 'title'), e.find(q + 'redirect'), e.find(q + 'revision')
                if r is not None: R[t] = r.get('title')
                else: P.append({'t': t, 'rev': v.findtext(q + 'id'), 'ts': v.findtext(q + 'timestamp'), 'x': v.findtext(q + 'text') or ''})
            e.clear()
    save(C / 'wb.json', {'p': P, 'r': R}); f.unlink()

def wikidata():
    for n, s in SPARQL.items():
        if (C / f'wd/{n}.json').exists(): continue
        d = json.loads(get('https://query.wikidata.org/sparql?' + urllib.parse.urlencode({'query': s}), 'application/json'))
        save(C / f'wd/{n}.json', d['results']['bindings']); time.sleep(65)

def api(**p):
    q = {'action': 'query', 'format': 'json', 'formatversion': 2, 'redirects': 1, 'maxlag': 5, 'prop': 'extracts|info', 'explaintext': 1, **p}
    for _ in range(10):
        d = json.loads(get('https://en.wikipedia.org/w/api.php?' + urllib.parse.urlencode(q)))
        time.sleep(3)
        if 'error' not in d: return d['query']
        time.sleep(10)
    raise SystemExit('Wikipedia is busy; run again later')

def wikipedia():
    f = C / 'wp/articles.json'; A = json.loads(f.read_text()) if f.exists() else {}
    for t in [c + '_cuisine' for c in CUISINES] + TOPICS:
        if t in A: continue
        p = api(titles=t, exsectionformat='wiki')['pages'][0]
        if p.get('extract'): A[t] = {'title': p['title'], 'rev': p['lastrevid'], 'text': p['extract']}; save(f, A)
        else: print('no article:', t)
    f = C / 'wp/dishes.json'; I = json.loads(f.read_text()) if f.exists() else {}
    L = json.loads((C / 'wd/labels.json').read_text())
    T = sorted({urllib.parse.unquote(x['a']['value'].split('/wiki/')[1]) for x in L if 'a' in x} - I.keys())
    for i in range(0, len(T), 20):
        d = api(titles='|'.join(T[i:i + 20]), exintro=1, exlimit=20)
        m = {x['from']: x['to'] for x in d.get('normalized', []) + d.get('redirects', [])}; pg = {p['title']: p for p in d['pages']}
        for t in T[i:i + 20]:
            k = t.replace('_', ' ')
            for _ in range(3): k = m.get(k, k)
            if pg.get(k, {}).get('extract'): p = pg[k]; I[t] = {'title': p['title'], 'rev': p['lastrevid'], 'text': p['extract']}
        save(f, I)

def mixes():
    """Spice mixtures and flavour bases: everything in two Wikipedia categories, plus a short list of our own."""
    f = C / 'wp/mixes.json'; A = json.loads(f.read_text()) if f.exists() else {}; T = list(MIXES)
    for c in MIX_CATEGORIES:
        d = json.loads(get('https://en.wikipedia.org/w/api.php?' + urllib.parse.urlencode({'action': 'query', 'format': 'json', 'formatversion': 2, 'list': 'categorymembers', 'cmtitle': 'Category:' + c, 'cmlimit': 500, 'cmnamespace': 0})))
        T += [x['title'] for x in d['query']['categorymembers']]
    for t in dict.fromkeys(x.replace('_', ' ') for x in T):
        if t in A: continue
        p = api(titles=t, exsectionformat='wiki')['pages'][0]
        if p.get('extract'): A[t] = {'title': p['title'], 'rev': p['lastrevid'], 'text': p['extract']}; save(f, A)
        else: print('no article:', t)

# Wild herbs and weeds that people in and around the Netherlands eat. The name of the Wikipedia article.
WILD = '''Urtica_dioica Taraxacum_officinale Aegopodium_podagraria Stellaria_media Glechoma_hederacea Alliaria_petiolata Allium_ursinum Allium_vineale Allium_paradoxum Plantago_lanceolata Plantago_major
Portulaca_oleracea Claytonia_perfoliata Chenopodium_album Galinsoga_parviflora Rumex_acetosa Rumex_acetosella Oxalis_acetosella Bellis_perennis Achillea_millefolium Artemisia_vulgaris Tanacetum_vulgare Cardamine_hirsuta Cardamine_pratensis
Capsella_bursa-pastoris Lamium_album Lamium_purpureum Galium_aparine Galium_odoratum Trifolium_pratense Malva_sylvestris Epilobium_angustifolium Filipendula_ulmaria Sambucus_nigra Rosa_canina Rosa_rugosa Rubus_fruticosus Prunus_spinosa
Crataegus_monogyna Hippophae_rhamnoides Sorbus_aucuparia Castanea_sativa Corylus_avellana Fagus_sylvatica Tilia Salicornia_europaea Crambe_maritima Beta_vulgaris_subsp._maritima Tripolium_pannonicum Humulus_lupulus Arctium_lappa
Heracleum_sphondylium Reynoutria_japonica Mentha_aquatica Thymus_serpyllum Origanum_vulgare Tragopogon_pratensis Cichorium_intybus Sonchus_oleraceus Lapsana_communis Symphytum_officinale Borago_officinalis Sanguisorba_minor Viola_odorata
Rumex_patientia Mentha_arvensis Galium_verum Oenothera_biennis Halimione_portulacoides Plantago_maritima Malus_sylvestris Foraging'''.split()
def wild():
    f = C / 'wp/wild.json'; A = json.loads(f.read_text()) if f.exists() else {}
    for t in WILD:
        if t in A: continue
        p = api(titles=t.replace('_', ' '), exsectionformat='wiki')['pages'][0]
        if p.get('extract'): A[t] = {'title': p['title'], 'rev': p['lastrevid'], 'text': p['extract']}; save(f, A)
        else: print('no article:', t)

def books():
    (C / 'pg').mkdir(parents=True, exist_ok=True)
    for i in BOOKS:
        f = C / f'pg/{i}.txt'
        if not f.exists(): f.write_bytes(get(f'https://www.gutenberg.org/cache/epub/{i}/pg{i}.txt')); time.sleep(2)

C.mkdir(parents=True, exist_ok=True)
for step in (wikibooks, wikidata, books, wikipedia, mixes, wild):
    if len(sys.argv) < 3 or step.__name__ in sys.argv[2:]: print(step.__name__, flush=True); step()
