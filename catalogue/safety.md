# Safety sheet

This page wins over every recipe, article and old book in the catalogue. Checked on 25 December 2026.

## Core temperatures

Measure in the thickest part, away from bone.

| Food | At least | Note |
|---|---|---|
| Poultry: whole, parts, minced, stuffing | **74 °C** (165 °F) | |
| Minced beef, pork, veal, lamb | **71 °C** (160 °F) | |
| Whole cuts of beef, pork, veal, lamb | **63 °C** (145 °F) | then rest at least 3 minutes |
| Fish and shellfish | **63 °C** (145 °F) | |
| Egg dishes | **71 °C** (160 °F) | plain eggs: until white and yolk are firm |
| Casseroles and reheated leftovers | **74 °C** (165 °F) | |

These are the US government (USDA) values, as published by the
[University of Nebraska-Lincoln](https://food.unl.edu/safe-cooking-temperatures/). The
[Minnesota Department of Health](https://www.health.state.mn.us/people/foodsafety/cook/cooktemp.html) gives the same numbers,
except that it does not mention the 3 minute rest and asks 71 °C for raw ham. I did not find a Dutch table that I could open.
The Voedingscentrum advice in rule S3 (cook it through) is stricter for whole cuts.

## Dried kidney beans

Raw or undercooked kidney beans contain a toxin. Soak at least 5 hours, throw the water away, **boil** in fresh water for
30 minutes, then cook until soft. Never start them raw in a slow cooker: it may not get hot enough, and slow heating can make
them more toxic. Sources: [Kansas State University](https://www.k-state.edu/news/you-asked-it/articles/2017/10/cooking-dry-beans-safely.html),
[University of Illinois](https://extension.illinois.edu/blogs/live-well-eat-well/2024-02-29-kidney-beans-and-slow-cookers), both quoting the US FDA.
They say 10 minutes at a full boil destroys the toxin; 30 is the margin. Tinned beans are already cooked.

## What the `check` flags in recipes mean

The build script searches for words. **No flag does not mean safe.**

| Flag | Meaning |
|---|---|
| `poultry-below-74C` | Names poultry and a core temperature below 74 °C. It may belong to another meat in the recipe |
| `temperature-mismatch` | The °F and °C values in the text are not the same temperature, see [temperature-errors.md](temperature-errors.md) |
| `dry-kidney-beans` | Uses dried kidney or red beans: follow the steps above |
| `raw-or-soft-egg`, `raw-fish-or-meat` | Not for pregnant, very young, old or ill people |
| `garlic-or-herb-oil`, `home-curing-or-fermenting` | Rules S5 and S8: only with a tested recipe |
| `long-at-room-temperature` | Fine for some doughs, not for meat, fish, rice or dairy |
| `washing-raw-poultry` | Skip that step: it spreads bacteria around the kitchen |
| `cassava`, `foraged` | Needs correct preparation or certain identification |
| `alcohol` | Contains alcohol; cooking does not remove all of it |

`allergens_found` is also a word search over the ingredient list. Use it to **reject** a recipe, never to call one safe (rule S6).
