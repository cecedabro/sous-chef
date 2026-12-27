"""The AI: creative, but on a short lead.

It can only look things up and propose, with the tools below. It cannot save, delete, search the web or change your kitchen.
What it proposes goes through the same checks as every recipe. Numbers for time and temperature must come from a tool; otherwise code takes them out.

    Helper.ask      the talk: question -> tools -> answer, at most ROUNDS times
    Tools           what the AI can call. What it is told about them: helper-tools.yaml
    without_source  takes out invented times and temperatures
"""
import json
import re
from pathlib import Path

import httpx
import yaml

from engine import cooking, ideas, questions, recipe as recipes
from engine.matching import key
from .kitchen import PRIVATE

CONFIG = PRIVATE/'ai.yaml'                              # url and key_file. Not in git
ROUNDS = 8
AT_ONCE = 4                                             # tools in one round
TOLD = yaml.safe_load((Path(__file__).parent/'helper-tools.yaml').read_text(encoding='utf-8'))
SYSTEM = TOLD['system']


def as_function(name, tool):
    """One tool in the form that the AI server wants"""
    fields = tool.get('fields', {})
    must = [f for f in fields if not fields[f].get('optional')]
    return {'type': 'function', 'function': {'name': name, 'description': tool['does'], 'parameters': {'type': 'object', 'properties': fields, 'required': must}}}


TOOLS = [as_function(name, tool) for name, tool in TOLD['tools'].items()]


class Off(Exception):
    """The AI cannot be used now. The text is for the cook."""


def config():
    """{'url', 'key'}, or None when no AI is connected"""
    if not CONFIG.exists():
        return None
    c = yaml.safe_load(CONFIG.read_text(encoding='utf-8')) or {}
    if not c.get('url'):
        return None
    file = CONFIG.parent/c['key_file'] if c.get('key_file') else None
    return {'url': c['url'].rstrip('/'), 'key': file.read_text().strip() if file and file.exists() else ''}


# ---- times and temperatures need a source
NUMBER = r'\d+(?:[.,]\d+)?'
HEAT = NUMBER + r'(?:\s*(?:-|–|to|tot)\s*' + NUMBER + r')?\s*(?:°\s*[CF]?|degrees|graden|minutes?|mins?|minuten|minuut|min\b|hours?|uur|uren|hrs?\b|seconds?|seconden)'


def without_source(text, seen):
    """Takes out every time and temperature that no tool gave. -> (text, how many)"""
    removed = 0

    def known(number):
        return re.search(rf'(?<![\d.,]){re.escape(number)}(?![\d]|[.,]\d)', seen)

    def check(m):
        nonlocal removed
        if all(known(n) for n in re.findall(NUMBER, m[0])):
            return m[0]
        removed += 1
        return '(no source for this number)'

    return re.sub(HEAT, check, text, flags=re.I), removed


# ---- what the AI can call
class Tools:
    """One question long: it remembers what the AI has seen and what it proposed"""

    def __init__(self, k, finder, safety, methods, kitchen, question=''):
        self.k, self.finder, self.safety, self.methods, self.kitchen = k, finder, safety, methods, kitchen
        self.seen = question                            # every number in here has a source
        self.cards = []                                 # recipes the cook gets to see
        self.proposal = None

    def id_of(self, name):
        by = self.k.aliases
        return name if name in self.k.names else by.get((key(name.replace('-', ' ')), 'en')) or by.get((key(name), 'nl'))

    def my_kitchen(self):
        today, home = self.kitchen.today(), []
        for i, x in self.kitchen.stock().items():
            days = x.days(today)
            home.append({'id': i, 'level': x.level, **({'use_within_days': days} if days is not None else {})})
        return {'at_home': home, 'must_not_have': self.kitchen.get('allergies', [])}

    def find_recipes(self, ingredients=()):
        want = [self.id_of(str(i)) for i in ingredients][:6]
        if None in want:
            return {'error': f'unknown ingredient: {[i for i in ingredients if not self.id_of(str(i))]}'}
        hits = self.finder.find(self.kitchen.stock(), want, mine=self.kitchen.get('allergies', []), limit=6)
        self.cards += [h.id for h in hits if h.id not in self.cards]
        return {'recipes': [{'id': h.id, 'title': h.title, 'missing': h.missing, 'almost': h.almost} for h in hits]}

    def open_recipe(self, id):
        if id not in self.finder.info:
            return {'error': 'no recipe with this id'}
        p = self.finder.page(id)
        return {'title': p['title'], 'ingredients': [{'text': l.text, 'ids': l.options} for l, _ in p['lines']], 'steps': [s for _, s in p['steps']]}

    def about_ingredient(self, name):
        i = self.id_of(name)
        if not i:
            return {'error': 'we do not know this ingredient'}
        good = questions.goes_with(self.k, i, 8) if i in self.k.used_in else []
        return {'id': i, 'facts': [f.text for f in questions.what_is(self.k, self.safety, i)], 'goes_with': [{'id': self.id_of(f.text), 'proof': f.because[0]} for f in good]}

    def odd_idea(self, name):
        i = self.id_of(name)
        idea = ideas.surprise(self.k, i) if i and i in self.k.used_in else None
        if not idea:
            return {'error': 'too little proof for an idea with this'}
        return {'start': idea.start, 'bridge': idea.bridge, 'surprise': idea.surprise, 'method': idea.method, 'because': idea.because}

    # ---- its own dish: read, check, clean, keep
    def propose_dish(self, title, steps, why='', based_on=''):
        """-> what to repair, or ok. A dish that passes is kept as the proposal."""
        try:
            dish, clean, words = self._read(title, steps)
        except (KeyError, TypeError, AttributeError) as e:
            return {'repair': [f'a field is missing or has the wrong form: {e}']}
        except ValueError as e:
            return {'repair': [str(e)]}
        if not dish.ingredients:
            return {'repair': ['there are no ingredients in it']}
        safety = self.safety.check(dish, self.kitchen.get('vulnerable', False))
        if bad := self._must_not(dish.ingredients) + [f'{f.text}. {f.because[-1]}' for f in safety if f.status == 'problem']:
            return {'repair': bad}
        advice = cooking.check(self.k, dish)
        self._keep(str(title), str(why), based_on, dish, clean, words, [*safety, *advice])
        return {'ok': 'the cook sees it now', 'advice_you_may_use': [f.text for f in advice]}

    def _read(self, title, steps):
        """-> (the dish as our engine knows it, its steps, {step: the words for the cook})"""
        words, clean = {s['id']: str(s.get('text', '')) for s in steps}, []
        for s in steps:
            uses = []
            for u in s['uses']:
                item = u['item'] if u['item'] in words else self.id_of(u['item']) or u['item']
                uses.append({'item': item, **({'amount': str(u['amount'])} if u.get('amount') else {})})
            clean.append({'id': s['id'], 'method': s['method'], 'uses': uses, **({'done_when': str(s['done_when'])} if s.get('done_when') else {})})
        return recipes.Recipe({'title': str(title), 'steps': clean}, self.k.names, self.methods), clean, words

    def _must_not(self, ingredients):
        """Allergies, and what a pregnant or vulnerable person must not have"""
        mine, weak = self.kitchen.get('allergies', []), self.kitchen.get('vulnerable', False)
        out = [f'{self.k.names[i]} contains {a} or often does, and the cook must not have that' for i in ingredients for a, _ in self.k.allergens(i) if a in mine]
        return out + [f'{self.k.names[i]} is not for somebody who is pregnant or vulnerable' for i in ingredients if weak and self.safety.leave_out(i)]

    def _keep(self, title, why, based_on, dish, steps, words, findings):
        """Without the numbers that nobody gave"""
        removed = 0

        def honest(text):
            nonlocal removed
            text, n = without_source(text, self.seen)
            removed += n
            return text

        shown = [{**s, 'text': honest(words[s['id']]), **({'done_when': honest(s['done_when'])} if 'done_when' in s else {})} for s in steps]
        base = based_on if based_on in self.finder.info else ''
        self.proposal = {'title': title[:120], 'why': honest(why), 'based_on': base, 'base_title': self.finder.info[base]['title'] if base else '', 'steps': shown, 'ingredients': dish.ingredients,
                         'checks': [{'status': f.status, 'text': f.text, 'because': f.because} for f in findings]}
        self.proposal['removed'] = removed


