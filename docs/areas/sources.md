# Guidelines, sources and lineage

You decide what is true, and you can prove it. Every fact in the app leads back to a page that a person can open.

## Where to change what

| You want to change | File |
|---|---|
| Advice and daily amounts | `knowledge/guidelines.yaml`, `daily-intake.yaml`, `reference-intakes.yaml` |
| Safety rules, and where they come from | `safety/rules.yaml`, `safety/sources.yaml` |
| The ingredients, their other names and allergens | [ingredients.txt](../../data/ingredients.txt) |
| Which food in a table is our ingredient | `data/links/*.csv`; what must never be linked: `never.csv`, `never-values.csv` |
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
| EFSA: energy from weight, height, age, sex and activity; protein per kilo; the other nutrients by age and sex | Point 2 of [the feedback](../feedback/2026-12-27-1226.md) |
| A solid source for protein when you train a lot. The EU has no official number that we know of | Same |
| Check the 2026-12-27 allergen draft against official or label data, the most used ingredients first | No person has checked it |
| Seasons: only 25 ingredients have one | Needs a better source |
| How long food keeps: no official Dutch table found yet | The kitchen could then propose dates |

## Decisions

| # | Date | Decision | Status |
|---|---|---|---|
