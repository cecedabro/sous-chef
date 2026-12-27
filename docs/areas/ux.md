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

## The list

The one place for what this chat still has to do. Numbers in brackets are the points of [the feedback of 12:26](../feedback/2026-12-27-1226.md). A finished line stays, with "done".

| # | What | State |
|---|---|---|
| 1 | **The filter** (6, 8): one good-looking, smooth way to filter, first for the kitchen, later the same one on Cook | Busy: mock-up round 7, three ways to choose from |
| 2 | **A kitchen that feels real** (5, 7): fridge, freezer, pantry, spice rack with the food in them, your food first, ideas at the bottom | After 1. Mock-up first |
| 3 | Timer that covers the Ingredients button (12), tables that break words on a phone (13) | Done, in the pull request of this chat |
| 4 | Smooth (14): pages loaded ahead, soft changes | Nothing needed first |
| 5 | Me: "I must not have" without the long list (3), no save button (4) | Mock-up first |
| 6 | Cook: the filter of 1 with cuisine, at home, time, effort, diet, tools (8, 10) | Needs engine: tools, effort, filters |
| 7 | Cook: the map (9) | Needs engine: numbers for the map |
| 8 | Me: weekly goals that fill themselves in (2). Recipe: share of your week (11) | Needs engine: weekly goals |

## What Cédric said

Newest on top, short and close to his words. Feedback on a mock-up also gets one line in [the journey](../../mockup/journey/README.md).

| Date | About | What he said |
|---|---|---|
| 2026-12-27 | Mock-up round 6 | "It didn't feel like a real kitchen, and the rounded crop with glow just doesn't fit the aesthetic" |
| 2026-12-27 | What comes first | Most important is how we build in the filter: "good looking, functional, smooth" |
| 2026-12-27 | How we work | Keep a list of what is left, start with the first item, and write feedback in one sensible place, not scattered over the repo |

## Decisions

| # | Date | Decision | Status |
|---|---|---|---|
| U1 | 2026-12-27 | No rounded cut-outs and no glow around the food pictures | Agreed |
| U2 | 2026-12-27 | The filter comes first, then the look of the kitchen | Agreed |
| U3 | 2026-12-27 | The list and the feedback of this chat live in this file, nowhere else | Proposed |
