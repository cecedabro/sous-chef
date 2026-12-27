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
| 11 | Share of the week for a recipe | Weekly profiles |
| D1 | **Built:** when each thing in the kitchen came in, and when you last cooked with it: `Kitchen.dates()` | UX: the kitchen box |
| D4–D8 | **Built:** more cuisines, regions and continents; allergies; "I do not like"; own quick picks; own standard for one serving. The state of all points is in [filter-data.md](filter-data.md) | UX: the filter |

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
| E14 | 2026-12-27 | Allergy filter: a dish with factory-made food that differs per brand, such as bacon, is shown with "check the label: bacon" when we know of no such allergen in it. Not built yet: it needs `knowledge/allergen-checks.yaml` | Agreed |
