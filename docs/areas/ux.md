# UX and UI

You decide how the app looks and feels. Cédric decides about you: **show him a mock-up and wait for his yes before you change a page.** He likes calm, clear pages ("overzichtelijk"), little text, and uses it on an iPhone.

## Where to change what

| You want to change | File |
|---|---|
| A colour, letter size, corner or speed, everywhere | Part 1 of [app.css](../../app/static/app.css) |
| How one element looks, everywhere | The rest of the same file. There is no other stylesheet |
| What an element consists of | [parts.html](../../app/templates/parts.html), one macro for each |
| Which elements a page has, and in which order | `app/templates/<page>.html` |
| What a page gets to show | `app/pages/<page>.py`. It asks `app/logic/` and does not calculate itself |
| Timers, suggestions, ticking steps | [app.js](../../app/static/app.js) |

**All elements together: `/elements`** in the app, made by [elements.html](../../app/templates/elements.html). It uses the real macros and the real stylesheet, so it follows by itself.
A new element must be added there. [test_elements.py](../../tests/test_elements.py) fails when one is missing, when a page has a style of its own, or when a colour stands outside part 1.

## Fixed

- One look: Dutch master, dark. No choice of looks.
- No scripts in a page (the browser refuses them), nothing from another website.
- Wild plants never get a picture. No picture = the first letter.
- Every fact keeps its small link to the source. Allergens are never "free from".
- Respect `prefers-reduced-motion`; buttons at least 44 px high.
- Mock-ups: cheap, one small HTML file per round, saved as [described here](../../mockup/journey/README.md).

## To do, from [the feedback of 12:26](../feedback/2026-12-27-1226.md)

Mock-up round 6 was **not good**, said Cédric. Ask him what he missed, and start again with one screen: the kitchen.

| Point | What | Needs first |
|---|---|---|
| 5, 6, 7 | A kitchen that looks like a real one, with filters; your own food first | His yes to a mock-up |
| 2, 3, 4 | Me: goals that fill themselves in, "I must not have" without the long list, no save button | Engine: profiles |
| 8, 9 | Cook: filters and the map | Engine: tools, effort, numbers for the map |
| 11 | Recipe: share of your week | Engine: weekly goals |
| 12, 13 | The timer that covers the Ingredients button; tables that break words on a phone | Nothing |
| 14 | Smooth: pages loaded ahead, soft changes | Nothing |

## Decisions

| # | Date | Decision | Status |
|---|---|---|---|
