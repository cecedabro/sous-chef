"""A recipe as exact steps. A step uses ingredients, or the result of an earlier step. The files are in knowledge/recipes/."""
from dataclasses import dataclass
from pathlib import Path
import yaml

FOLDER = Path(__file__).resolve().parent.parent/'knowledge/recipes'

@dataclass(frozen=True)
class Use:
    item: str                   # an ingredient id, or the id of an earlier step
    state: str | None = None    # raw, dried, tinned, frozen, cooked. None = the recipe does not say
    amount: str | None = None   # the original words
    grams: float | None = None

@dataclass(frozen=True)
class Step:
    id: str
    method: str
    uses: tuple
    goal: str | None = None     # soft, brown, crisp
    heat_c: float | None = None         # of the oven or the liquid
    core_c: float | None = None         # inside the food
    minutes: float | None = None
    minutes_to: float | None = None     # "30 to 40 minutes": 30 and 40
    done_when: str | None = None

@dataclass(frozen=True)
class Finding:
    """One answer. status: ok, problem (safety), advice (cooking), unknown."""
    status: str
    text: str
    because: tuple

class Recipe:
    def __init__(self, data, names, methods):
        """Stops at the first mistake: an unknown ingredient or method, or a step that comes too early."""
        self.title, self.source, self.steps = data['title'], data.get('source'), {}
        for s in data['steps']:
            s = {k: v for k, v in s.items() if k != 'from'}
            uses = tuple(Use(**u) for u in s.pop('uses'))
            step = Step(uses=uses, **s)
            if step.id in self.steps or step.id in names: raise ValueError(f'{self.title}: the name "{step.id}" is already used')
            if step.method not in methods.all: raise ValueError(f'{self.title}: unknown method "{step.method}"')
            for u in uses:
                if u.item not in names and u.item not in self.steps: raise ValueError(f'{self.title}, {step.id}: "{u.item}" is no ingredient and no earlier step')
            self.steps[step.id] = step
        self.heat = {s.id: methods.heat(s.method) for s in self.steps.values()}

    def before(self, step_id):
        """Every step this one builds on, itself included."""
        out = {step_id}
        for u in self.steps[step_id].uses:
            if u.item in self.steps: out |= self.before(u.item)
        return out
    def raw(self, step_id): return [u for s in self.steps.values() if s.id in self.before(step_id) for u in s.uses if u.item not in self.steps]
    @property
    def ingredients(self): return list(dict.fromkeys(u.item for s in self.steps.values() for u in s.uses if u.item not in self.steps))
    def uses_of(self, ingredient): return [(s, u) for s in self.steps.values() for u in s.uses if u.item == ingredient]
    def after(self, step_id): return [s for s in self.steps.values() if step_id in self.before(s.id) and s.id != step_id]
    def hot_with(self, step_id):
        """The hot steps this step's food goes through, itself included."""
        return [s for s in [self.steps[step_id], *self.after(step_id)] if self.heat[s.id] != 'none']

def load(name, names, methods): return Recipe(yaml.safe_load((FOLDER/f'{name}.yaml').read_text(encoding='utf-8')), names, methods)
