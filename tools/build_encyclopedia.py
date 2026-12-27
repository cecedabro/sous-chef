#!/usr/bin/env python3
"""Write encyclopedia/ and safety/README.md from the data. Usage: python3 tools/build_encyclopedia.py   (after build_knowledge.py)

Never edit those files: change the data or engine/encyclopedia.py.
"""
import shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine.encyclopedia import Encyclopedia, table                       # noqa: E402
from engine.knowledge import Knowledge                                    # noqa: E402
from engine.methods import Methods                                        # noqa: E402
from engine.safety import Safety                                          # noqa: E402

OUT = ROOT/'encyclopedia'
MADE = '\n\n---\n*Built from the data by `tools/build_encyclopedia.py`. Do not edit.*'
SENSES = ('sweet', 'sour', 'bitter', 'umami', 'salt', 'fat')
NUTRIENTS = {'Protein': 'protein', 'Fibre': 'fibre', 'Iron': 'iron', 'Calcium': 'calcium', 'Magnesium': 'magnesium', 'Zinc': 'zinc', 'Iodine': 'iodine', 'Vitamin C': 'vitamin-c', 'Folate (B9)': 'folate', 'Vitamin B12': 'vitamin-b12', 'Vitamin D': 'vitamin-d'}

def write(path, text): path.parent.mkdir(parents=True, exist_ok=True); path.write_text(text.rstrip() + MADE + '\n', encoding='utf-8')

def safety_sheet(s, k):
    src = lambda r: ', '.join(f"[{s.sources[x]['who']}]({s.sources[x]['url']})" for x in r['sources'])
    who = lambda r: ', '.join(k.names.get(i, i.removeprefix('group:')) for i in r['applies_to'])
    R = s.rules; out = ['# Safety sheet', '', 'This page wins over every recipe, article, old book and AI idea. The rules come from Dutch and European official sources. They are in',
        '[rules.yaml](rules.yaml), with every source in [sources.yaml](sources.yaml). **Not listed means unknown, not safe.** Home advice, not a rule book for a restaurant.', '',
        '## Core temperatures', '', 'Measure in the middle of the thickest part, away from bone.', '']
    out += [table(('Food', 'At least', 'Note', 'Source'), [(who(r), f"**{r['min_c']} °C**", f"rosé, one whole piece. Pregnant, very young, old or ill: {r['vulnerable_min_c']} °C" if r.get('exception') else '', src(r)) for r in R['core_temperature']]), '',
        'Cured, smoked or cooked in advance (' + ', '.join(k.names[i] for i in R['follow_the_label']) + '): follow the label.', '', '## Heat it, and look at the sign', '', 'I found no official temperature for these.', '',
        table(('Food', 'Done when', 'Source'), [(who(r), r['sign'], src(r)) for r in R['cook_through']]), '', '## Dried beans', '']
    out += [f"{who(r)}: soak at least {r['soak_hours']} hours, throw the water away, **boil** in fresh water for {r['boil_minutes']} minutes. {r['note']} Source: {src(r)}." for r in R['boil_dried']]
    out += ['', '## Raw fish', '', *(f"Frozen first: {r['freeze']}. {r['note']} Source: {src(r)}." for r in R['raw_fish']), '', '## Pregnant, very young, old or ill', '', *(f"- {who(r)}: {r.get('text') or 'not ' + r['avoid']} ({src(r)})" for r in R['vulnerable']),
        '', '## Good to know', '', *(f"- **{who(r)}**: {r['text']} ({src(r)})" for r in R['warn']), '', 'A risk, but no official rule found yet: ' + ', '.join(k.names[i] for i in R['no_rule_yet']) + '.',
        '', '## Keeping food', '', *(f"- {r['text']} ({src(r)})" for r in R['storage']), '', '## Picked yourself', '', *(f"- {r['text']} ({src(r)})" for r in R['wild']), *(f"- **{who(r)}** is mistaken for {r['danger']}. {r.get('tell', '')} ({src(r)})" for r in R['look_alike']), *(f"- **{who(r)}**: {r['text']} ({src(r)})" for r in R['needs_heat']),
        '', 'The app never suggests:', '', *(f"- {r['name']}: {r['why']} ({src(r)})" for r in R['never_suggest']), '', '## Allergens', '', f"The 14 allergens of [EU law]({s.sources['eu-allergens']['url']}). The app says *contains* or *unknown*, never *free from*: our list is an unchecked draft and packets differ.", '',
        '## All sources', '', table(('Who', 'What', 'Kind', 'Read on'), [(x['who'], f"[{x['title']}]({x['url']})", x['kind'], x['read']) for x in s.sources.values()])]
    write(ROOT/'safety/README.md', '\n'.join(out))

