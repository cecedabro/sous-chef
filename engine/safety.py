"""Is it safe? The rules are in safety/rules.yaml and come from official Dutch and European sources.

No rule found gives "unknown", never "safe". The strictest rule counts, unless the source itself makes an exception.
"""
import re
from pathlib import Path
import yaml
from .recipe import Finding

FOLDER = Path(__file__).resolve().parent.parent/'safety'

class Safety:
    def __init__(self, k):
        self.k = k
        self.rules = yaml.safe_load((FOLDER/'rules.yaml').read_text(encoding='utf-8'))
        self.sources = yaml.safe_load((FOLDER/'sources.yaml').read_text(encoding='utf-8'))

    def cite(self, rule): return tuple(f"source: {s['who']}, {s['title']} ({s['kind']}, read {s['read']}): {s['url']}" for s in (self.sources[x] for x in rule['sources']))
    def find(self, kind, ingredient):
        """All rules of this kind for the ingredient, its family and its group."""
        line = {*self.k.family(ingredient), 'group:' + self.k.group[ingredient]}
        return [r for r in self.rules[kind] if line & set(r['applies_to']) and ingredient not in r.get('not_for', ())]
    def why(self, ingredient, rule):
        hit = [f for f in self.k.family(ingredient) if f in rule['applies_to']]
        name = self.k.names[ingredient]
        if not hit: return (f'{name} is {self.k.group[ingredient]}',)
        return (f'{name} is a kind of {self.k.names[hit[0]]}',) if hit[0] != ingredient else ()

    def core_temperature(self, ingredient, vulnerable=False):
        """-> (degrees, rule) or None"""
        if ingredient in self.rules['follow_the_label']: return None
        found = self.find('core_temperature', ingredient)
        special = [r for r in found if r.get('exception')]
        need = lambda r: r.get('vulnerable_min_c', r['min_c']) if vulnerable else r['min_c']
        best = max(special or found, key=need, default=None)
        return (need(best), best) if best else None

    def advice(self, ingredient, vulnerable=False, line='', heat=True, raw=True):
        """Every rule about this ingredient as [(what to do, sources)], for a page. line: the words of the recipe, "2 tins of beans". raw: may it be eaten raw here?"""
        out, name, tinned = [], self.k.names[ingredient], bool(re.search(r'(?i)\b(?:tins?|cans?|canned|tinned|jars?|cooked|blik(?:jes?)?|potjes?|gekookte?)\b', line)) or 'canned' in ingredient
        if ingredient in self.rules['no_rule_yet']: out.append((f'{name}: there is a risk, but we found no official rule yet. Look it up before you use it', ()))
        core = self.core_temperature(ingredient, vulnerable) if heat else None
        if core: out.append((f'{name}: {core[0]} °C in the middle', self.cite(core[1])))
        for r in self.find('cook_through', ingredient): out.append((f"{name}: {r['sign']}", self.cite(r)))
        for r in self.find('needs_heat', ingredient): out.append((f"{name}: {r['text'][0].lower()}{r['text'][1:]}", self.cite(r)))
        for r in self.find('warn', ingredient) if not line else [r for r in self.find('warn', ingredient) if not r.get('not_in_dishes')]: out.append((f"{name}: {r['text'][0].lower()}{r['text'][1:]}", self.cite(r)))
        if not tinned:
            for r in self.find('raw_fish', ingredient) if raw else ():
                if ingredient not in self.rules['follow_the_label']: out.append((f"{name}, if you eat it raw or half raw: freeze it first, {r['freeze']}", self.cite(r)))
            for r in self.find('boil_dried', ingredient): out.append((f"{'' if re.search(r'(?i)dr(?:y|ied)|gedroogd', line) else 'if they are '}dried {name}: soak {r['soak_hours']} hours, new water, boil {r['boil_minutes']} minutes", self.cite(r)))
        for r in self.find('look_alike', ingredient): out.append((f"{name}, picked yourself: it is mistaken for {r['danger']}. {r.get('tell', '')}".strip(), self.cite(r)))
        if vulnerable:
            for r in self.find('vulnerable', ingredient): out.append((f"{name}: {r['text']}" if 'text' in r else f"{name}: not {r['avoid']}", self.cite(r)))
        return out

    def leave_out(self, ingredient):
        """Never propose this to somebody who is pregnant or otherwise vulnerable"""
        return any(r.get('never') for r in self.find('vulnerable', ingredient))

    def check(self, recipe, vulnerable=False):
        """One finding for every ingredient that needs care."""
        out = []
        for i in recipe.ingredients:
            for step, use in recipe.uses_of(i):
                if use.state in ('cooked', 'tinned'): continue
                hot = recipe.hot_with(step.id)
                for one in (self._core, self._through, self._dried, self._wild): out += one(i, use, hot, vulnerable)
        return list(dict.fromkeys(out))

    def _core(self, i, use, hot, vulnerable):
        name = self.k.names[i]
        if i in self.rules['follow_the_label']: return [Finding('unknown', f'{name}: cured, smoked or cooked in advance. Follow the label', ('safety/rules.yaml, follow_the_label',))]
        if i in self.rules['no_rule_yet']: return [Finding('unknown', f'{name}: we have no official rule for this yet. Look it up before you use it', ('safety/rules.yaml, no_rule_yet',))]
        got = self.core_temperature(i, vulnerable)
        if not got: return []
        need, rule = got; because = (*self.why(i, rule), f'at least {need} °C in the middle', *self.cite(rule))
        if not hot:
            raw = self.find('raw_fish', i)
            extra = tuple(f"eaten raw, it must have been frozen: {r['freeze']}. {r['note']}" for r in raw) + tuple(c for r in raw for c in self.cite(r))
            return [Finding('problem', f'{name} is never heated', because + extra)]
        measured = [s.core_c for s in hot if s.core_c is not None]
        if measured: return [Finding('ok' if max(measured) >= need else 'problem', f'{name}: {max(measured)} °C planned inside, at least {need} °C needed', because)]
        known = [s.heat_c for s in hot]
        if None not in known and max(known) < need: return [Finding('problem', f'{name}: the heat is {max(known)} °C, so the inside never reaches {need} °C', because)]
        return [Finding('unknown', f'{name}: the recipe gives no temperature inside. Measure at least {need} °C in step "{hot[-1].id}"', because)]

    def _through(self, i, use, hot, vulnerable):
        return [Finding('unknown' if hot else 'problem', f"{self.k.names[i]}: {'check that it is ' if hot else 'is never heated. It should be: '}{r['sign']}", (*self.why(i, r), *self.cite(r))) for r in self.find('cook_through', i)]

    def _dried(self, i, use, hot, vulnerable):
        out = []
        for r in self.find('boil_dried', i):
            because = (*self.why(i, r), f"soak {r['soak_hours']} hours, new water, boil {r['boil_minutes']} minutes. {r['note']}", *self.cite(r)); name = self.k.names[i]
            boiled = [s for s in hot if s.method == 'boil']
            if use.state is None: out.append(Finding('unknown', f'{name}: dried or from a tin? Dried ones must be boiled first', because))
            elif any((s.minutes or 0) >= r['boil_minutes'] for s in boiled): out.append(Finding('ok', f'{name}: boiled long enough', because))
            elif any(s.minutes is None for s in boiled): out.append(Finding('unknown', f"{name}: the recipe does not say how long it boils. It needs {r['boil_minutes']} minutes", because))
            else: out.append(Finding('problem', f"{name}: not boiled for {r['boil_minutes']} minutes", because))
        return out

    def _wild(self, i, use, hot, vulnerable):
        name = self.k.names[i]; out = []
        for r in self.find('look_alike', i):
            if self.k.group[i] == 'wild plant' or use.state == 'wild': out.append(Finding('unknown', f"{name}: be completely sure. It is mistaken for {r['danger']}", ((r['tell'],) if 'tell' in r else ()) + self.cite(r)))
        for r in self.find('needs_heat', i): out.append(Finding('ok' if hot else 'problem', f"{name}: {'heated' if hot else 'not heated'}", (r['text'], *self.cite(r))))
        if self.k.group[i] == 'wild plant' and not out: out.append(Finding('unknown', f'{name}: picked yourself? Be completely sure which plant it is', (self.rules['wild'][0]['text'], *self.cite(self.rules['wild'][0]))))
        return out

    def allergy(self, recipe, allergen):
        """contains or unknown. Never "free from": the allergen list is an unchecked draft, and packets differ."""
        found = [(i, level) for i in recipe.ingredients for a, level in self.k.allergens(i) if a == allergen]
        src = self.cite({'sources': ['eu-allergens']})
        if any(l == 'contains' for _, l in found): return Finding('problem', f'Contains {allergen}', tuple(f'{self.k.names[i]}: {l.replace("_", " ")} {allergen}' for i, l in found) + src)
        return Finding('unknown', f'No {allergen} found, but that is no proof. Read the labels', tuple(f'{self.k.names[i]}: may contain {allergen}' for i, _ in found) + ('our allergen list is a draft that nobody has checked yet',) + src)
