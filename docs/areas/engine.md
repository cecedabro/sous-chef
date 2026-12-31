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
- The user's data is in `app/logic/kitchen.py` only, on his own server. A change there must work with the kitchen he already has: add, never drop. When a rule inside a table must change, the table is written again as in `_renew_levels`: one transaction, every row compared, and a test on a file of the old version in `tests/old/`.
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
| `goals.daily(kitchen.about())` | you | every amount of a day, from one place: `{'iron': Daily(amount=16, unit='mg', name='Iron', who='EFSA: women, 40 years', url=..., limit=False)}`. EFSA, and the EU food label where EFSA has none. The filter, Cook, the week and the nutrient pages all read it. `dossier(book, i, goals.daily(you))` works too |
| `goals.shares(k.recipe_servings[recipe], k.nutrients, kitchen.about())` | one dish, and you | the bars, the most important first: `[Share(id='protein', name='Protein', amount=18.0, unit='g', day=50, percent_day=36, percent_week=5, limit=False, complete=True, missing=(), first=True, note='', because='the EU food label, one number for all adults', url='https://...'), ...]`. `limit` = no more than this. `first` = show at once. `[]` = no numbers, the reason is in `k.recipe_servings[recipe].why` |
| `finder.homemade.ways(ingredient, on=recipe)` | an ingredient of the recipe on the page | `[Way(recipe='p/pizza-dough', title='Pizza Dough', makes='pizza-dough', sure='same', because='the recipe is called "Pizza Dough"')]`, the surest first. `nearly` = say `because` with it. `a kind` = chicken stock, when the dish asks for stock. `[]` = no recipe |
| `k.recipe_vessels.get(recipe)` | | `(Need(tool='large-pot', need='needed', one_of=None, how='named', where='step', sentence='Boil the pasta in a large pot.'),)`; names in `tools.VESSELS[need.tool]['en']`. `()` = none that matters, `None` = not known. The machines are in `k.recipe_tools`, the same shape |

`k.nutrition(i).filled` says which numbers come from another table: `{'folate': Filled(source='norwegian-food-table', food='Onion, Norwegian, raw', code='no:06.042', url='https://...', match='same')}`. A page that shows such a number must name that table.

## Wave 3: the names

### 1. Saved recipes, and how far you were. Built

Everything is in the kitchen database, so the phone and the laptop show the same. A step has the number that the page shows: 1 is the first.

| Name | Input | Example answer |
|---|---|---|
| `kitchen.save_recipe(recipe, title)`, `kitchen.unsave_recipe(recipe)` | save, and take off. Twice is no problem | |
| `kitchen.saved()` | | the newest first: `[{'recipe': 'f/fish-pie', 'title': 'Fish Pie', 'at': '2026-12-28T10:12:00'}, ...]`. Is this one saved: `recipe in {x['recipe'] for x in kitchen.saved()}` |
| `kitchen.tick(recipe, title, steps, step, on=True, factor=None)` | at each tap. `steps`: how many the recipe has. `on=False` takes the tick away. `factor`: 2 = twice the recipe, as in the plan; `None` leaves it as it was. Without `step` it only keeps the factor | the same as `progress` |
| `kitchen.progress(recipe)` | the recipe on the page | `{'recipe': 'f/fish-pie', 'title': 'Fish Pie', 'done': [1, 2, 3], 'steps': 9, 'next': 4, 'factor': 1.0, 'started': '2026-12-28T17:50:00', 'at': '2026-12-28T18:05:00'}`. `next` is the first step without a tick, `None` when all are ticked. `None` = not started, finished, or quiet |
| `kitchen.going()` | for the line "go on with Fish Pie, step 4 of 9" | the same, for every dish you are busy with, the last tap first. `[]` = no line |
| `kitchen.finish(recipe)` | done, without logging it. Logging the meal does this by itself, and undo takes it back | |
| `kitchen.stop(recipe)` | "not now": forget the ticks | |

A dish without a tap for 24 hours goes quiet by itself. The next tick starts it again from the beginning. A recipe can disappear from the catalogue: check `recipe in finder.info` before you link to it.

### 2. Who gives how much. Built, in pull request 22. How it was cooked: pull request 26

