# Safety

**The safety sheet is now in [safety/](../safety/README.md)**, with Dutch and European official sources. It wins over every recipe, article and
old book in this catalogue. The American temperatures that stood here are gone.

Many recipes here are American and stop chicken at 165 °F (74 °C). The Voedingscentrum asks for 75 °C.

## What the `check` flags in recipes mean

The build script searches for words. **No flag does not mean safe.**

| Flag | Meaning |
|---|---|
| `poultry-below-75C` | Names poultry and a core temperature below 75 °C. It may belong to another meat in the recipe |
| `temperature-mismatch` | The °F and °C values in the text are not the same temperature, see [temperature-errors.md](temperature-errors.md) |
| `dry-kidney-beans` | Uses dried kidney or red beans: soak and boil them as the safety sheet says |
| `raw-or-soft-egg`, `raw-fish-or-meat` | Not for pregnant, very young, old or ill people |
| `garlic-or-herb-oil`, `home-curing-or-fermenting` | Rules S5 and S8: only with a tested recipe |
| `long-at-room-temperature` | Fine for some doughs, not for meat, fish, rice or dairy |
| `washing-raw-poultry` | Skip that step: it spreads bacteria around the kitchen |
| `cassava`, `foraged` | Needs correct preparation or certain identification |
| `alcohol` | Contains alcohol; cooking does not remove all of it |

`allergens_found` is also a word search over the ingredient list. Use it to **reject** a recipe, never to call one safe (rule S6).