# ---- the talk
class Helper:
    def __init__(self, k, finder, safety, methods, kitchen, send=None):
        """send: what brings the messages to the AI and back. The tests give their own."""
        self.world = (k, finder, safety, methods, kitchen)
        self.send = send or self._send

    async def _send(self, messages):
        c = config()
        if not c:
            raise Off('The AI is not connected yet. Everything else works without it.')
        body = {'model': 'coder', 'messages': messages, 'tools': TOOLS, 'chat_template_kwargs': {'enable_thinking': False}}
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(240, connect=6)) as http:
                r = await http.post(c['url'] + '/chat/completions', headers={'Authorization': f"Bearer {c['key']}"}, json=body)
        except httpx.HTTPError:
            raise Off('The PC with the AI does not answer. It may be asleep.')
        if r.status_code in (429, 503):
            raise Off('The AI is busy with something else. Try again in a few minutes.')
        if r.status_code != 200:
            raise Off(f'The AI refused the question (code {r.status_code}).')
        try:
            return r.json()['choices'][0]['message']
        except (ValueError, KeyError, IndexError):
            raise Off('The AI gave an answer that the app cannot read.')

    @staticmethod
    def use(tools, call):
        """One call of the AI -> (name of the tool, its answer as text). A wrong call gives an answer too, so the AI can repair it."""
        name = call.get('function', {}).get('name')
        try:
            args = json.loads(call['function'].get('arguments') or '{}')
            out = getattr(tools, name)(**args) if name in TOLD['tools'] else {'error': 'there is no such tool'}
        except (TypeError, ValueError, KeyError, AttributeError) as e:
            out = {'error': f'wrong arguments: {e}'}
        text = json.dumps(out, ensure_ascii=False, default=list)[:9000]
        if name != 'propose_dish':                      # its own proposal is no source
            tools.seen += ' ' + text
        return name, text

    async def ask(self, question):
        """-> dict(answer, cards, proposal, used, removed)"""
        tools, used = Tools(*self.world, question), []
        messages = [{'role': 'system', 'content': SYSTEM}, {'role': 'user', 'content': question[:1000]}]
        for _ in range(ROUNDS):
            said = await self.send(messages)
            calls = said.get('tool_calls') or []
            if not calls:
                text = re.sub(r'(?s)<think>.*?</think>', '', said.get('content') or '').strip()
                text, removed = without_source(text, tools.seen)
                return dict(answer=text[:1500], cards=tools.cards[:6], proposal=tools.proposal, used=used, removed=removed)
            messages.append({'role': 'assistant', 'content': said.get('content') or '', 'tool_calls': calls})
            for call in calls[:AT_ONCE]:
                name, text = self.use(tools, call)
                used.append(name)
                messages.append({'role': 'tool', 'tool_call_id': call.get('id', name), 'content': text})
            for call in calls[AT_ONCE:]:
                messages.append({'role': 'tool', 'tool_call_id': call.get('id', ''), 'content': '{"error": "at most 4 tools at once"}'})
        return dict(answer='I could not finish this one. The real recipes below are found by the app itself.', cards=tools.cards[:6], proposal=tools.proposal, used=used, removed=0)
