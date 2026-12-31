# Data

Everything the app knows comes from here, and can be traced back to here. **You can update all of it without AI**: the 15 datasets with tables and lists with one command. The texts that a person has to read, such as the food advice, by hand. See below.

| Folder or file | What | Who changes it |
|---|---|---|
| `sources/<name>/` | One folder per dataset: the **original files, never edited**, and a card `source.yaml` | `python3 -m pipeline fetch`, or you, when a new version comes out |
| `links/<name>.csv` | Which item in that dataset is which ingredient of ours | By hand. These always win |
| `links/auto/<name>.csv` | The same, found by comparing names | Only the script. Never edit |
| `links/never.csv` | Links the script may not make, with the reason | By hand |
| `links/never-values.csv` | One number in a table that cannot be right: bay leaf that is all sugar. Left out, so the app says "not known" | By hand |
| `fill/fill.csv` | Which food in **another** table fills an empty place in a nutrition profile. The number itself is not in it: the build reads it in that table | `.venv/bin/python data/fill/fill.py`, where the rules are. Never edit |
| `fill/weights.csv` | What a cup, a piece or a slice weighs, where we had nothing, with the row in the table it comes from | `.venv/bin/python data/fill/weights.py`, where the choices are. Never edit |
| `fill/servings.csv` | For how many people, or how many pieces, a recipe is, where the app cannot read it, with the words | `.venv/bin/python data/fill/servings.py`, where the rules are. Never edit |
| `fill/cooking.csv` | The share of each vitamin and mineral that is left after cooking, per kind of food and way of cooking, with the line in the table | `.venv/bin/python data/fill/cooking.py`; the choices are in `knowledge/cooking.yaml`. Never edit |
| `fill/cooking-weight.csv` | How much weight food loses or gains by cooking, for the weight of a portion | The same script |
| `links/edible.csv` | Which British food tells how much is left after peeling or boning, where the food has no link of its own | By AI, not checked |
| `links/checked.csv` | Which links a person looked at | By `python3 -m pipeline review`, never by the AI |
| `links/never-weights.csv` | Weights in a table that belong to something else: a sugar cube is no "piece" of sugar | By hand |
| `links/never-mixes.csv` | Words in an article about a spice mix that are not in the mix | By hand |
| `links/cuisines.csv` | Dishes with the wrong cuisine in the cookbook | By hand |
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

**Is a link right?** The AI chose about 2,400 of them. `python3 -m pipeline review 20` shows 20 at random with their numbers next to those of the other tables, and asks y or n. After `report` the app says "checked by a person" at those.

**A wrong link?** Put it in one of the `never` files with a reason, or the right one in `links/<name>.csv`. Then `python3 -m pipeline report && python3 tools/build_encyclopedia.py`.

### The columns in a link file

```text
ingredient,state,food_code,match
leek,raw,20039,same
```

| Column | What |
|---|---|
| `ingredient` | The name from `ingredients.txt` in small letters, with `-` for a space: `brown-sugar` |
| `state` | `raw`, `as-sold`, `dried`, `tinned`, `cooked` or `smoked` |
| `food_code` | The code as it is in the file of the source, **without** our letters in front. The database shows `no:06.284`, you write `06.284` |
| `match` | `same` food, or the `close`st one there is. A close one is shown as "the closest food in the table" and gives no weights |

A link by hand wins from everything, also from `never.csv`. Made a typo? The build stops before it changes anything and lists every mistake with the file, the line and often what you meant ([check_links.py](../pipeline/check_links.py)).

### Adding an ingredient

One line in `ingredients.txt`, under the right group:

```text
kohlrabi = koolrabi ; kohl rabi, nl:koolraap boven de grond ; <cabbage !mustard
```

English name `=` Dutch name `;` other names for the same thing (`nl:` in front of Dutch ones) `;` `<` is a kind of, `~` is made from, `!` contains and `?` often contains an allergen.
Then `python3 -m pipeline report && python3 tools/build_encyclopedia.py`. Nutrition and weights are found by name when a table has it. For what it is and its Latin name: `python3 -m pipeline suggest kohlrabi`. For a picture: [art/](../art/).

### Adding a nutrient

1. Add it to [knowledge/nutrients.yaml](../knowledge/nutrients.yaml): our name, English, Dutch, the unit, and under `called` what each table calls it. A name that gives not one number stops the build.
2. A daily amount? Then also in [daily-intake.yaml](../knowledge/daily-intake.yaml) (the EU label) or [reference-intakes.yaml](../knowledge/reference-intakes.yaml) (EFSA), with the source.
3. On the encyclopedia pages too? Add it to `SHOW` in [engine/ingredient_page.py](../engine/ingredient_page.py). The app shows it without that.
4. `python3 -m pipeline report && python3 tools/build_encyclopedia.py`

### Adding a safety rule

1. The source first: who, title, address and the date you read it, in [safety/sources.yaml](../safety/sources.yaml). Dutch or European if there is one.
2. The rule in [safety/rules.yaml](../safety/rules.yaml), under the right kind. `applies_to` takes an ingredient, a family (`fish`) or `group:meat`. The build stops at a name or source that does not exist.
3. A test in `tests/` with one food that must get the rule and one that must not. Then build as above.

### Adding a recipe

- **For yourself**: not possible in the app yet. A recipe you bought or copied may never go into this public repo.
- **From an open cookbook**: they come in with their source (`dutch-cookbook` by script, the English one as below). A mistake in the text? Correct it at the source, then update.
- **As exact steps**: a file in `knowledge/recipes/`, with a recipe from the catalogue as its `source`. Copy an existing one; `python3 -m engine check <name>` says what is wrong.

### The sources by hand

