# Guidelines, sources and lineage

You decide what is true, and you can prove it. Every fact in the app leads back to a page that a person can open.

## Where to change what

| You want to change | File |
|---|---|
| Advice and daily amounts | `knowledge/guidelines.yaml`, `daily-intake.yaml`, `reference-intakes.yaml` |
| The rules for a weekly goal: energy, protein, sport, upper limits, the percent in the dish filter, and pretend people to test with | [weekly-goals.yaml](../../knowledge/weekly-goals.yaml) |
| Which allergens an official source confirms, and which are only our draft | [allergen-checks.yaml](../../knowledge/allergen-checks.yaml) |
| Our own copy of a report or web page | `data/sources/<name>/source.yaml`. `copy: not in git` = the file is in `~/sous-chef-sources/` on the Mac |
| Safety rules, and where they come from | `safety/rules.yaml`, `safety/sources.yaml` |
| The ingredients, their other names and allergens | [ingredients.txt](../../data/ingredients.txt) |
| Which food in a table is our ingredient | `data/links/*.csv`; what must never be linked: `never.csv`, `never-values.csv` |
| Which other table fills an empty number | [fill.py](../../data/fill/fill.py) has the rules, `fill.csv` is what comes out |
| What a cup, a piece or a slice weighs | [weights.py](../../data/fill/weights.py) has the choices, `weights.csv` is what comes out |
| A normal portion per kind of dish and per kind of food | [portions.yaml](../../knowledge/portions.yaml). [portions.py](../../data/fill/portions.py) tests it on our own recipes |
| What the search box reads as a dish or an everyday word | [search-words.yaml](../../knowledge/search-words.yaml), by hand. [test_sources_search.py](../../tests/test_sources_search.py) says when an entry finds nothing |
| How long a food keeps, and which foods have a use-by date | [storage.py](../../data/fill/storage.py) writes `storage.csv`; every number with its words and page |
| For how many people or pieces, where the app cannot read it | [servings.py](../../data/fill/servings.py) has the rules and what was read by hand, `servings.csv` is what comes out |
| What stays after cooking | [cooking.yaml](../../knowledge/cooking.yaml) has the kinds of food and the choices, [cooking.py](../../data/fill/cooking.py) takes the numbers out of the tables, `cooking.csv` and `cooking-weight.csv` are what comes out |
| A recipe of our own | The text in `catalogue/own/`, the exact steps with the source of each in `knowledge/recipes/`. It comes before the recipes of others that make the same thing |
| What we may show of a source, and its licence | The card, and the list [data/sources/README.md](../../data/sources/README.md) |
| A new dataset | [data/README.md](../../data/README.md). The original file is never edited |
| Recipes and articles | `catalogue/`, made by scripts: fix the script (engine), not the text |

## Fixed

- Official sources only: Dutch first, then European, then the rest. USDA last.
- Read it in the source itself, with the date and the place in it. Never a number from an AI's memory.
- No rule = unknown. Allergens only "contains", "may contain" or "unknown", never "free from".
- A link chosen by AI says so until a person checked it (`python3 -m pipeline review 20`).
- Conditions that somebody must accept (NEVO, Portie-online): only Cédric can do that. Look at the licence before a file goes in this public repo.
- Never say that a wild plant is safe to pick.

## To do

| What | Why |
|---|---|
| Allergens after the first 300 ingredients, and a person who looks at the first 300 | They are checked by AI in the sources |
| Weights and portions from Portie-online (RIVM), the Dutch list of what a slice, a piece or a portion weighs | Cédric has to look at its conditions first: only unchanged, with the name and the version. Now our portions are Norwegian. Now 60 of our 101 new weights come from America |
| Seasons: only 25 ingredients have one | Needs a better source |
| How long food keeps: no official Dutch table found yet | The kitchen could then propose dates |

## Decisions