| Name | Input | Example answer |
|---|---|---|
| `filters.breakdown(recipe, nutrient)` | the number that is tapped | `Breakdown(name='Iron', unit='mg', total=4.1, per='serving', servings=4, complete=False, gives=(Gives(ingredient='lentil', name='lentil', line='300 g lentils', grams=75.0, amount=2.9, share=71, food='Lentils, dried', state='dried', source='ciqual', url='https://...', close=False), ...), without=('stock cube: no number for it',))`, the most first. The amounts add up to `total` |
| `k.recipe_servings[recipe].per` | | `'serving'`: the recipe says for how many people. `'dish'`: it does not, so all numbers are for the whole dish; never show those next to a day. `''`: no numbers, and `.why` says why. `.pieces` and `.piece`: 12 and `'muffins'`, or `None` and `''` |
| `filters.whole_dish(recipe)` | | `{'iron': Part(name='Iron', amount=16.4, unit='mg', complete=False, missing=('rice',), goal=None, percent=None, ...), ...}`, only when `per` is `'dish'`; else `{}` |
| `filters.normal_portion(recipe)` | | `NormalPortion(words='a bowl of soup', grams=350, dish=1700, parts={'iron': Part(...)}, says='A normal portion of this kind of dish ...', url=...)`, or `None`. Only for a `'dish'`. No goal and no percent. Show `says` with it |

Pull request 26 adds to each row of `gives`: `cooked` (`'boiled, the water thrown away'`, `'not cooked'`, or `None` = we do not know), `change` (`-25` in percent, in `amount` already; `None` = not known and so not counted, never 0 for that), `why` (one sentence, always filled), `factor` and `factor_row` (the table and its line, `''` = none) and `sentence` (the words of the recipe). `Breakdown.says` is the line that always stands with it.

### 3. Search in the ingredients. Built, in pull request 24

| Name | Input | Example answer |
|---|---|---|
| `foods = Foods(finder)`, from `app/logic/foods.py` | once, at the start | |
| `foods.count(stock, wish, per='100 g', text='')` | | `41`, for the button |
| `foods.standard(kitchen, **more)` | | the wish to start with: allergies and diet from Me |
| `foods.find(stock, wish, sort='name', per='100 g', text='', least_first=False, limit=None)` | `wish`: `FoodWish(least={'iron': 5}, most={}, group=('vegetable',), season='winter', home=False, diet='vegan', allergies=('nut',), numbers='', state='', maybe=())`. `sort`: `'name'` or a nutrient, the most first. `per`: `'100 g'` or `'portion'`. `numbers`: `''`, `'known'` or `'unknown'`. `state`: `''` = as you buy it, or `'cooked'`. `maybe`: also show what we do not know, never for allergies. A wrong word gives a `ValueError` | `FoundFoods(hits=(FoodHit(id='spearmint', name='spearmint', amount=87.5, unit='mg', per='100 g', grams=100, state='dried', food='Spearmint, dried', source='usda-sr-legacy', url=None, close=False, less=False, small='you eat little of it: a teaspoon, dried is 1 g', notes=()), ...), total=172, unsure=0, hidden={'least': (1225, 337)}, unsorted=0)`. `hidden`: how many do not fit, how many we do not know. `less`: the table says "less than" |

Always show the state and the name of the food: soybeans are "raw" in the table and mean dry ones. With an allergy filter the page says once that this is no proof, and to read the label. The season is known for 25 ingredients only.

## Per 100 g: the names

| Name | Input | Example answer |
|---|---|---|
| `filters.per_100(recipe, kitchen.about())` | every recipe, and you | `Per100(known=True, because=(), grams=4360, may_miss=0, parts={'energy-kcal': Part(name='Energy', amount=170.6, unit='kcal', complete=False, missing=('vegetable oil',), ...)}, says='In 100 g of all ingredients together, ...')`. `known=False`: `parts` is `{}` and `because[0]` says why. Always show `says`. `goal` and `percent` are of a day, for these 100 g; `None` = no goal for it. With `missing` say "about, without vegetable oil", never "at least": the missing food has a weight too, so the real number can also be lower. `may_miss`: grams that can be missing in `grams` at most |
| `filters.serving(recipe, you).doubt` | a recipe with servings | `''`, or `'one serving would be 1,859 kcal, more than half of what an adult needs in a day. The recipe may be for more people than it says'`. Show it with the numbers of the portion |
| `filters.breakdown(recipe, nutrient, '100 g')` | the number that is tapped | the same as before, with `per='100 g'` |
| `Wish(per_100={'energy-kcal': (None, 200)})` | at least, at most. The highest numbers: `kitchen.PER_100` | a filter beside `per_serving`, with its own `maybe` |
| `kitchen.per_100()`, `kitchen.set_per_100({'protein': (8, None)})` | your own standard | as `per_serving`. A standard per serving that somebody has now stays; we cannot turn it into 100 g |

## The number behind every choice on Cook

