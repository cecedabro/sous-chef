# The plan: one kitchen app, with the AI inside it

25 December 2026, updated 26 December. **Agreed: an own app, simple stock tracking, web app first. The fridge screen is parked.** This is the
plan from before the app, kept as it was; now there is [the app](08-app.md). What we learned from others, and the data model: [what others built](04-what-others-built.md). It builds on [what makes a great cook](01-what-makes-a-great-cook.md) and
[building it into a local model](02-building-it-into-a-local-model.md).

## In short

1. **Build one own web app** with its own database. It runs on the homelab; phone, laptop and later the fridge open the same app.
2. **The app must be useful with the AI switched off.** Pantry, recipes, "use this first" and the weekly food check are plain code.
   The AI adds creativity on top.
3. **The AI gets about twelve tools and works inside fixed recipes-for-making-recipes** ("workflows"). It is not a free agent.
4. **One ingredient list is the heart of all data.** Pantry, recipes, nutrition, allergens and flavour pairs all point to it.
5. **Start with the ingredient list and the pantry**, not with the AI.

## 1. What you asked for, and how it would work

| You want | How | AI needed? |
|---|---|---|
| Know what I have | Pantry with three kinds of items, see section 2 | No |
| Reminder to use things up | Each fresh item gets a "best before" guess; one message a day at most | No |
| Creative dishes from leftovers | Workflow "Use it up": code ranks real recipes by what you have, the AI adds two or three own ideas | Partly |
| Try new cuisines | A cuisine map with what you cooked; now and then a suggestion one step away from something you liked | No |
| Weekly essential nutrients | Weekly food-group check first, nutrient estimates second, see section 6 | No |
| Real existing recipes | The catalogue (about 3,700), plus import from a link | No |
| Generated recipes | Workflow "New dish": ideas, pick one, build, check | Yes |
| Build my own recipe, alone or with help | An editor. The same checker looks along; "help me" buttons are optional | Optional |
| Web app now, fridge later | One responsive app, with a separate large-button page for the fridge | No |

## 2. What I would add

- **Cook mode**: one step per screen, large text, timers, screen stays on. At taste points it asks "flat, sour, salty, rich or good?".
- **"I cooked this"**: one tap. It lowers the pantry, counts for the week, and asks for a rating. This one button feeds everything else.
- **Leftovers as real items**: "2 portions of chili, cooked Monday", with an eat-by date. Rule S2 says 2 days in the fridge.
- **Recipe versions**: every change keeps the old one. An AI recipe is marked *untested* until you cooked it and liked it.
- **Swap button**: "no crème fraîche" gives a substitute from the table, with what will change.
- **Shopping list** made from planned dishes minus the pantry, plus the one item that unlocks the most new dishes.
- **Surprise level**: safe, a bit new, bold. It sets how far ideas may go from what you know.
- **Why this works**: each AI recipe shows its anchor dish and the rules it used. You learn to cook, and you can catch nonsense.

### Keep the pantry easy, or the rest dies

This is the largest risk of the whole plan. Studies of food apps name data entry as the burden [H1]. I found no good numbers on how many
people give up. So do not count grams:

| Kind | Example | What you do |
|---|---|---|
| **Staples** | salt, oil, rice, soy sauce | Only "have" or "nearly out" |
| **Fresh** | leek, chicken, yoghurt | Add with one tap or barcode; the date is guessed and can be changed |
| **Leftovers** | half a pot of coconut milk, cooked rice | Added by "I cooked this", or by hand |

The app also asks now and then: "still have the leek?" with yes, no, used half.

### Leave out for now

Exact stock in grams, calorie counting, a photo of the whole fridge (you ruled that out before), sharing with others, voice, and many
messages a day.

## 3. Build it or use something that exists?

| Option | Good | Bad | Verdict |
|---|---|---|---|
| **Mealie** (AGPL, very active) | Best recipe import, meal plan and shopping list; can use a local AI [H2] | Reviews say it has no stock or expiry tracking [H3]; no nutrition check or flavour data | Copy its good ideas |
| **Grocy** (MIT, active) | Real stock and expiry | Heavy to keep up; recipes are secondary | Too much work per day |
| **Tandoor** | Many recipe features | Same gap for flavour and nutrition | No |
| **Mealie plus a small own app** | Faster start | Two ingredient lists that must stay equal, two screens | Second choice |
| **Own app** | One ingredient list, one screen, fits the fridge | Most to build | **Recommended** |