| # | Date | Decision | Status |
|---|---|---|---|
| S1 | 2026-12-27 | Goals start from EFSA (EU). The Dutch numbers are next to them, as a second choice | Agreed ("the EU numbers are good") |
| S2 | 2026-12-27 | Protein is 0.83 g per kg. For strength training 1.6, only when you choose it, and shown as "advice for sport, not an official norm" | Proposed. The Health Council has no number for sport; the 1.6 is from the Voedingscentrum |
| S3 | 2026-12-27 | Protein counts your own weight up to BMI 25, not above it | Proposed, our own choice. The official tables use a healthy weight too |
| S4 | 2026-12-27 | No sex given: energy is the middle of the formula for men and women, shown with both ends. Other nutrients take the highest | Proposed, our own choice |
| S5 | 2026-12-27 | Outside a healthy weight the energy is still calculated, with a warning. Under 18, pregnant, breastfeeding or ill: nothing is filled in | Proposed, our own choice |
| S6 | 2026-12-27 | Vitamin D, iodine, B3, B5, E, phosphorus, manganese and selenium are no weekly goal. The first screen shows energy, protein, fibre and saturated fat | Proposed. Reasons in the file; for five of them the Health Council itself advises against using the number |
| S7 | 2026-12-27 | "15% of goal" in the dish filter is one serving next to the EFSA amount for one day, by sex and age, not the food label. Vitamin D, E and selenium may be in it, each with a short note | Proposed. EFSA follows S1. A filter says what is in a dish, not that you lack something |
| S8 | 2026-12-27 | Over 100% is called "more than a whole day", not better. Above the upper limit there is a calm warning, for seven nutrients; for vitamin A only retinol counts | Proposed. Words and the list: `dish_filter` in weekly-goals.yaml |
| S9 | 2026-12-27 | An allergen stands on one of three lists: contains, check the label, or not on the EU list. An official source may add a warning; it never takes one of our own away | Proposed. A warning too many costs a look at the label, one too few can hurt someone |
| S10 | 2026-12-27 | An empty place in a nutrition profile may be filled from another table: the same food, Europe first, never over a number that is there, and the page says which table. This changes 53 and 62 in decisions.md, "never mixed" | Proposed. Without it 219 of 694 dishes have all eleven nutrients of the filter, with it 609. Tables measure in slightly other ways, so a filled number is a bit less exact |
| S11 | 2026-12-28 | A recipe that does not say for how many people it is: show the whole dish, and **one normal portion** ("a bowl of soup, 350 g"). Not "estimate: 4 people": tested on our recipes that do say it, such a guess is more than 1.5 times wrong in 40 to 45 of 100 soups and main dishes, and more often for desserts and sauces | Proposed |
| S12 | 2026-12-28 | Cooking counts roughly, with average factors: Sweden for six vitamins in fried, baked and grilled food, America for minerals and for everything cooked in water. No factor = counted raw, and the page says so. The more complete German table (Bognár, 2002) is not used: its licence allows only scientific and own use | Proposed. He asked for the rough count, the lineage and the disclaimer himself; the choice of tables is ours |
| S13 | 2026-12-28 | Of a source that is not open we show only facts in our own words, with a link, and never a sentence, a table or a picture. Text that we do copy names its page, its licence and what we changed | Proposed |
| S14 | 2026-12-28 | The pizza dough of the app is a Neapolitan one: only 00 flour, water, salt and yeast. The recipes with sugar, oil or cornmeal stay, but not as the first answer | Asked for by Cédric; the amounts and the advice for a home oven are Proposed |
| S15 | 2026-12-30 | More open recipes: the public domain collection of ronaldl29, not based.cooking (mostly the same files). No photos, no names of writers. Left out: what says it comes from elsewhere or repeats Wikibooks, home canning, health claims, and a dish we have at least as complete | More recipes, soups first: asked for by Cédric. The choice of collection and what is left out are Proposed |
| S16 | 2026-12-31 | Soups of the Boston Cooking-School Cook Book become recipes, in the words and amounts of the book, marked as an old book. Left out: soups we have, near copies, barely cooked egg or shellfish, bitter almonds, no amounts, washing raw meat | Old food safety advice never wins over `safety/`; when in doubt the recipe is out. The choice and what is left out are Proposed |
| S18 | 2026-12-31 | Search words are one hand-made file: other names of dishes we have (the English and Dutch names on Wikidata, and our own, marked) and everyday words that mean a filter. A word with no fact behind it, such as kerst or pittig, lists dishes by their title. "lunch" and "healthy" mean nothing | Proposed |
| S19 | 2026-12-31 | Fresh meat and fish get no estimate of days, we ask for the date on the pack. Days come only from a source we may copy: for now the Wikibooks Cookbook, which is no official source, so they may only be shown as an estimate with its name. Of a range the shortest. The Voedingscentrum's and FoodKeeper's numbers are not in the repo | The first sentence is the plan's; keeping the Voedingscentrum out is the main chat's careful default until Cédric answers; the rest is Proposed |
