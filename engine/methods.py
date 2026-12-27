"""Cooking methods: find which ones a recipe text names. The list is knowledge/methods.yaml."""
import re
from pathlib import Path
import yaml
from . import dutch

FILE = Path(__file__).resolve().parent.parent/'knowledge/methods.yaml'

def forms(word):
    """chop -> chop, chops, chopped, chopping; bake -> baked, baking; fry -> fries, fried"""
    out = {word, word + 's', word + 'es', word + 'ed', word + 'ing', word + word[-1] + 'ed', word + word[-1] + 'ing'}
    if word.endswith('e'): out |= {word + 'd', word[:-1] + 'ing'}
    if word.endswith('y'): out |= {word[:-1] + 'ied', word[:-1] + 'ies'}
    return out

class Methods:
    def __init__(self):
        self.all = yaml.safe_load(FILE.read_text(encoding='utf-8'))
        self.by_word = {}
        for name, m in self.all.items():
            for f in (f for w in m['words'] for f in forms(w)):
                if self.by_word.setdefault(f, name) != name: raise ValueError(f'"{f}" belongs to {name} and {self.by_word[f]}')

    def in_text(self, text):
        text = re.sub(r'\bthe rest\b', ' ', text.lower())
        return {self.by_word[w] for w in re.findall(r'[a-zé]+', text) if w in self.by_word}

    def in_recipe(self, markdown, language=None):
        """Only the numbered steps count, so 'grated cheese' in the ingredient list is not a step."""
        steps = '\n'.join(re.findall(r'^\s*\d+\.\s+(.+)$', markdown, re.M))
        return dutch.methods(steps) if language == 'nl' else self.in_text(steps)

    def heat(self, name): return self.all[name]['heat']
