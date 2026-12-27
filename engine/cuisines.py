"""Which cuisine do these ingredients look like?

Method: naive Bayes. For every cuisine: how normal is each ingredient there, compared with all cuisines? Those add up.
Every cuisine starts equal, so a big collection does not win by its size. How good it is: tools/measure_cuisines.py.
"""
import math
from dataclasses import dataclass

NO_FINGERPRINT = {'american'}      # a mix of everything: only 3% of these recipes were recognised
SMOOTH = 0.5            # so an ingredient that was never seen in a cuisine does not rule it out
SOFTEN = 0.4           # the raw method is far too sure of itself; tools/measure_cuisines.py finds this value


@dataclass(frozen=True)
class Place:
    """One cuisine on the map"""
    cuisine: str
    place: str                      # Scotland
    countries: tuple                # (('GB', 'United Kingdom'),): the two letters are what a map file uses
    region: str                     # Northern Europe
    continent: str
    dishes: int                     # recipes of ours that name this cuisine. 0: we only have an article


@dataclass(frozen=True)
class WorldMap:
    places: tuple                   # most dishes first
    countries: dict                 # code -> dishes, each dish once: Scottish and British are both GB
    no_place: dict                  # cuisine -> dishes, for a cuisine without one country
    unknown: int                    # recipes that name no cuisine: they are not on the map
    total: int
    because: tuple


def world_map(k):
    """Dishes per cuisine with its country and region, for a map. A dish of two cuisines counts in both, so do not add the places up."""
    some = {c: k.dishes_of.get(c, set()) for c in {*k.dishes_of, *k.world}}
    places = [Place(c, rows[0][2], tuple((code, country) for code, country, *_ in rows), rows[0][3], rows[0][4], len(some[c])) for c, rows in k.places.items()]
    by_country = {}
    for p in places:
        for code, _ in p.countries:
            by_country.setdefault(code, set()).update(some[p.cuisine])
    named, total = len(set().union(*some.values())), len(k.titles)
    return WorldMap(tuple(sorted(places, key=lambda p: (-p.dishes, p.cuisine))), {c: len(r) for c, r in sorted(by_country.items()) if r},
                    {c: len(r) for c, r in sorted(some.items()) if c not in k.places}, total - named, total,
                    (f'{named:,} of our {total:,} recipes name a cuisine, the other {total - named:,} do not', 'countries and regions: United Nations, standard M49'))


@dataclass(frozen=True)
class Group:
    """A continent, a region or a cuisine, with what is in it"""
    name: str                       # what a filter takes: 'Europe', 'Southern Europe' or 'greek'
    dishes: int                     # each dish once, so not the sum of what is inside
    inside: tuple = ()              # Groups, most dishes first
    place: str = ''                 # only for a cuisine: Greece, Scotland
    country: str = ''               # only for a cuisine: United Kingdom. Another word than the place: a regional kitchen


def tree(k):
    """-> (continents with their regions with their cuisines, the cuisines without a place), only what has a dish of ours"""
    def group(name, some, **more):
        return Group(name, len(set().union(*(k.dishes_of.get(c, ()) for c in inside(k, name)))), tuple(sorted(some, key=lambda g: (-g.dishes, g.name))), **more)

    world = {}
    for c, rows in k.places.items():
        if k.dishes_of.get(c):
            for region, continent in {row[3:5] for row in rows}:
                world.setdefault(continent, {}).setdefault(region, []).append(group(c, (), place=rows[0][2], country=' and '.join(row[1] for row in rows)))
    by_size = lambda g: (-g.dishes, g.name)
    return (tuple(sorted((group(continent, [group(r, some) for r, some in regions.items()]) for continent, regions in world.items()), key=by_size)),
            tuple(sorted((group(c, ()) for c, some in k.dishes_of.items() if some and c not in k.places), key=by_size)))


def inside(k, name):
    """'Southern Europe' -> {greek, italian, ...}, with a dish of ours or not. A cuisine is itself."""
    return {c for c, rows in k.places.items() if any(name in row[3:5] for row in rows)} or {name}


def look_alike(k, items, without=None, soften=SOFTEN):
    """-> [(cuisine, share from 0 to 1, [ingredients that point to it most])], highest first"""
    cuisines = {c: r for c, r in k.cuisines.items() if c not in NO_FINGERPRINT}
    sizes = {c: len(r - {without}) for c, r in cuisines.items()}
    items = [i for i in items if any(k.used_in.get(i, set()) & r - {without} for r in cuisines.values())]
    share = {c: {i: (len(k.used_in[i] & r - {without}) + SMOOTH) / (sizes[c] + 2 * SMOOTH) for i in items} for c, r in cuisines.items()}
    if not items: return []
    middle = {i: sum(math.log(share[c][i]) for c in share) / len(share) for i in items}
    points = {c: {i: math.log(share[c][i]) - middle[i] for i in items} for c in share}
    total = {c: soften * sum(p.values()) for c, p in points.items()}
    top = max(total.values()); weight = {c: math.exp(t - top) for c, t in total.items()}; s = sum(weight.values())
    return [(c, weight[c] / s, [i for i, p in sorted(points[c].items(), key=lambda x: -x[1])[:3] if p > 0]) for c in sorted(weight, key=weight.get, reverse=True)]