The reason is the ingredient list. Everything you want crosses it: "leek" must be the same leek in the pantry, the recipe, the nutrition
table and the flavour pairs. With two apps, that link breaks all the time.

**Shape:** FastAPI, SQLite and a web app you add to the home screen: the same choice as in the fridge device design. One change: run it on
the **homelab instead of on the fridge Pi**, so it works before the Pi exists and survives if the Pi fails. The fridge then only shows it.

## 4. How the AI should work with tools

| Approach | What | Verdict |
|---|---|---|
| **A. Free agent** | The model gets all tools and decides everything | No. Slow, hard to check, and small models wander |
| **B. Fixed steps only** | Code calls the model at set points | Safe and testable, but stiff in conversation |
| **C. Workflows plus tools** | A few fixed workflows; inside a step the model may use only the tools for that step. Loose questions go to a small chat with read-only tools | **Recommended** |
| **D. Training the model on cooking** | Fine-tuning | Later, only if tests show the need |

**Workflows:** Use it up · New dish · Adapt this recipe · Rescue ("it is too salty") · Plan my week · Help me with my recipe · Ask.

### The tools

| Tool | Does | May change data? |
|---|---|---|
| `get_pantry` | What is there, what must go first | No |
| `get_profile` | Allergies, dislikes, equipment, usual servings | No |
| `find_ingredient` | Turns "prei" or "leek" into the one ingredient | No |
| `search_recipes` | Real recipes by ingredients, cuisine, time | No |
| `get_dish` | What a dish is and its core ingredients | No |
| `get_pairings` | What goes with X, with the evidence | No |
| `get_substitutes` | Swaps and their effect | No |
| `get_rules` | The rule cards for this step | No |
| `typical_amounts` | Normal grams per person, from real recipes | No |
| `calculate` | Units, scaling, nutrition, timing | No |
| `check_recipe` | All checks, returns exact errors | No |
| `propose_change` | Suggests a pantry, plan or recipe change | **Only after your tap** |

Allergies are also enforced by code outside the model. A tool the model forgets to call cannot protect you.

### How cooking principles are enforced, strongest first

1. **Code blocks it**: allergens, core temperatures, impossible amounts, unused ingredients.
2. **The form asks for it**: a recipe cannot be saved without an anchor dish, and each ingredient needs a job (acid, fat, crunch, ...).
3. **The model reads it**: three to six rule cards and two or three real recipes in each task.
4. **You taste it**: ratings and taste taps.

A prompt that says "you are a top chef" is not on this list. It is the baseline we test against.

**Think first, fill in the form last.** On models up to about 3B, forcing a strict format from the start raised valid output to 100% but
lowered correct answers; on a calendar task from 91.5% to 48% [H4]. Your models are larger, so the effect may be smaller. It costs
nothing to avoid: let the model reason in plain text, then make it fill the form in a second call.

**If the PC sleeps:** everything without AI still works. Quick questions go to the small model on the homelab. A new dish waits, or you wake
the PC.

## 5. The data foundation

Three layers that never mix:

| Layer | What | Where | Rule |
|---|---|---|---|
| **1. Sources** | Wikibooks, Wikipedia, old cookbooks, FlavorGraph, NEVO, barcodes | Downloaded files | Never edited; each with its licence |
| **2. Knowledge** | The cleaned tables below | `knowledge.db`, read-only in the app, rebuilt by a script | Every row knows its source and how sure it is |
| **3. Yours** | Pantry, own recipes, ratings, allergies, history | `kitchen.db` on the homelab, with backup | **Never in the public repo** |

### Tables in the knowledge layer