`filters.counts(stock, wish, only=COUNTED, steps=(5, 10, 15), **search)` gives `{'cuisine': {'': Count(shown=812, unsure=0), 'greek': Count(...), 'Southern Europe': ...}, 'diet': {...}, 'effort': ..., 'tools': ..., 'minutes': ..., 'home': ..., 'meal': ...}`.

- Each number is what `filters.count` gives when you make that choice, with all other groups as they are and what is chosen now in the same group off. A test compares them.
- `''` is the number with that group off.
- `tools` is the exception: the number **without** that tool, with your other tools as they are.
- `steps`: the steps of the time slider. `minutes` stays the one of the search.
- `filters.warm(steps)` works out once what each choice says of every dish, about a second. Call it in the background when the app starts. After that all groups together take about 1 ms on the Mac, and 4 to 6 ms for a new choice, a new search or a change in the kitchen.
- `Wish(per_100={'iron': (2, None)})`: per 100 g also takes the vitamins and minerals of the filter, in the unit of `k.nutrients[n]`, compared with 2 decimals. Not in `kitchen.PER_100`, so nobody can make it a standard. Never call a dish a "source of" or "rich in" something.

## Soup, a kind of dish: the names

| Name | Input | Example answer |
|---|---|---|
| `Wish(dish='soup')` | `''` or one of `filters.DISHES` | every soup, also a borscht or a chowder. For a quick pick: `({'dish': 'soup'}, picture)` |
| `filters.counts(...)['dish']` | as the other groups | `{'': Count(...), 'soup': Count(shown=231, ...)}` |
| `finder.asked(text)` | the search box | `'tomatensoep'` and `'tomato soup'` → `(['tomato'], ['soup'], False)`. `read` stays for the lines of a recipe, where a can of tomato soup is one thing |
| `finder.soups` | | the recipes that are a soup, from `engine.recipe_text.is_soup(category, title)`. A new wrong one goes in `NO_SOUP` |

"ramen" typed alone is the dish: a title with the word, or ramen noodles in it. Titles first.

## The search box: what the page gets back

`app/logic/search.py` reads what is typed. `Search(finder).read(text, exact=False)` gives an `Asked`, the only thing the page needs.

| Field | Example for "snelle risoto zonder ui" | What the page does with it |
|---|---|---|
| `typed` | `'snelle risoto zonder ui'` | keeps it |
| `corrected` | `(('risoto', 'risotto'),)` | says "Showing risotto" and offers "Search for risoto instead": the same address with `exact=1` |
| `tags` | `(Tag(word='snelle', name='minutes', value=30),)` | the word leaves the search box and the filter is on, with its label and cross, as "vegan" already did |
| `left` | `'risoto'` | the words that stay in the box |
| `out`, `allergens` | `['onion']`, `[]` | as before: what must not be in it |
| `unknown` | `()`, or `('uie',)` | words after "zonder" that we do not know: say it, never guess |
| `stop` | `False` | something sounds like "leave this out" and we do not understand it ("penut free", "notenvrje"): show no dishes |
| `meant` | `''`, or `'peanut free cookies'` | only with `stop`: ask "Did you mean …?". Never searched by itself. `''` = no idea |
| `want`, `words`, `either`, `names`, `only` | `[]`, `['risotto']`, `False`, `(('risotto',),)`, `False` | only to pass on to `filters.find` |

`names`: the words as a name of a dish. A dish with them all in its title comes first, also without the food that the words would mean. `only`: the words stand together in a title ("chili con carne"), so it is that dish and not everything with chilli pepper. No dish left after the filters: the page searches again without `only`.

Lists: our small one is `app/logic/search-words.yaml`. The list of the sources chat, `knowledge/search-words.yaml`, is read when it is there: `dishes` (names, the titles that are that dish, and `not`) and `words` (`is`: a filter or the meal; or `titles`). The longest name in what is typed wins.

## A third kind of date, "estimate". Not built

For the photo of groceries (part 2 of [wave 4](wave-4.md)). Today `event.date_kind` may be `use_by` or `best_before`, by a `CHECK` in the table, and SQLite cannot change that.

**The change**, as `_renew_levels` did for "medium": one transaction with `BEGIN IMMEDIATE`; build `event_new` from the old table's own text with only the rule changed, so columns that we do not know stay; copy every row; compare both, row by row; only then drop and rename; anything wrong = roll back. Recognise a new table by `'estimate'` in its text, so it runs once. One method for both rules would be better than a second copy. Test on a file made by 0.15.0 in `tests/old/`. An older version of the app can still read the new table, but not write "estimate" back: that only matters when somebody goes back a version.

**Who reads `date_kind`**, and what an estimate must do there:

| Where | Today | With an estimate |
|---|---|---|
| `kitchen.put` | a date without a kind is `best_before` | never turn an estimate into `use_by` |
| `kitchen.use` and `pages/shopping.py` | copy the kind to the next row | nothing to change |
| `logic/nudges.py` | `use_by`, or else "best before" | a third sentence: "about", and never "at the latest" |
| `pages/kitchen.py`, add and update | only the two words are let in; meat and fish without a date get `use_by` | let the word in; meat and fish keep asking for the date on the pack |
| `pages/kitchen.py`, `passed` | the warning "do not eat it", only `use_by` | no warning from an estimate |
| `templates/kitchen.html` | a choice of two kinds, and the same warning | UX: show "about ... (estimate)". A typed date replaces it |

`Item.days` works for all three. The soonest-first order treats an estimate like a date; the word beside it must say that it is one.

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
| E21 | 2026-12-28 | A dish you are cooking goes quiet after 24 hours without a tap, so a dough that rises for a night is still there. Logging the meal finishes it | Proposed |
| E22 | 2026-12-28 | A recipe that does not say for how many people gets the numbers of the whole dish, never next to a day. We do not guess for how many people | Proposed |
| E23 | 2026-12-28 | Salt, spices and water without an amount do not stop the numbers of a dish. Rice "to serve" does not either, but it is named as missing | Proposed |
| E24 | 2026-12-28 | A line without a weight counts as 25 g at most when it is a spoon or a garnish, and as 150 g when it is not. That decides if it is named as missing | Proposed |
| E25 | 2026-12-28 | In the search for ingredients a borrowed number does not count: a red onion with the numbers of an onion has none of its own | Proposed |
| E26 | 2026-12-28 | Dried herbs stay in the list of "most iron", with a sentence about how little you eat of them | Proposed |
| E27 | 2026-12-28 | The way a food is cooked counts, by fixed rules from the steps and shares from a table. Cédric asked for it: roughly, with the lineage and a disclaimer. The rules are ours: cooked twice counts once, not found = raw | Proposed |
| E28 | 2026-12-28 | A line that we do not understand but that has a weight is always named. When it is a quarter of the dish or more, and no vegetable or fruit, the dish has no numbers | Proposed. 21 recipes lost their numbers, such as a beef stroganoff without its beef |
| E29 | 2026-12-28 | "One normal portion" only when everything that matters in the dish has a weight, and never for what is too dense to be a plate or a bowl | Proposed. 203 recipes have it, of the 660 that could |
| E30 | 2026-12-28 | One amount a day everywhere: EFSA, for your sex and age, and the EU food label only where EFSA has no amount without your weight. The choice "food label" on Me goes away | Cédric said yes, through the main chat. For the main chat to put in decisions.md |
| E31 | 2026-12-28 | The week never says that vitamin D, B3, B5, E, iodine, phosphorus, manganese or selenium is on the low side. Sources marked them as "show it, not a goal": the sun, salt, or weak proof | Proposed. The recipe page did this already |
| E32 | 2026-12-28 | Accounts: one owner, members with an invite, guests who only look. A device stays signed in for 180 days after its last visit. A password has at least 10 letters and no other rules. The plan for this is of the main chat, and Cédric approved it | Built. The numbers are Proposed |
| E33 | 2026-12-28 | One passkey works at home and on the public address: it belongs to their shared parent domain. The server still checks the exact address it comes from | Proposed |
| E34 | 2026-12-28 | The owner can delete a member with their kitchen, and changes a forgotten password on the server | Proposed |
| E35 | 2026-12-28 | Numbers per 100 g are the standard, of all ingredients as they go in. Cédric asked for 100 g; how we weigh is ours: at most 20% of the weight may be missing, and none when a marinade, brine or strained part is thrown away | Proposed. 1,332 of the 2,159 recipes with numbers have them |
| E36 | 2026-12-28 | One serving over 1,000 kcal (half a day on the EU food label) or over 1 kg is doubtful: shown with that sentence, and unknown for the filters per serving | Proposed. 41 recipes, 37 by energy and 4 by weight |
| E37 | 2026-12-28 | One normal portion uses the same weight as the numbers per 100 g. Changes E29, which asked a weight for everything that matters | Proposed |
| E38 | 2026-12-28 | A fourth stock level: have, medium, low, gone. Cédric asked for medium. Cooking with something takes one step, so a full pack is gone after three dishes instead of two. Only low and gone go to the shopping list; medium counts as in stock | Proposed |
| E39 | 2026-12-30 | A soup is what the category or a known name says, without stock, broth and what goes into a soup. "soup" and "soep" find all of them, and a soup counts as dinner. With a food in front, soups with that food, the ones named after it first | Proposed |
