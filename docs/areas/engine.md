# Engine and data model

You decide how the app works: the tables, the scripts, the search and the calculations. Read [06-engine.md](../06-engine.md) first.

## Where to change what

| You want to change | File |
|---|---|
| A table | [schema.sql](../../data/schema.sql), then the part of `pipeline/` that fills it |
| A question to the data | `engine/knowledge.py`, the only file in `engine/` with SQL |
| Reading recipes, amounts, safety, taste | `engine/`: no AI, no web, no screen |
| Search, tonight, goals, your kitchen, the AI helper | `app/logic/`: knows the user, but no HTML |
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
| 10 | Tools for each recipe, read from its text by a script, with the sentence that proves it. Which ones you have | Nothing |
| 8 | "Effort" in three steps, from the number of steps, techniques and time, with the reason. Filters for cuisine, time, diet, what you have | Nothing |
| 9 | Dishes per cuisine for the map; 2,159 of 4,267 recipes name one | Nothing |
| 2 | Weekly profiles: filled in from body and lifestyle, changed by hand, saved under a name | Sources: the rules |
| 11 | Share of the week for a recipe | Weekly profiles |

## Decisions

| # | Date | Decision | Status |
|---|---|---|---|
