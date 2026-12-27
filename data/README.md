# Data

Everything the app knows comes from here, and can be traced back to here. **You can update all of it without AI**: see below.

| Folder or file | What | Who changes it |
|---|---|---|
| `sources/<name>/` | One folder per dataset: the **original files, never edited**, and a card `source.yaml` | `python3 -m pipeline fetch`, or you, when a new version comes out |
| `links/<name>.csv` | Which item in that dataset is which ingredient of ours | By hand. These always win |
| `links/auto/<name>.csv` | The same, found by comparing names | Only the script. Never edit |
| `links/never.csv` | Links the script may not make, with the reason | By hand |
| `links/never-weights.csv` | Weights in a table that belong to something else: a sugar cube is no "piece" of sugar | By hand |
| `links/never-swaps.csv`, `never-guides.csv` | Sentences and pages of the cookbook that we read wrongly, or that are about something else | By hand |
| `ingredients.txt` | Our own ingredient list | By hand |
| `schema.sql` | The tables of the database | With the build |
| `knowledge.db` | The database. Built from all of the above, not in git | Only `python3 -m pipeline build` |

The small lists we wrote ourselves, such as the nutrients, the daily amounts and the official food advice, are in [knowledge/](../knowledge/). Every one names its source.

## Updating, without AI

```bash
python3 -m pipeline status          # the sources, how old our copy is, are the files untouched
python3 -m pipeline news            # is there something newer? changes nothing
python3 -m pipeline update          # get what is new, build, check, write the reports and the encyclopedia, run the tests
```

A new file is only taken over when our reader understands it, when it has not lost more than 5% of its foods or of the values of any nutrient, and when every food we linked by hand is still in it.
Otherwise the old file stays and the script says why. One source that does not answer does not stop the others; at the end you read which ones were not renewed.
Some addresses always give the same version. `news` says so and tells you where to look for a newer one. Did something go wrong half way? `git restore data/sources` and build again. After an update, look at `git diff --stat` and at [the report](../docs/data-report.md), then commit.

Other steps, one at a time: `fetch`, `build`, `check`, `report`. The last one also writes [what we have and what is missing](../docs/data-report.md) and [every table and column](../docs/data-dictionary.md).

**An ingredient without a number in Wikidata?** `python3 -m pipeline suggest [name]` prints what it could be. Add the right one to `links/wikidata.csv` as `ingredient,Q-number,hand`, then `fetch wikidata` and `report`.

**A wrong link?** Put it in one of the `never` files with a reason, or the right one in `links/<name>.csv`, and run `report`.

Two sources say "by hand" in `status`: there the makers have no fixed address to download from. Their card says where to look.

## How it goes from a file to a claim

```text
sources/ciqual/*.xlsx ─ pipeline/tables.py ─┐
sources/norwegian…    ─ (a reader each)     ├─ the same shape: code, name, state, values per 100 g
sources/swiss… etc.                         ┘
        │  pipeline/link.py: links by hand first, then by name. A link is dropped when its numbers
        │  do not fit the other tables, so "mint, sweets" does not become the herb
        ▼
data/knowledge.db ── view `claim`: ingredient, what, what it says, source, record, web page, how we linked it
        ▼
engine/dossier.py ── everything about one ingredient ── the page in the app and in encyclopedia/
```

Ask for the proof of anything:

```bash
sqlite3 data/knowledge.db "SELECT what, says, source_id, record, url, how FROM claim WHERE ingredient_id = 'leek'"
```

## What we have

| Dataset | Kind | Gives |
|---|---|---|
| [ciqual](sources/ciqual/source.yaml), France | Measured | Nutrition, first choice |
| [norwegian-food-table](sources/norwegian-food-table/source.yaml) | Measured | Nutrition, second choice. Also what a piece, a clove or a spoon weighs |
| [german-food-table](sources/german-food-table/source.yaml) | Measured and calculated | Nutrition, third choice. The biggest one; per number it says how it was found |
| [cofid](sources/cofid/source.yaml), Britain | Measured | Nutrition, fourth choice |
| [swiss-food-table](sources/swiss-food-table/source.yaml) | Measured | Nutrition, fifth choice |
| [swedish-food-table](sources/swedish-food-table/source.yaml) | Measured | Nutrition, sixth choice |
| [usda-sr-legacy](sources/usda-sr-legacy/source.yaml), America | Measured | Nutrition, **only when no European table has it**. Also weights of pieces and cups |
| [dutch-taste-database](sources/dutch-taste-database/source.yaml) | Measured | Taste of 627 foods by a trained panel |
| [rivm-footprint](sources/rivm-footprint/source.yaml), Netherlands | Calculated | Greenhouse gas, land and water per kilo |
| [agribalyse](sources/agribalyse/source.yaml), France | Calculated | The same, where RIVM has nothing |
| [flavorgraph](sources/flavorgraph/source.yaml) | Counted | What is used together, from about a million recipes |
| [wikibooks](sources/wikibooks/source.yaml) | Written | 3,699 recipes, and what the cookbook says about choosing, keeping and replacing. Texts in [catalogue/](../catalogue/README.md) |
| [wikipedia-food](sources/wikipedia-food/source.yaml) | Written | Spice mixes, flavour bases, wild plants |
| [wikidata](sources/wikidata/source.yaml) | Written | What it is, Latin name, a check of our Dutch name, and its number in eight other databases |
| [eu-season-calendar](sources/eu-season-calendar/source.yaml) | Written | Which fruit and vegetables are in season here, per season |
| [efsa-botanicals](sources/efsa-botanicals/source.yaml) | Written | Plants with substances EFSA wants looked at, with the part of the plant. **No judgement** about safe or unsafe |
| [open-food-facts](sources/open-food-facts/source.yaml) | Written | A second opinion on allergens, vegan and vegetarian |

