# What the filter needs: one list for all chats

Cédric, 27 December 2026: engine makes the data model fit for everything the filter filters on, sources gets the missing data from real official sources with our own copy, and when that is done UX builds the filter.
The filter is [round 11](../../mockup/journey/11-the-quiet-cabinet/index.html). The details of each point, with the counts, are in [ux.md](ux.md#what-version-1-of-the-filter-needs). **The state is only kept here.**

## The order

1. **Now, at the same time.** Engine: its points with a 1. Sources: copies of what we already use, then its points. UX: checks this list against round 11, then builds the new kitchen page (not the filter).
2. **Check.** The main chat checks every point below: it has its data, or the app says "not known".
3. **UX builds the filter.** Cédric tries it. Then it goes live.

## The list

Change only the rows of your own part. State: open, busy, ready (with the function or file, and how many of the 4,267 recipes or 1,734 ingredients it covers), or not possible (with why).

### Engine

| # | First | What | Needs | State |
|---|---|---|---|---|
| D1 | 1 | Date added and last used | | ready: `kitchen.dates()` |
| D4 | 1 | More cuisines at once, a region, a continent | | ready: `Wish(cuisine=...)`, `tree(k)` in `engine/cuisines.py`. 2,159 of 4,267 recipes name a cuisine |
| D5 | 1 | Allergies in the filter. Never "free from" | D17 | ready: `Wish(allergies=...)`. No person checked the allergen lists; 100 foods are compared with official sources, and the answer says so. Factory-made food gives "check the label: bacon" (E14). A dish with an unclear line is unknown: for milk 689 of the 3,643 dishes the search looks at |
| D6 | 1 | "I do not like" | | ready: `Wish(without=...)`, `kitchen.dislike()`. Unknown for 448 of 3,643 dishes with tomato. The search by name is `/suggest` |
| D7 | 1 | Own quick picks | | ready: `kitchen.save_pick()`, `Filters.choices()`, `Filters.pick()` |
| D8 | 1 | Own standard for energy and macros | | ready: `kitchen.per_serving()`. The filter that uses it is D3 |
| D2 | 1 | Nutrition per serving, complete or not | D13 | ready: `filters.serving(recipe, you)`, counted when the database is built. 694 of 4,267 recipes have numbers; energy is complete for about 500 of them, protein 550, iron 490, selenium 150. The others say why not: 2,641 do not say for how many people |
| D3 | 1 | The nutrition filter, "over my goal" too | D2, D13, D14 | ready: `Wish(per_serving=..., of_day=...)`. Of the 3,643 dishes the search looks at: at most 700 kcal is a sure yes for 438, at least 15% iron for 178, unknown for about 3,100 |
| D9 | 1 | Fast enough while a slider moves | all above | ready: `filters.count()`. The first search takes 0.3 s on the Mac, each step of a slider after that less than 0.01 s. Not measured on the server |
| D20 | 1 | Sex, age and "after menopause" in the profile, so that "15% of goal" is his own. Today the app only keeps which official table he compares with. Empty = the highest amount, as D13 says | D13 | ready: `kitchen.about()`, `kitchen.set_about()`. Year of birth, not age, so it stays right |
| D21 | 1 | "Also show the ones we do not know", for each filter apart and not only for nutrition. Today only a sure yes is shown. Never for allergies | | ready: `Wish(maybe=(...))`, and `filters.notes()` for what to say on the card |
| D22 | 1 | How many dishes each quick pick gives: the page asks for 5 to 15 whole filters at once | D7, D9 | ready: `filters.count(stock, [wishes])`, 15 whole filters in 0.05 s after the first search |
| D10 | 2 | Recipes that do not say for how many people | | open |
| D11 | 2 | Heavy ingredients without a weight | D16 | open |
| D12 | 2 | A time from the steps, marked as an estimate | | open |

### Sources

| # | First | What | State |
|---|---|---|---|
| D0 | 1 | Our own copy of every source behind `knowledge/weekly-goals.yaml` and `safety/`, see the rules below | ready: 15 cards in `data/sources/`, 6 with the file in git and 9 only on the Mac; `tests/test_sources_copies.py` |
| D13 | 1 | Which daily goal belongs to "15% of goal" | ready: `dish_filter` in `knowledge/weekly-goals.yaml`; S7 proposed |
| D14 | 1 | What to say above the goal, and the upper limits | ready: the same place; S8 proposed |
| D17 | 1 | Allergens of the 100 most used ingredients, then the next | ready for the first 300: `knowledge/allergen-checks.yaml`; the other 1,434 are open. Checked by AI in the sources, not by a person |
| D15 | 1 | Missing values, the foods in most recipes first | ready: `data/fill/fill.csv`, 1,592 numbers for 512 ingredients. It works when engine reads it. Of the 694 dishes all eleven nutrients of the filter are then known for 609, was 219; folate for 679, was 162. S10 proposed |
| D16 | 1 | Weights of a cup, a piece, a slice | ready: `data/fill/weights.csv`, 133 weights for 121 ingredients (32 of them in wave 3, from the list of what stops most recipes). It works when engine reads it: the dishes with numbers go from 694 to 752. Most others are stopped by something else, see the note below |
| D18 | 3 | Cuisines over borders and regional kitchens | open |

### UX

| # | First | What | State |
|---|---|---|---|
| D19 | 1 | Compare this list with every choice in round 11. Is something missing? Add it here with a new number, and tell its owner | ready: every choice compared, D20 to D22 added, notes below |

Notes from D19, for points that are already in the list:

- **D5:** an allergy from the profile can be switched off for now. That does not change the profile.
- **D7:** a quick pick also keeps a picture (the id of an ingredient) and can be changed. It keeps only the filters that he ticked, so "at home" may stay as it is.
- **D8:** the same goes for the diet that is there already: a change is only for now, until he presses "make this my standard".
- **D14, D15:** the upper limit of vitamin A needs retinol, so D2 has to give retinol too, or "not known".
- **D10, D11, D16:** a missing weight is not the main reason that a dish has no numbers. 2,641 recipes do not say for how many people they are, and in 1,295 lines with a heavy food the app is not sure which food is meant ("2 cups fettuccini pasta").
- **D18:** the quick pick "Mediterranean" of round 11 needs it. UX leaves that quick pick out until D18 is ready, so D18 may stay "later".
- **Nothing missing for:** at home, duration, effort, tools, diet, the map, and the pictures on a dish.

## Rules for a source and its copy

- **Dutch official first, then European** (EFSA, the EU, national food tables of European countries). USDA only when none of them has it, and then say so. "Official" is the body that publishes it; food data has no certificate.
- **Read it in the source itself.** Every value leads back to a source, a table or page, and a date. Never a number from an AI. Not found = "not known". An empty cell is not a zero.
- **The licence decides where the copy goes.** This repo is public.
  - May be shared again: the original file in `data/sources/<name>/`, never edited, with a `source.yaml` that also has the licence, the link where that licence is written, the date and the SHA-256.
  - May not, or not clear: the file goes to `~/sous-chef-sources/<name>/` on the Mac of Cédric, never in git. Git gets the same `source.yaml`, with `copy: not in git` and why.
- **Conditions, accounts and payment** are for Cédric only (NEVO asks for that). Write down what he would accept and what it would give us, and go on with something else.
- Files over 20 MB: ask the main chat first. No personal details in a web request.
- A test checks that each copy in git still has its SHA-256.