`status` says "by hand" at these. Most are advice and rules in words, such as those of EFSA, RIVM and the Voedingscentrum: read the new version, and compare it with the numbers in `knowledge/` and `safety/`. The taste database has no fixed address: its card says where to look. The English cookbook and the Wikipedia articles are 220 MB of texts: [how to renew them](../catalogue/README.md#rebuilding-it).

### After an update

- **A test fails with "has a new edition"?** The number in that test was read by a person in the old edition. Look it up in the new file; is it right, then write it in the test.
- **Was a source taken over?** Look at `version:` on its card and at the attribution at the end of this page.
- **"Another form than before"?** The maker changed the file or the page. We keep the old data, so there is no hurry. The reader is in `pipeline/tables.py`, or the file that has the name of the source.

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
sqlite3 data/knowledge.db "SELECT amount, unit, food, record, folder FROM number_claim WHERE ingredient_id = 'leek' AND nutrient = 'vitamin-c'"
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
| [usda-retention](sources/usda-retention/source.yaml), America | Measured | What is left after cooking: **minerals, and whether the water is thrown away**. No open European table has that |
| [dutch-taste-database](sources/dutch-taste-database/source.yaml) | Measured | Taste of 627 foods by a trained panel |
| [rivm-footprint](sources/rivm-footprint/source.yaml), Netherlands | Calculated | Greenhouse gas, land and water per kilo |
| [agribalyse](sources/agribalyse/source.yaml), France | Calculated | The same, where RIVM has nothing |
| [flavorgraph](sources/flavorgraph/source.yaml) | Counted | What is used together, from about a million recipes |
| [wikibooks](sources/wikibooks/source.yaml) | Written | 3,699 recipes, and what the cookbook says about choosing, keeping and replacing. Texts in [catalogue/](../catalogue/README.md) |
| [public-domain-recipes](sources/public-domain-recipes/source.yaml) | Written | 382 home recipes, among them soups and stews. Texts in [catalogue/public-domain/](../catalogue/public-domain/) |
| [boston-cooking-school](sources/boston-cooking-school/source.yaml) | Written | 27 soups of an old cookbook (1896). Texts in [catalogue/boston/](../catalogue/boston/) |
| [wikipedia-food](sources/wikipedia-food/source.yaml) | Written | Spice mixes, flavour bases, wild plants |
| [wikidata](sources/wikidata/source.yaml) | Written | What it is, Latin name, a check of our Dutch name, and its number in eight other databases |
| [eu-season-calendar](sources/eu-season-calendar/source.yaml) | Written | Which fruit and vegetables are in season here, per season |
| [efsa-botanicals](sources/efsa-botanicals/source.yaml) | Written | Plants with substances EFSA wants looked at, with the part of the plant. **No judgement** about safe or unsafe |
| [dutch-cookbook](sources/dutch-cookbook/source.yaml) | Written | 568 Dutch recipes. Read by [dutchcookbook.py](../pipeline/dutchcookbook.py) with the words of [dutch-kitchen.yaml](../knowledge/dutch-kitchen.yaml) |
| [open-food-facts](sources/open-food-facts/source.yaml) | Written | A second opinion on allergens, vegan and vegetarian |

How many ingredients have what: [data report](../docs/data-report.md). The links by hand and by name are not checked by a person yet.

One nutrition profile comes from one table. An **empty place** in it may be filled from another table (`fill/fill.csv`, S10 in [sources.md](../docs/areas/sources.md)): the French table has no folate for an onion, five others do.
Only for the same food, never over a number that is there, never for energy, protein, fat and carbohydrate, and always with the name of that other table. No clear match means "not known", never zero.
A zero is not believed when the other tables have a number: Norway says 0 potassium for cream, Sweden 100. After a new edition or a new link: build, run `data/fill/fill.py`, and look at `git diff`.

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
2. Make `sources/<name>/` with the original files and a `source.yaml`. Copy an existing card; **`limits` is required**, a real sentence: what can this data not tell us?
3. Put the checksum of each file on the card: `shasum -a 256 <file>`.
4. Make `links/<name>.csv` if it has foods, if need be with only its first line; the build says which one. Leave out what is not a clear match.
5. A food table: write a reader in `pipeline/tables.py`, add it to `_ALL` and give it letters in `PREFIX`; say in `knowledge/nutrients.yaml`, under `called`, how this table names each nutrient; add its name to `TABLES` in `engine/knowledge.py` (the order there is the order of preference); the names are then linked by themselves. Something else: one `add_...` function in `pipeline/build.py` and a table in `schema.sql`.
6. Can a script get the next version? Then add a `fetch:` line to the card, like the others.
7. Build, and add a test with a value you read by hand in the original.

The build stops when a card misses something, a file was changed, a link points to nothing, or a food table gives no numbers.

The record of the RIVM footprint, like `nl:191`, is the row number in their sheet, because it has no codes. In a new edition those numbers can move; the links are made again by name, so only a line in `never.csv` has to be checked.

## Reports and web pages

The advice behind the goals, the safety rules and the allergens is not a dataset, but we keep a copy too, so the proof stays when a page disappears. Each maker has a card in `sources/`, and `documents:` says which source name in `knowledge/` or `safety/` stands on which file.
`copy: in git` means the licence allows sharing it. `copy: not in git` means it does not, or is not clear: the file is only in `~/sous-chef-sources/<name>/` on one Mac, and the card has its SHA-256. **That folder is not in git, so it needs its own backup.**
When the advice changes: read it again, change our rule, and then take the new copy.

## Attribution

Reports and pages: European Union (EUR-Lex); EFSA; BfR, CC BY 4.0; FSANZ, CC BY 4.0; WHO, CC BY-NC-SA 3.0 IGO; Morton and others 2018, CC BY-NC 4.0; ISSN 2017, CC BY 4.0. Not changed. See their cards.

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
