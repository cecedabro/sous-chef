# Engine and data model

You decide how the app works: the tables, the scripts, the search and the calculations. Read [06-engine.md](../06-engine.md) first.

## Where to change what

| You want to change | File |
|---|---|
| A table | [schema.sql](../../data/schema.sql), then the part of `pipeline/` that fills it |
| A question to the data | `engine/knowledge.py`, the only file in `engine/` with SQL |
| Reading recipes, amounts, safety, taste | `engine/`: no AI, no web, no screen |
| Search, tonight, goals, your kitchen, the AI helper | `app/logic/`: knows the user, but no HTML |
| Which words name a kitchen tool, in English and Dutch | `knowledge/tools.yaml`, read by `engine/tools.py`. Check it by hand: `tools/sample_tools.py` |
| When a dish is easy, some work or a project | `engine/effort.py`, the borders are on top |
| A filter for dishes, and what it hides | `app/logic/filters.py` |
| What is in one serving, and when we say that we do not know | `engine/portion.py`, counted by `pipeline/portions.py` |
| What you need in a day, by sex and age | `of_a_day` in `app/logic/goals.py`; the numbers are in `knowledge/weekly-goals.yaml` |
| Numbers and weights from another table, for empty places | `pipeline/fill.py` reads `data/fill/`, made by the sources chat |
| The country of a cuisine | `knowledge/cuisine-places.yaml` |
| How the data is built from the sources | `pipeline/`, everything with `python3 -m pipeline` |

## Fixed

- Text files are the truth, the database is built from them. Everything must run from scripts, without an AI.
- Every answer has a reason (`because`) and a source. Not known is not known, never zero.
- The strictest safety rule wins. A number without a source from the sources chat does not go in.
- The user's data is in `app/logic/kitchen.py` only, on his own server. A change there must work with the kitchen he already has: add, never drop.
- Tell UX what a new function gives: name, input and an example of the answer, in your hand-over.

## To do, from [the feedback of 12:26](../feedback/2026-12-27-1226.md)

| Point | What | Needs first |
|---|---|---|
| 10 | **Built:** tools for each recipe, with the sentence that proves it, and which ones you have. See [06-engine.md, section 11](../06-engine.md) | UX: the pages |
| 8 | **Built:** effort in three steps with the reason, and filters for cuisine, what is at home, time, effort, diet and tools | UX: the pages |
| 9 | **Built:** dishes per cuisine with country and region; 2,159 of 4,267 recipes name one | UX: the map |
| 2 | Weekly profiles: filled in from body and lifestyle, changed by hand, saved under a name | Sources: the rules |
| 11 | **Built:** share of the day and the week for one serving, `goals.shares`. Energy and protein still next to the EU food label, until there are weekly profiles | UX: the bars |
| Wave 2: 11, 13 | **Built:** the pans that matter, `k.recipe_vessels`, and "make it yourself", `finder.homemade` | UX: the recipe page |
| D1 | **Built:** when each thing in the kitchen came in, and when you last cooked with it: `Kitchen.dates()` | UX: the kitchen box |
| D4–D8 | **Built:** more cuisines, regions and continents; allergies; "I do not like"; own quick picks; own standard for one serving. The state of all points is in [filter-data.md](filter-data.md) | UX: the filter |
| D2, D3, D9, D20–D22 | **Built:** nutrition in one serving, the filters on it, your sex and year of birth, "also show what we do not know", and fast counts. See [06-engine.md](../06-engine.md) | UX: the filter |

## What the nutrition functions give

| Name | Input | Example answer |
|---|---|---|
| `filters.serving(recipe, you)` | a recipe, and `kitchen.about()` | `Serving(known=True, because=('counted before cooking, for 4 people', ...), servings=4, parts={'iron': Part(name='Iron', amount=4.1, unit='mg', complete=True, missing=(), goal=16, percent=26, note='', say='')})`. Or `known=False`, with the reason in `because` |
| `Wish(per_serving={'energy-kcal': (None, 700)})` | at least, at most. Energy, protein, carbohydrate, fat, fibre | `Answer('no', ('Energy: 812 kcal in one serving',))` |
| `Wish(of_day={'iron': 15})` | 15, 50, 100 or `'over'`, from `goals.STEPS` | `Answer('unknown', ('Iron: at least 9% of a day in one serving, no number for rice',))` |
| `Wish(maybe=('per_serving',))` | filters of which the unknown dishes are shown too. Never allergies | |
| `goals.of_a_day(you)` | | `{'iron': Goal(name='Iron', amount=16, unit='mg', note='', because='EFSA: women, 40 years', url='https://...'), ...}` |
| `kitchen.set_about(sex='women', born=1986, after_menopause=False)` | only what changes; `None` takes it off | `kitchen.about()` → `{'sex': 'women', 'age': 40}` |
| `filters.count(stock, [wish, ...], **search)` | whole wishes | `[Count(shown=214, unsure=160), ...]` |
| `filters.notes(hit, wish)` | a dish that is shown | `{'allergies': ('check the label: bacon',)}` |