How many ingredients have what: [data report](../docs/data-report.md). The links by hand and by name are not checked by a person yet.

One nutrition profile always comes from one table; we never mix tables. No clear match means "not known", never zero.

## How we use the numbers

- **"Less than 2"** counts as nothing in a sum, so a sum says "at least". It never makes a food "rich in" something.
- **Vitamin A** is not counted the same way everywhere: France and Sweden count 12 parts of beta-carotene as one, Norway, Switzerland and our sum for America count 6. For carrots that can be a factor two. We show what the table says.
- **Salt** that does not fit the sodium in the same row of the French table is calculated from the sodium, and marked as calculated.
- **Spoons and cups** in the recipes are American. So we calculate from the weight of a decilitre, and only use the weight of a (smaller, Norwegian) spoon when there is nothing else.
- **A piece** of meat or fish is never borrowed: a wing does not weigh as much as a chicken.
- **Raw or as sold** goes before cooked or dried, also when the raw one is only the closest food.

*Measured*, *counted* and *written* are different kinds of proof. The app always shows which one it is.

**Dry, cooked or from a tin** makes a factor three for beans. So a recipe line that says "can" or "cooked" gets the numbers of tinned or cooked food. For the advice of 250 g of cooked beans a week we calculate dry beans to cooked, from the water in both.

**Vegan and vegetarian**: the strictest answer counts. What contains milk, egg, fish, crab or mussel by our allergen list is never vegan, whatever Open Food Facts says.

## Adding a dataset

1. Check that the licence allows it in a public repo. If not, it goes in `private/`, which git ignores.
2. Make `sources/<name>/` with the original files and a `source.yaml`. Copy an existing card; **`limits` is required**: what can this data not tell us?
3. Put the checksum of each file on the card: `shasum -a 256 <file>`.
4. Make `links/<name>.csv` if it has foods. Leave out what is not a clear match.
5. A food table: add a reader and a prefix in `pipeline/tables.py`, and its name to `TABLES` in `engine/knowledge.py` (the order there is the order of preference); the names are then linked by themselves. Something else: one `add_...` function in `pipeline/build.py` and a table in `schema.sql`.
6. Can a script get the next version? Then add a `fetch:` line to the card, like the others.
7. Build, and add a test with a value you read by hand in the original.

The build stops when a card misses something, a file was changed, or a link points to nothing.

## Attribution

Nutrition: Anses. 2025. Ciqual French food composition table, [doi.org/10.5281/zenodo.17550133](https://doi.org/10.5281/zenodo.17550133). The original is unchanged;
the link table is ours.

Swiss Food Composition Database 7.1, Federal Food Safety and Veterinary Office (FSVO), [naehrwertdaten.ch](https://naehrwertdaten.ch/en/). Not changed.

Livsmedelsverket (Swedish Food Agency), Livsmedelsdatabasen, CC BY 4.0. Collected from their public service and put in one file; the values are not changed.

Max Rubner-Institut: Bundeslebensmittelschlüssel (BLS) 4.0, 2025, [blsdb.de](https://blsdb.de), CC BY 4.0. The sheet is kept as csv; the values are not changed.

European Commission: Fruit and vegetables calendar, CC BY 4.0. We keep the climate with the Netherlands and use the four seasons.

EFSA (2018), Compendium of Botanicals, [doi.org/10.5281/zenodo.1212387](https://doi.org/10.5281/zenodo.1212387), CC BY 4.0. Not changed; the link by Latin name is ours.

USDA SR Legacy, U.S. Department of Agriculture, public domain (CC0). Only used when no European table has the food.

Footprint: RIVM, Environmental impact of foods. And Agribalyse, ADEME, Licence Ouverte. See their cards for what the numbers may not be used for.

Norwegian Food Composition Table 2026, Norwegian Food Safety Authority, [matvaretabellen.no](https://www.matvaretabellen.no/en/), CC BY 4.0. Compressed, not changed.

McCance and Widdowson's Composition of Foods Integrated Dataset 2021. Contains public sector information licensed under the
[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

Ingredient taxonomy: © [Open Food Facts](https://world.openfoodfacts.org) contributors, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Compressed, not changed.
A database made with it, such as our built `knowledge.db`, falls under the same licence when somebody publishes it. We do not publish it.

Taste scores: Mars, M., de Graaf, C., Teo, P.S., van Langeveld, A.W.B. (2020), *Taste, Fat and Texture Database*, DANS,
[doi.org/10.17026/dans-xst-ughm](https://doi.org/10.17026/dans-xst-ughm), CC BY-SA 4.0. The original is unchanged; our link table is an addition
under the same licence.
