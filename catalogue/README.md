# Cooking catalogue

A large library of real cooking texts for the assistant to look things up in. The texts come from open sources and were
converted by a script, not written by an AI. Only the README pages, [safety.md](safety.md) and the flags are ours.

| Part | How many |
|---|---|
| Recipes in Dutch | 568, in [recipes/nl/](recipes/nl/). Made by `python3 -m pipeline build` from [the Dutch cookbook](../data/sources/dutch-cookbook/source.yaml); never edit them by hand |
| Recipes in English | 3,699: 1,500 quality A, 1,736 B, 463 C |
| Recipes of [Public Domain Recipes](../data/sources/public-domain-recipes/source.yaml) | 382, in [public-domain/](public-domain/); what we [left out](public-domain/left-out.md), and why. Made by `data/fill/public_domain.py`. We shortened some introductions: slang and jokes are cut out, and six titles that said too little got a clearer name |
| Soups of [The Boston Cooking-School Cook Book](../data/sources/boston-cooking-school/source.yaml), an old book | 28, in [boston/](boston/); what we [left out](boston/left-out.md), and why. Made by `data/fill/boston.py`. The words and amounts of the book |
| Dishes | 5,138 described, 2,207 of them with a longer text |
| Cuisines | 135, 128 with background text |
| Ingredients | 661 pages |
| Techniques and theory | 122 pages |
| Guides and equipment | 269 pages |
| Our own recipes | 1, in [own/](own/): Neapolitan pizza dough, with its sources |
| Classic cookbooks | 12 full texts, two of them medieval |
| Spice mixes and flavour bases | [mixes/](mixes/README.md) |
| Wild herbs and weeds | [wild/](wild/README.md) |

## Where to start

| You want | Look in |
|---|---|
| How to cook in general | [techniques/](techniques), [guides/how-to-read-a-recipe.md](guides/how-to-read-a-recipe.md), [guides/cooking-techniques.md](guides/cooking-techniques.md), and the [Woman's Institute course](books/README.md) |
| A cuisine: its history, basics, dishes and recipes | [cuisines/](cuisines/README.md) |
| A real recipe | [recipes/](recipes), or search `recipes/index.jsonl` |
| What a dish is | `dishes/dishes.jsonl` |
| An ingredient: choosing, storing, using | [ingredients/](ingredients) |
| Classic French sauces and stocks | [Escoffier](books/a-guide-to-modern-cookery.txt) |
| Indonesian and Dutch East Indies cooking | [Catenius-van der Meijden](books/nieuw-volledig-oost-indisch-kookboek.txt), in Dutch |
| Substitutions and units | [guides/substitutions.md](guides/substitutions.md), [guides/units-of-measurement.md](guides/units-of-measurement.md) |
| Safe temperatures | [safety/](../safety/README.md) |
| Medieval English and French court cooking | [The Forme of Cury](books/the-forme-of-cury.txt), [Le Viandier](books/le-viandier-de-taillevent.txt) |

## How good is it?

Every recipe has a `quality` letter, given by the script. It measures how **complete** the recipe is, not how it tastes.

- **A**: amounts for most ingredients, at least 3 steps, metric units.
- **B**: complete, but in cups and ounces, or very short.
- **C**: many amounts missing, or a part that could not be converted.

Known weak spots:

- Wikibooks and Wikipedia are written by volunteers. Nobody has cooked all of this. Use A and B recipes first.
- Coverage is uneven: American, Indian, Italian and Nigerian recipes are strong, many other cuisines have few recipes.
- `cuisines` on a dish comes from words in its description, because Wikidata's origin and ingredient data was offline when this was
  built. Some are wrong and many are missing. Running the build again later can fill them.
- The old books are for technique and flavour only. Ignore their safety, canning, storage and health advice.
- Pages left out, and why: [excluded.md](excluded.md). Temperatures that do not match: [temperature-errors.md](temperature-errors.md).

## Sources and licences

| Part | Source | Licence |
|---|---|---|
| Recipes, ingredients, equipment, guides, part of techniques and cuisines | [Wikibooks Cookbook](https://en.wikibooks.org/wiki/Cookbook:Table_of_Contents), dump of 1 December 2026 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| Cuisine and technique articles, dish texts | [Wikipedia](https://en.wikipedia.org/), read on 25 December 2026 | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |
| Dish names, short descriptions, origins | [Wikidata](https://www.wikidata.org/) | CC0 |
| Recipes in `public-domain/` | [Public Domain Recipes](https://github.com/ronaldl29/public-domain-recipes), read on 30 December 2026 | Unlicense (public domain) |
| Recipes in `boston/` | The Boston Cooking-School Cook Book, from [books/](books/) | Public domain |
| Old cookbooks | [Project Gutenberg](https://www.gutenberg.org/) | Public domain |

**Everything in `catalogue/` except the books is shared under CC BY-SA 4.0.** You may reuse it if you credit the source and share
changes under the same licence. Each page names its source page and revision; the authors are in that page's history. Changes made:
wiki markup turned into Markdown, footnotes, pictures and link lists removed, unit conversions written out, flags added.

## Rebuilding it

```bash
python3 tools/fetch_sources.py /path/to/cache
python3 tools/build_catalogue.py /path/to/cache
python3 -m pipeline report
python3 tools/build_encyclopedia.py
python3 -m unittest discover -s tests -t .
```

`build_catalogue.py` makes the folders new, also the one of the Dutch recipes; `pipeline report` puts those back. So run all five, and only then commit.
Then write the new date at `retrieved:` in `data/sources/wikibooks/source.yaml` and `data/sources/wikipedia-food/source.yaml`.

The first step downloads about 220 MB and is slow on purpose, because the sites limit how fast you may ask.