def main():
    k = Knowledge(); s = Safety(k); m = Methods(); e = Encyclopedia(k, s, m)
    if OUT.exists(): shutil.rmtree(OUT)
    for i in k.names: write(OUT/f'ingredients/{i}.md', e.ingredient(i))
    for x in k.mixes.values(): write(OUT/f'mixes/{x.id.replace("/", "-")}.md', e.mix_page(x))
    write(OUT/'mixes/README.md', e.mixes_index())
    for c in k.cuisines: write(OUT/f'cuisines/{c}.md', e.cuisine_page(c))
    known = lambda c: ', '.join(e.ing(i) for i, _, _ in e.known_for(c))
    write(OUT/'cuisines/world.md', f'# {len(k.world)} cuisines of the world\n\nWhat the article about each cuisine names often, and the other articles seldom. Counted by [world.py](../../pipeline/world.py).\n\n| Cuisine | Known for |\n|---|---|\n' + '\n'.join(f'| [{title}](../../{file}) | {known(c)} |' for c, (title, file, _) in k.world.items()))
    write(OUT/'cuisines/README.md', '# Cuisines\n\nOnly cuisines with at least 25 recipes, because fewer say too little.\n\n' + table(('Cuisine', 'Recipes', 'Spices and herbs that stand out'), [(f'[{c}]({c}.md)', len(r), ', '.join(k.names[i] for _, i, _ in e.signature(c, ('spice', 'herb'), 6))) for c, r in sorted(k.cuisines.items())]))
    for x in m.all: write(OUT/f'methods/{x}.md', e.method_page(x))
    write(OUT/'methods/README.md', '# Methods\n\n' + table(('Method', 'Heat'), [(f'[{x}]({x}.md)', v['heat']) for x, v in m.all.items()]))
    groups = {}
    for i, g in k.group.items(): groups.setdefault(g, []).append(i)
    write(OUT/'ingredients/README.md', f'# Ingredients ({len(k.names)})\n\n' + '\n\n'.join(f'## {g}\n\n' + ', '.join(f'[{k.names[i]}]({i}.md)' for i in sorted(v)) for g, v in groups.items()))
    write(OUT/'wild/README.md', '\n'.join(['# Wild herbs and weeds', '', '**Only eat a plant when you are completely sure which one it is.** An app, a photo or a smell is not enough. Read [the safety sheet](../../safety/README.md#picked-yourself) first.', '',
        'Which plants are in this list and which part is eaten is a draft by the AI, with the Wikipedia article next to it. It is a list to learn from, not a permit to pick.', '',
        table(('Plant', 'Dutch', 'Latin', 'Weed', 'Part', 'Warning'), [(f'[{k.names[i]}](../ingredients/{i}.md)', k.dutch[i], e.article(w['article']), 'yes' if w['weed'] else '', w['part'], '; '.join(['mistaken for ' + r['danger'] for r in s.find('look_alike', i)] + [r['text'] for r in s.find('needs_heat', i)])) for i, w in e.wild.items()]),
        '', '## Never suggested', '', *(f"- **{r['name']}**: {r['why']}" for r in s.rules['never_suggest']), '', 'Articles: [catalogue/wild](../../catalogue/wild/README.md).']))
    def strongest(sense):
        best = {}
        for i in k.names:
            for t in k.tastes(i):
                if t.sense == sense and t.score > best.get(i, (0,))[0]: best[i] = (t.score, t.state)
        return ', '.join(f'[{k.names[i]}](../ingredients/{i}.md) ({v:.0f}, {st})' for i, (v, st) in sorted(best.items(), key=lambda x: -x[1][0])[:15])
    tasted = sum(bool(k.tastes(i)) for i in k.names)
    write(OUT/'taste/README.md', f'# Taste\n\nThe strongest of our ingredients for each taste, 0 to 100, tasted by a trained Dutch panel ([source](../../data/sources/dutch-taste-database/source.yaml)). Only {tasted} ingredients were tested.\n\n' + '\n\n'.join(f'## {x}\n\n{strongest(x)}' for x in SENSES)
        + '\n\n## What to do with it\n\nToo salty, too sour, too rich, flat: the rules and how sure we are of them are in [what makes a great cook](../../docs/01-what-makes-a-great-cook.md). The tastes of a dish are **not** the average of its ingredients: we tested that, see [the sandbox](../../docs/07-sandbox.md).')
    rows = {i: n for i in k.names if (n := k.nutrition(i)) and n.note == 'same food' and k.group[i] not in ('spice', 'herb', 'baking and sweet')}
    def richest(n): return ', '.join(f'[{k.names[i]}](../ingredients/{i}.md) ({v[1]:g} {v[2]})' for i, v in sorted(((i, x.values[n]) for i, x in rows.items() if n in x.values), key=lambda x: -x[1][1])[:12])
    write(OUT/'nutrition/README.md', '# Nutrition\n\nThe richest of our ingredients per 100 g, herbs, spices and baking goods left out. Per 100 g is not per portion. From seven national food tables; the page of each ingredient says which one ([sources](../../data/README.md)).\n\n' + '\n\n'.join(f'## {t}\n\n{richest(n)}' for t, n in NUTRIENTS.items()))
    have = sum(k.nutrition(i) is not None for i in k.names)
    write(OUT/'README.md', '\n'.join(['# Encyclopedia', '', 'Everything the data knows, linked together. No page is written by an AI: a script counts, and every number says where it comes from. The lists underneath (ingredient names, links to the tables, wild plants) are AI drafts and can contain mistakes.', '',
        table(('Start here', 'What'), [(f'[Spice mixes and flavour bases](mixes/README.md)', f'{len(k.mixes)} mixes: what is in them, what returns, which look alike'), ('[Ingredients](ingredients/README.md)', f'{len(k.names)} pages: what goes with it, in threes, taste, safety, nutrition ({have} known), cuisines, recipes'), ('[Wild herbs and weeds](wild/README.md)', f'{len(e.wild)} plants, with warnings'),
            ('[Cuisines](cuisines/README.md)', f'{len(k.cuisines)} cuisines: signature spices, combinations, methods'), ('[Methods](methods/README.md)', f'{len(m.all)} ways to treat food'), ('[Taste](taste/README.md)', 'The strongest foods per taste'), ('[Nutrition](nutrition/README.md)', 'The richest foods per nutrient'), ('[Safety](../safety/README.md)', 'Temperatures, beans, raw fish, picking wild plants')]), '',
        'How to read "goes with": it counts what cooks combine. That is evidence, not a promise that you will like it.']))
    safety_sheet(s, k); print(f'{len(list(OUT.rglob("*.md")))} pages')

if __name__ == '__main__': main()
