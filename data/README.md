# Data

Everything the app knows comes from here, and can be traced back to here.

| Folder or file | What | Who changes it |
|---|---|---|
| `sources/<name>/` | One folder per dataset: the **original files, never edited**, and a card `source.yaml` | Only when a new version comes out |
| `links/<name>.csv` | Which item in that dataset is which ingredient of ours | People and AI, by hand |
| `ingredients.txt` | Our own ingredient list | By hand |
| `schema.sql` | The tables of the database | With the build script |
| `knowledge.db` | The database. Built from all of the above, not in git | Only `python3 tools/build_knowledge.py` |

## What we have

| Dataset | Kind | Gives | Licence |
|---|---|---|---|
| [dutch-taste-database](sources/dutch-taste-database/source.yaml) | Measured | Taste of 627 foods by a trained panel. 134 of our ingredients are linked | CC BY-SA 4.0 |
| [ciqual](sources/ciqual/source.yaml) | Measured | Nutrition of 3,484 foods, 74 nutrients. First choice | Licence Ouverte |
| [norwegian-food-table](sources/norwegian-food-table/source.yaml) | Measured | Nutrition of 2,121 foods, second choice. Also what a piece, a clove or a spoon weighs | CC BY 4.0 |
| [cofid](sources/cofid/source.yaml) | Measured | Nutrition of 2,887 foods from Britain, third choice | Open Government Licence 3.0 |
| [wikidata](sources/wikidata/source.yaml) | Written | What an ingredient is, Latin name, a check of our Dutch name, links to Wikipedia | CC0 |
| [open-food-facts](sources/open-food-facts/source.yaml) | Written | A second opinion on allergens, vegan and vegetarian | ODbL 1.0 |
| [flavorgraph](sources/flavorgraph/source.yaml) | Counted | What is used together, from about a million recipes | Apache 2.0 |
| [wikipedia-food](sources/wikipedia-food/source.yaml) | Written | Spice mixes, flavour bases, wild plants. The texts are in [catalogue/](../catalogue/README.md) | CC BY-SA 4.0 |
| [wikibooks](sources/wikibooks/source.yaml) | Written | 3,699 recipes. The texts are in [catalogue/](../catalogue/README.md) | CC BY-SA 4.0 |

How far we are: of our 1,726 ingredients, counted on 2026-12-26:

| What | How many |
|---|---|
| Own nutrition profile | 996 |
| With what is borrowed from the family (a fusilli borrows from pasta, and says so) | 1,187; that covers 95% of the ingredient lines in our recipes that we recognise |
| What a piece, slice, spoon or decilitre weighs | 310 |
| Wikidata number | 1,257, with 390 Latin names |
| Our Dutch name is the same as theirs | 914. Another word: 188, often both are right |
| Vegan or vegetarian known | 1,054 |

The links are drafts by the AI, read once by the AI, not yet checked by a person.

One nutrition profile always comes from one table; we never mix tables. No clear match means "not known", never zero.

*Measured*, *counted* and *written* are different kinds of proof. The app always shows which one it is.

## Adding a dataset

1. Check that the licence allows it in a public repo. If not, it goes in `private/`, which git ignores.
2. Make `sources/<name>/` with the original files and a `source.yaml`. Copy an existing card; **`limits` is required**: what can this data not tell us?
3. Put the checksum of each file on the card: `shasum -a 256 <file>`.
4. Make `links/<name>.csv` if it has foods. Leave out what is not a clear match.
5. Add one `add_...` function in `tools/build_knowledge.py` and a table in `schema.sql`.
6. Build, and add a test with a value you read by hand in the original.

The build stops when a card misses something, a file was changed, or a link points to nothing.

## Attribution

Nutrition: Anses. 2025. Ciqual French food composition table, [doi.org/10.5281/zenodo.17550133](https://doi.org/10.5281/zenodo.17550133). The original is unchanged;
the link table is ours.

Norwegian Food Composition Table 2026, Norwegian Food Safety Authority, [matvaretabellen.no](https://www.matvaretabellen.no/en/), CC BY 4.0. Compressed, not changed.

McCance and Widdowson's Composition of Foods Integrated Dataset 2021. Contains public sector information licensed under the
[Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

Ingredient taxonomy: © [Open Food Facts](https://world.openfoodfacts.org) contributors, [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Compressed, not changed.
A database made with it, such as our built `knowledge.db`, falls under the same licence when somebody publishes it. We do not publish it.

Taste scores: Mars, M., de Graaf, C., Teo, P.S., van Langeveld, A.W.B. (2020), *Taste, Fat and Texture Database*, DANS,
[doi.org/10.17026/dans-xst-ughm](https://doi.org/10.17026/dans-xst-ughm), CC BY-SA 4.0. The original is unchanged; our link table is an addition
under the same licence.