| Table | Holds |
|---|---|
| **ingredient** | One row per real ingredient: name in English and Dutch, group, how long it keeps, grams per piece or cup, allergens |
| **alias** | "prei", "leek", "leeks, sliced" all lead to one ingredient |
| **flavour_profile** | Salt, sweet, sour, bitter, umami, fat and heat from 0 to 3; aroma words; texture raw and cooked; jobs it can do |
| **pairing** | Two ingredients, a score **per kind of evidence**, and the cuisines where it happens |
| **dish** | Name, cuisine, core ingredients, technique, known variations |
| **recipe** and **recipe_line** | Steps, plus each line as ingredient, amount and grams |
| **technique**, **cuisine** | Short facts, links to the full text, signature ingredients |
| **rule** | The rule cards |
| **substitute** | From, to, ratio, what changes |
| **nutrition** | Link from ingredient to NEVO code |

### Which ingredients go together

I tested this instead of guessing.

- **Our own recipes** (3,729 with a usable ingredient list): good for common items. Only 297 ingredients appear in 10 or more recipes, though.
  For salmon there were 34 recipes, and dill was not in the top results.
- **FlavorGraph** (Apache 2.0 licence) [H5]: 6,653 ingredient names with 111,355 links from about a million recipes. It gives salmon with dill and
  wasabi, beet with horseradish and goat cheese, pear with Stilton. But "salmon" exists there under 19 names, so it must be cleaned.
- **Cleaning works:** other researchers brought the same 6,653 names down to 1,032 real ingredients [H6]. That is a realistic size for our list.

So: FlavorGraph for breadth, our recipes for the cuisine, your ratings on top. **I would leave out its shared-molecule links**, because the
research report found weak support for that theory. Show each pair as *classic*, *common* or *experiment*, never as a promise.

**Corrected on 26 December 2026:** open taste profiles do exist for 627 Dutch foods, see [06](06-engine.md). The original text was: the flavour profiles do not exist as open data that I could find. Plan: the AI makes a first draft for the 300 most used ingredients, each
marked *draft*, and you correct what you know. Draft values may guide ideas, but may not block or approve anything.

## 6. The weekly nutrition check

**Food groups first, nutrients second.** Food groups are what the Dutch advice is written in, and they survive rough amounts.

Targets for adults from the renewed Schijf van Vijf (April 2026) and the Gezondheidsraad (December 2025) [H7]:

| Group | Target |
|---|---|
| Vegetables | about 250 g a day |
| Fruit | about 200 g a day |
| Pulses, tofu, tempeh | at least 250 g a week (was 120 to 180) |
| Nuts, unsalted | 30 g a day, and not more |
| Fish | 100 g a week, preferably oily |
| Meat | at most 300 g a week |
| Red meat | Voedingscentrum page: at most 200 g cooked a week. Another summary says 100 g lean. **To be checked** |

The exact amounts depend on age and sex, and the Voedingscentrum now gives them through a personal tool. You enter your result there once in
the private profile.

**Then nutrients**, as a rough estimate from NEVO, the Dutch food table (2,328 foods, about 130 nutrients, free) [H8]. Useful ones to watch: fibre,
iron, calcium, folate, vitamin B2 and vitamin D. RIVM reports that fibre is too low in general, and that some groups fall short on the others [H9].

Three honest limits:

- The app only knows what you log. Lunch at school is a hole. So it says "from what you logged", never "you have a shortage".
- It must not advise supplements or react to complaints. That is for a doctor or dietitian.
- NEVO asks for its data to be used unchanged and with its name. I would keep it out of the public repo and only store links to its codes.

The nudge is about food: "no pulses yet this week, and there is a tin of chickpeas: these three dishes use it."

**The model never estimates nutrients itself.** In one benchmark the best model got about 67% of carbohydrate estimates right [H10]. Code does it.

## 7. How suggestions are ranked

Plain code, so it is instant and you can see why:

> uses what must go first + share of ingredients you have + fills a gap this week + fits your taste + a bit of novelty
> − missing items − too long for tonight − cooked recently

Allergies and safety are not points; those dishes are simply gone. The weights are sliders in the settings.
Real recipes and AI ideas stand side by side, clearly labelled.

## 8. Order of work

**Replaced on 26 December by the [build plan](05-build-plan.md).**

Each step is usable on its own, so you can stop anywhere.