## What the recipe page can ask

| Name | Input | Example answer |
|---|---|---|
| `goals.shares(k.recipe_servings[recipe], k.nutrients, kitchen.about())` | one dish, and you | the bars, the most important first: `[Share(id='protein', name='Protein', amount=18.0, unit='g', day=50, percent_day=36, percent_week=5, limit=False, complete=True, missing=(), first=True, note='', because='the EU food label, one number for all adults', url='https://...'), ...]`. `limit` = no more than this. `first` = show at once. `[]` = no numbers, the reason is in `k.recipe_servings[recipe].why` |
| `finder.homemade.ways(ingredient, on=recipe)` | an ingredient of the recipe on the page | `[Way(recipe='p/pizza-dough', title='Pizza Dough', makes='pizza-dough', sure='same', because='the recipe is called "Pizza Dough"')]`, the surest first. `nearly` = say `because` with it. `a kind` = chicken stock, when the dish asks for stock. `[]` = no recipe |
| `k.recipe_vessels.get(recipe)` | | `(Need(tool='large-pot', need='needed', one_of=None, how='named', where='step', sentence='Boil the pasta in a large pot.'),)`; names in `tools.VESSELS[need.tool]['en']`. `()` = none that matters, `None` = not known. The machines are in `k.recipe_tools`, the same shape |

`k.nutrition(i).filled` says which numbers come from another table: `{'folate': Filled(source='norwegian-food-table', food='Onion, Norwegian, raw', code='no:06.042', url='https://...', match='same')}`. A page that shows such a number must name that table.

## Decisions

| # | Date | Decision | Status |
|---|---|---|---|
| E1 | 2026-12-27 | A tool is needed, one of a few, or optional. "A wok or a pan" makes the wok optional, because everybody has a pan. The notes of a recipe are not read | Proposed |
| E2 | 2026-12-27 | Pans, bowls, knives, a whisk and a sieve are no tools in our list: a list with a knife on it for every dish says nothing | Proposed |
| E3 | 2026-12-27 | Effort gives 0 to 2 points each for steps, techniques and time. No time known gives no points and is said, so such a dish may be more work than it looks | Proposed |
| E4 | 2026-12-27 | A filter shows only what surely fits, and counts apart what does not fit and what we do not know | Proposed |
| E5 | 2026-12-27 | "All at home", "buy a few" and "buy more" are 0, at most 3 and at most 8 things to buy. A line we do not understand counts as a thing you may have to buy | Proposed |
| E6 | 2026-12-27 | Tools are kept as yes or no for each tool. A tool that was never asked is not known, also one that we add later | Proposed |
| E7 | 2026-12-27 | Tonight follows the standard diet and leaves out dishes that need a tool you said no to. Nothing changes until you fill them in | Proposed |
| E8 | 2026-12-27 | Congolese and Korean light up two countries; Jewish is counted but has no country | Proposed |
| E9 | 2026-12-27 | "Added" starts again when a thing was gone, or was bought from the shopping list. "Last used" is a dish you logged since then; eating leftovers does not count | Proposed |
| E10 | 2026-12-27 | An allergy filter hides a dish with one line that we do not fully understand. "I do not like" is milder: it only doubts a line that we do not understand at all | Proposed |
| E11 | 2026-12-27 | "I do not like tomato" also leaves out what is made from it, and a dish where it is one of two choices | Proposed |
| E12 | 2026-12-27 | A quick pick keeps only what you ticked, or else what differs from Me, and never allergies or tools. So a new allergy also holds for an old quick pick | Proposed |
| E13 | 2026-12-27 | Tonight leaves out what you do not like | Proposed |
| E14 | 2026-12-27 | Allergy filter: a dish with factory-made food that differs per brand, such as bacon, is shown with "check the label: bacon" when we know of no such allergen in it. Built | Agreed |
| E15 | 2026-12-27 | A number with a food missing is "at least". Enough for a sure yes on "at least" or a sure no on "at most", never the other way round | Proposed |
| E16 | 2026-12-27 | A food without a number is named from 25 g in one serving. A line without a weight is named, except seasoning, or when 25 g of it has less than 5% of a day | Proposed |
| E17 | 2026-12-27 | Your own standard for one serving never hides the dishes that we cannot count: they stay and say so. Ask for a vitamin, and they go | Proposed |
| E18 | 2026-12-27 | Pans and trays are shown when the recipe asks for a size or kind that matters: large pot, large frying pan, baking tray, oven dish, roasting pan, wire rack, non-stick, cast iron. Changes E2. Never a filter, and nobody is asked if they have one | Proposed |
| E19 | 2026-12-27 | "Make it yourself" links by name, and says how sure it is. Never to a recipe that needs the thing itself, never in a circle | Proposed |
| E20 | 2026-12-27 | Energy, protein, fat and carbohydrate are compared with the EU food label until we know your weight and how much you move. All others with EFSA, for your sex and age | Proposed |
