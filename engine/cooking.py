"""Cooking rules: advice, never "forbidden". One function per rule in knowledge/cooking-rules.yaml, with the same name."""
from pathlib import Path
import yaml
from .baking import WET, dough, is_flour
from .recipe import Finding

RULES = yaml.safe_load((Path(__file__).resolve().parent.parent/'knowledge/cooking-rules.yaml').read_text(encoding='utf-8'))
LISTS = {name: set(items) for name, items in RULES.pop('lists').items()}
LONG = 10                       # minutes of heat after which a fragile flavour is mostly gone. Craft, not measured
TOUGH_MINUTES = 120
FOOD_THAT_BROWNS = ('meat', 'fish')

def dry_before_browning(k, r):
    for s in r.steps.values():
        if s.goal not in ('brown', 'crisp') or r.heat[s.id] != 'dry': continue
        wet = [u.item for u in r.raw(s.id) if k.group[u.item] in FOOD_THAT_BROWNS and u.state in ('raw', None)]
        dried = any(r.steps[x].method == 'dry' for x in r.before(s.id)) or LISTS['dry_coating'] & {u.item for u in r.raw(s.id)}
        cooked_before = any(r.heat[x] == 'dry' for x in r.before(s.id) - {s.id})
        for i in dict.fromkeys(wet):
            if not dried and not cooked_before: yield f'step "{s.id}": {k.names[i]} is not dried before it has to go {s.goal}'

def browning_needs_dry_heat(k, r):
    for s in r.steps.values():
        if s.goal in ('brown', 'crisp') and r.heat[s.id] == 'wet': yield f'step "{s.id}": to {s.method} does not make it {s.goal}'

def fragile_flavours_last(k, r):
    for s in r.steps.values():
        for u in s.uses:
            hot = r.hot_with(s.id)
            if u.item in LISTS['fragile'] and u.state != 'dried' and sum(x.minutes or 0 for x in hot) >= LONG:
                yield f'{k.names[u.item]} is heated for {sum(x.minutes or 0 for x in hot):g} minutes. Keep some for the end'

def crisp_stays_dry(k, r):
    for s in r.steps.values():
        if s.goal == 'crisp':
            for later in r.after(s.id):
                if r.heat[later.id] == 'wet': yield f'step "{later.id}" makes "{s.id}" soft again'

def tough_cuts_need_time(k, r):
    for i in r.ingredients:
        for s, _ in r.uses_of(i):
            hot = r.hot_with(s.id)
            if i in LISTS['tough'] and hot and all(x.minutes is not None for x in hot) and sum(x.minutes for x in hot) < TOUGH_MINUTES:
                yield f'{k.names[i]} gets {sum(x.minutes for x in hot):g} minutes, count on at least {TOUGH_MINUTES}'

def say_when_done(k, r):
    for s in r.steps.values():
        if r.heat[s.id] != 'none' and not s.done_when and s.core_c is None: yield f'step "{s.id}" does not say when it is done'

def salt_fat_acid(k, r):
    if not any(k.group[i] in ('meat', 'fish') for i in r.ingredients): return       # we only know for sure that it is savoury with meat or fish
    have = {f for i in r.ingredients for f in k.family(i)}
    for what, name in (('salty', 'salt'), ('fat', 'fat'), ('acid', 'acid')):
        if not have & LISTS[what] and not (what == 'fat' and any('oil' in i for i in have)): yield f'nothing gives {name}. On purpose?'

def yeast_dough_must_rise(k, r):
    if not any('yeast' in k.family(i) or i == 'sourdough-starter' for i in r.ingredients): return
    for s in r.steps.values():
        if s.method == 'bake' and any(is_flour(k, u.item) for u in r.raw(s.id)) and not any(r.steps[x].method in ('rest', 'chill') for x in r.before(s.id)): yield f'step "{s.id}": the dough never rises before it is baked'

def water_in_dough(k, r):
    d = dough(k, r)
    if not d or d.missing and any(k.group[i] in WET for i in d.missing) or not any('yeast' in k.family(i) or i == 'sourdough-starter' for i in r.ingredients): return
    if not 60 <= d.all_water <= 75: yield f'{d.all_water:.0f}% water. {"Expect a firm dough and a fine crumb" if d.all_water < 60 else "Expect a sticky dough and big holes"}'

def check(k, recipe):
    out = []
    for name, rule in RULES.items():
        out += [Finding('advice', text, (rule['text'], f"rule {rule['source']}, grade {rule['grade']}, {rule.get('file', 'docs/01-what-makes-a-great-cook.md')}")) for text in globals()[name](k, recipe)]
    return out
