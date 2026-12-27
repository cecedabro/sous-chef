"""What a kilo of food costs the planet: RIVM for the Netherlands, Agribalyse for France.

RIVM says on its first page that these numbers may NOT be used to compare one food with another. So the app shows them with that sentence and never ranks foods.
Agribalyse uses the codes of the French food table, so those links need no guessing at all.
"""
import csv, gzip, io, re
from dataclasses import dataclass
from . import names
from .cards import LINKS, SOURCES
from .link import read
from .tables import sheet


@dataclass
class Footprint:
    code: str
    name: str
    name_nl: str | None
    co2: float | None                    # kg CO2 equivalents per kg
    land: float | None                   # m2 of crop land for a year, per kg (RIVM only)
    water: float | None                  # m3 of irrigation water per kg (RIVM only)
    stage: str                           # up to where it is counted
    source: str


def rivm():
    rows = sheet(SOURCES/'rivm-footprint/rivm-milieubelasting-2024-09-23.xlsx', 'tot-en-met-retail')
    for n, r in enumerate(rows[1:], 2):
        if r[0] and isinstance(r[1], (int, float)):
            yield Footprint(f'nl:{n}', ' '.join(r[0].split('|')[0].split()), r[8], round(r[1], 3), round(r[5], 3), round(r[6], 4), 'supermarket', 'rivm-footprint')


def agribalyse():
    text = gzip.decompress((SOURCES/'agribalyse/agribalyse-3.1-synthese.csv.gz').read_bytes()).decode('utf-8-sig')
    for r in csv.DictReader(io.StringIO(text)):
        if not r['Changement climatique']:                                       # no number is unknown, not zero
            continue
        yield Footprint('fr:' + r['Code AGB'], r['LCI Name'], None, float(r['Changement climatique']), None, None, 'plate', 'agribalyse')


def link(rivm_foods, french, ciqual_links, alias):
    """-> [(ingredient, code, how)]. RIVM by name, Agribalyse by the code of the French table."""
    never = {r['food_code'] for r in read(LINKS/'never.csv')}
    known, out, seen = names.index(alias), [], set()
    for f in sorted(rivm_foods, key=lambda f: ('raw' not in f.name, len(f.name), f.code)):
        hit = names.find(f.name, known)
        if hit and hit[0] not in seen and hit[1] != 'tinned' and f.code not in never:
            seen.add(hit[0])
            out.append((hit[0], f.code, 'name'))
    codes, done = {f.code.removeprefix('fr:') for f in french}, set()
    for i, state, code, match in ciqual_links:
        if match == 'same' and code in codes and i not in done and state != 'tinned' and 'fr:' + code not in never:
            done.add(i)
            out.append((i, 'fr:' + code, 'code'))
    return out