| Step | What | Finished when |
|---|---|---|
| **1. Ingredient list** | About 1,000 ingredients in English and Dutch, linked to recipes, pairs, NEVO and allergens | 95% of ingredient lines in 100 random A and B recipes find the right ingredient, checked by hand |
| **2. App without AI** | Pantry, recipes, "what can I make", "I cooked this", own recipe editor, one daily reminder | You used it for two weeks by yourself, and the pantry is still about right |
| **3. AI test** | The 40 tasks from document 2, plain model against chef prompt. Can run next to steps 1 and 2 | We know how good "just ask" is |
| **4. AI builder** | Tools, workflows and checker; "New dish" and "Use it up" | Zero safety errors, and it beats the plain prompt in your blind choices |
| **5. Weekly check and cuisine map** | Food groups, then nutrients | The numbers match a week worked out by hand |
| **6. Fridge screen** | *Parked on 26 December* | |

Step 2 is the real test. If the pantry is not kept up without AI, the AI will not save it, and we should make input easier first.

## 9. Changes to the earlier design

- "Start with 50 to 100 dishes you like" stays, but as your favourites. The catalogue now gives the breadth.
- The nine steps in document 2 become the "New dish" workflow. The other workflows are shorter.
- New: reason first, form later, as a separate call.
- New: the ingredient list comes before the rule cards.
- Fridge device: the app and data move from the Pi to the homelab.

## 10. Risks

| Risk | What to do |
|---|---|
| Pantry gets out of date | Three kinds of items, guesses, "still have it?" questions |
| Ingredient matching is messy | Hand check, and unknown items stay visible as "unknown" |
| Wrong allergen data | Hand-made table for the 14 EU allergens; "unknown" counts as unsafe |
| Too many messages | One a day at most, easy to switch off |
| AI ideas get boring | Anchors from many cuisines, the surprise level, no repeats |
| Project gets too big | The steps above; no step 4 before step 2 works |

## Sources for this document

Read on 25 December 2026. "Search" means I saw only a search summary, not the page itself.

| # | Source | Read |
|---|---|---|
| H1 | [Gamified food waste app, 126 households](https://www.preprints.org/manuscript/202510.2155), preprint | Search |
| H2 | Mealie documentation: [features](https://docs.mealie.io/documentation/getting-started/features/), [AI providers](https://docs.mealie.io/documentation/getting-started/installation/ai-providers/) | Part; search |
| H3 | [Mealie vs Tandoor vs Grocy](https://sumguy.com/mealie-vs-tandoor-vs-grocy/) and similar comparisons. Not checked in Mealie itself | Search |
| H4 | [The Constraint Tax](https://arxiv.org/abs/2605.26128) (2026) | Abstract |
| H5 | [FlavorGraph](https://github.com/lamypark/FlavorGraph), [paper](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7806805/) | Data tested; paper by search |
| H6 | [Epicure](https://arxiv.org/abs/2604.22776) (2026) | Abstract |
| H7 | [Voedingscentrum amounts](https://www.voedingscentrum.nl/nl/gezond-eten-met-de-schijf-van-vijf/hoeveel-en-wat-kan-ik-per-dag-eten-.aspx) and [NOS on the Gezondheidsraad](https://nos.nl/l/2593165) (pulses, nuts, red meat, fish); [NVD](https://nvdietist.nl/nieuws/nieuwe-schijf-van-vijf/) and others (rest of the table) | Part; search |
| H8 | RIVM, [NEVO conditions 2025](https://www.rivm.nl/sites/default/files/2025-11/Conditions-of-use-NEVO-online-2025-dataset_0.pdf) | Search; read in full before use |
| H9 | RIVM, [food consumption survey](https://www.rivm.nl/nieuws/nederlandse-bevolking-krijgt-minder-suiker-en-zout-en-meer-vezels-binnen) and [report 2023-0319](https://www.rivm.nl/bibliotheek/rapporten/2023-0319.pdf) | Search |
| H10 | [NutriBench](https://arxiv.org/abs/2407.12843) | Search |
| | Barcodes: [Open Food Facts](https://world.openfoodfacts.org/terms-of-use), Open Database License, share-alike | Part |
