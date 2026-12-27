"""Reading a Dutch recipe. The words are in knowledge/dutch-kitchen.yaml.

An amount or a time is turned into the English way of saying it, and then the same code reads both: "2 el olie" -> "2 tablespoon olie".
"""
import re
from pathlib import Path

import yaml

WORDS = yaml.safe_load((Path(__file__).resolve().parent.parent/'knowledge/dutch-kitchen.yaml').read_text(encoding='utf-8'))
UNITS, NUMBERS = WORDS['units'], {w: str(n) for w, n in WORDS['numbers'].items()}
SMALL = set(WORDS['small words'])


def amount(line):
    """'1 à 2 grote uien' -> '1 to 2 large uien', 'een halve citroen' -> '1/2 citroen'. Only the beginning changes."""
    line = re.sub(r'(?i)^\s*(?:ongeveer|circa|ca\.?|±|plm\.?)\s*', '', line)
    line = re.sub(r'(?i)^\s*een (?=halve|half|klein|paar)', '', line)
    line = re.sub(rf'(?i)^\s*({"|".join(NUMBERS)})\b', lambda m: NUMBERS[m[1].lower()], line)
    line = re.sub(r'(?<=\d)\s*(?:à|á|tot)\s*(?=\d)', ' to ', line)
    return re.sub(r'(?i)^(\s*[\d.,/½¼¾⅓⅔ –-]+(?:to [\d.,/½¼¾⅓⅔]+)?\s*)([a-zë]+)\b\.?', lambda m: m[1] + UNITS.get(m[2].lower(), m[2]), line, count=1)


def time(text):
    """'anderhalf uur' -> '90 minutes', 'een kwartier' -> '15 minutes', '10 à 15 minuten' -> '10 to 15 minutes'"""
    text = re.sub(r'(?i)\b(?:een )?half uur(?:tje)?\b', '30 minutes', text)
    text = re.sub(r'(?i)\banderhalf uur\b', '90 minutes', text)
    text = re.sub(r'(?i)\bdrie kwartier\b', '45 minutes', text)
    text = re.sub(r'(?i)\b(?:een )?kwartier(?:tje)?\b', '15 minutes', text)
    text = re.sub(rf'(?i)\b({"|".join(NUMBERS)}) (?=minu|uur)', lambda m: NUMBERS[m[1].lower()] + ' ', text)
    text = re.sub(r'(?<=\d)\s*(?:à|á|tot)\s*(?=\d)', ' to ', text)
    text = re.sub(r'(\d+),(\d+)(?= ?uur)', r'\1.\2', text)
    text = re.sub(r'(?i)(?<=\d)\s*(?:minuten|minuut|min\b\.?)', ' minutes', text)
    return re.sub(r'(?i)(?<=\d)\s*(?:uur|uren)\b', ' hours', text)


STEMS = {name: re.compile(rf'(?i)\b(?:{"|".join(some)})') for name, some in WORDS['methods'].items()}
STEMS['bake'] = re.compile(r'(?i)\boven')                       # "bak" is for the pan


def methods(text):
    """The cooking methods that these Dutch words name"""
    return {name for name, stem in STEMS.items() if stem.search(text)}


def allergens(text):
    """What these Dutch words may point to. Inside words too: "roomboter" has milk. Too many on purpose, never proof of "free from"."""
    text = text.lower()
    return {a for a, some in WORDS['allergens'].items() if any(w in text for w in some) or (a == 'egg' and re.search(r'\bei(?:tje)?s?\b', text))}
