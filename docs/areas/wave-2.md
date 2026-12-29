# Wave 2: started 27 December 2026, 22:10

**Closed.** Built, except: Learn, Me and the page of an idea (mock-up 14 waits for his yes), and "which pasta do you mean".

Cédric agreed to [this plan](../feedback/2026-12-27-2145.md) with two changes: **nutrition is in the filter from the start**, and what was wave 3 is done now too. The numbers (1 to 16) are his points there. Read them in his words first.

## Already there: use it, do not make it again

- Filter: design and behaviour in [round 11](../../mockup/journey/11-the-quiet-cabinet/index.html) and [ux.md](ux.md). Logic for cuisine, at home, time, effort, diet, tools, allergies, dislikes and quick picks in `app/logic/filters.py`.
- Nutrition: `engine/amounts.py`, `app/logic/goals.py`, the daily goals and the words above the goal in `dish_filter` of `knowledge/weekly-goals.yaml`, own macros in `kitchen.per_serving()`.
- Tools per recipe: `engine/tools.py`, 46 tools. More than 20 kinds of pasta in `data/ingredients.txt`. Allergens of the 100 most used foods in `knowledge/allergen-checks.yaml`.
- The state of every filter point: [filter-data.md](filter-data.md).

## Engine: three pull requests, in this order

1. **Nutrition for the filter, first, because UX waits for it:** D2, D3, D20, D21, D22, D9, and decision E14 (packaged food: show the dish with "check the label"). Before you build: write name, input and an example answer of each function in `engine.md` and send them to UX, so that it can build against them.
2. **The recipe page:** share of the day and of the week per serving (12). "Make it yourself": from an ingredient to its recipe or recipes (13); 78 have exactly the same name, more may differ a little; no wrong links, say how sure it is, and no circles. The pans and vessels a dish really needs (11); E2 left them out because a knife on every list says nothing, so only what matters, such as a large pan or a baking tray.
3. **Which one do you mean:** when somebody types "pasta", the kinds to choose from, for every ingredient that has kinds (3). The reasons behind an idea as rows for a table or a graph, not as sentences (5).

Then D10 to D12, when there is room.

## UX: three pull requests, in this order

1. **The filter of round 11 on Cook and Kitchen, complete, with nutrition** (7, 8). Begin with what engine has; add nutrition when engine's first pull request is merged. Dishes without numbers follow the rule that is in ux.md. The old "More choices" goes away.
   In the same one: the amount in the kitchen as a general sign that shows much or little, with a colour and never by colour alone (2), and a smaller "I cooked this" in a better place (9).
2. **One round of cheap clickable mock-ups:** Learn (14), Me (15), the why of an idea with a clear button for another one (5). Show them to Cédric in your chat. **Build nothing of these before his yes.**
3. **The recipe page:** what you need (11, a place for pictures that main makes later), bars for the day and the week (12), "make it yourself" on an ingredient (13), and choosing which pasta (3). After engine's second and third.

What he likes stays: the cards on Cook, the odd idea, "one thing you'll learn", the safety part.

## Sources: two pull requests

1. D15: missing nutrition values, the foods in most recipes first. Say how many of the dishes became complete.
2. D16: weights of a cup, a piece, a slice. Then the allergens of the next 200 most used foods (D17), the same way as the first 100.

## Main

Checks, merges, puts it live. Pictures of the tools and the dishes when the picture computer is free.

## Not now

A fridge and pantry that look real (1), steps in sections (10).
