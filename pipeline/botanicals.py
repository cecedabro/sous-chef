"""Plants with substances of possible concern, from the Compendium of Botanicals of the European Food Safety Authority.

The list does NOT say that a plant is unsafe. It says which substances experts should look at, and in which part of the plant.
We link by the Latin name of the species, never by the common name.
"""
import collections
import re

from .cards import SOURCES

FILE = 'efsa-botanicals/BOTANIC.xls'


def species(latin):
    """'Vaccaria hispanica (Mill.) Rauschert' -> 'vaccaria hispanica'. A whole genus ('Mentha spp.') gives None."""
    m = re.match(r'\s*([A-Z][a-z-]+)\s+(?:[x×]\s*)?([a-z-]{3,})\b', latin.replace('\xa0', ' '))
    return f'{m[1]} {m[2]}'.lower() if m and m[2] not in ('spp', 'species', 'and') else None


def read():
    """-> {species: {part of the plant: {substances}}}"""
    import xlrd
    sheet = xlrd.open_workbook(str(SOURCES/FILE), logfile=open('/dev/null', 'w')).sheet_by_index(0)
    head = {name: n for n, name in enumerate(sheet.row_values(0))}
    out = collections.defaultdict(lambda: collections.defaultdict(set))
    for n in range(1, sheet.nrows):
        row = sheet.row_values(n)
        part = row[head['PlantPart']].strip().lower() or 'not said which part'
        substance = ' '.join((row[head['PARAMTEXT']] or row[head['SubstanceName']]).split())
        for name in {species(x) for x in (row[head['PlantName']], *row[head['scientificNames']].split(';'))} - {None}:
            if substance:
                out[name][part].add(substance)
    return out
