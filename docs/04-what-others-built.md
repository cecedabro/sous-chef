# What others built, and what we take from it

26 December 2026. "Code" = I read the code or README. "Paper" = I read the text or abstract. "Search" = only a search summary, so less certain.

## In short

Yes, many people built parts of this. **I found nothing that joins all of it:** simple stock, real recipes, flavour pairs, checked AI recipes and
a weekly food check. The closest ones are small hobby projects. Their best lesson is not about AI: **the hard part is knowing which
ingredient is meant.**

## The closest projects

| Project | What it does | What we learn |
|---|---|---|
| [Pantry Raider](https://github.com/Syracuse3DPrintingOrg/PantryRaider) (code, read through [this copy](https://github.com/daniel-sanche/PantryPal)) | Stock, dates, recipes, AI optional, very many features | Its matching code is hundreds of lines of word lists. A small AI model was tried for "same food or not" and could not tell a synonym from a related food |
| [PantryChef](https://github.com/theonlyanish/PantryChef) (code) | SQLite, "Cookable Now" score, AI only for drafts | Ingredients without a link are *invisible* to its score and nutrition. So we must show unknown lines, not hide them |
| [Pantry](https://github.com/ashishkhatri/pantry) (code) | Flask and SQLite; sorts by fewest missing items | Good simple order: fewest missing first, then what goes off soon |
| [KitchenForge](https://github.com/LouIsMuench/KitchenForge) (README) | Cook mode, freezer, nutrition by code, AI import as draft | Timers found in the step text; "uncertain" shown to the user; nothing saved before review |
| [what-to-eat-agent](https://github.com/iate-o/what-to-eat-agent) (code) | AI makes 3 recipes, code checks, one retry, then ranking | Almost our design, very small. Its test has only 12 fixed cases and nobody cooked the food |
| [Mealie](https://github.com/mealie-recipes/mealie) (issues) | The big recipe manager | A [pantry request](https://github.com/mealie-recipes/mealie/discussions/2448) has 37 votes. The answer was an "on hand" tick. [Users then report](https://github.com/mealie-recipes/mealie/discussions/8951) that nothing updates it after shopping or cooking |

The first five are young and little known: Pantry Raider has 20 stars on GitHub, the others none. They are ideas, not proof that people keep using them.

## The big names

- **IBM Chef Watson** (search: [The Spoon](https://thespoon.tech/?p=55504)). A chef on the project says it mostly gave ingredient combinations, and he
  turned them into recipes. *Lesson: a good pair is not yet a dish. The method must come from a proven recipe.*
- **Pak'nSave Savey Meal-bot** (search: [The Register](https://www.theregister.com/2023/08/11/supermarket_reins_in_ai_recipebot)). Users typed bleach and
  ammonia, and it wrote a drink recipe. After that, only edible ingredients could be chosen. *Lesson: the AI may only use ingredients
  from our list.*
- **Yummly** (search: [Wikipedia](https://en.wikipedia.org/wiki/Yummly), [Plan to Eat](https://plantoeat.com/blog/2024/12/yummly-is-closing-discover-the-best-meal-planning-alternative)).
  Closed in December 2024; users report they could not save everything. *Lesson: own your data and have an export button from day one.*
- **SuperCook** (search). You tick what you have and it finds recipes. A review says it does not learn what you liked.
  *Lesson: ratings must change the suggestions.*

## What research says

| Finding | Source | What we do |
|---|---|---|
| A small 1.5B model with a food graph and fixed rules met the diet rules in 85% of cases, and 98.5% with an extra checking step | [CARE, 2026](https://pmc.ncbi.nlm.nih.gov/articles/PMC13206443/) (paper) | Supports small model plus tools. But 98.5% is not enough for allergies, so there code has the last word |
| In that study, taking out the food graph cost the most (−17.6%) | same | Data before AI |
| The best tuned model gave the expected swap first in only 22% of cases (other good swaps count as wrong there) | [2024](https://arxiv.org/abs/2412.04922) (abstract) | Swaps come from a table, not from the model |
| ChatGPT was "overwhelmingly positive" about 15 brownie recipes, also with mealworm powder and fish oil | [Illinois, 2025](https://fshn.illinois.edu/news/chatgpt-taste-tests-chocolate-brownies) (article) | **The AI never judges whether something tastes good.** You do |
| I found no study that cooked chatbot recipes and tasted them blind against human ones | search | Our own test matters |

I also looked for proof of how fast people stop using food apps. One "study" was student coursework, and I could not trace one
number to its source, so I use neither.

## Eight rules for our app

1. **Three relations, never mixed:** *same thing* (courgette, zucchini), *kind of* (cheddar is cheese, not the other way round), *made from* (lemon
   juice from lemon).
2. **Every match says how sure it is:** sure, unsure or unknown. A recipe with an unsure or unknown line can never be called allergy-safe.
3. **The AI picks from our ingredient list.** Anything else is refused.
4. **An AI recipe starts from a real one** and shows which.
5. **Stock updates itself where possible:** ticking off the shopping list adds, "I cooked this" removes. Nothing asks for grams.
6. **The AI never scores taste, safety or nutrition.**
7. **"Almost there" is a feature:** show dishes with one or two things missing.
8. **Export everything** with one button.

**Tight and still creative:** the AI is free in *which* ideas, combinations and dish forms it proposes, and in how bold it is. It is not free in
ingredients that do not exist, allergens, temperatures, amounts far from normal, or saving without your tap.

## The data model

**`knowledge.db`: what the app knows.** The real definition is [data/schema.sql](../data/schema.sql). A script builds it, the app only reads it.
Built now: ingredients, names, relations, allergens (draft), recipes, recipe lines, pairings. The substitute table exists but is empty.
Still to add: flavour profiles, dishes, techniques, rule cards, nutrition links.

**`kitchen.db`: what is yours.** Not built. Never in this public repo.

| Table | Holds |
|---|---|
| **stock** | Ingredient or leftover, state (*have, low, gone*), place, use-by date and whether that date is a guess |
| **stock_event** | What changed, when and by what (shopping, cooking, you), so every change can be undone |
| **my_recipe**, **my_recipe_version** | Own and AI recipes. Each change is a new version, with the recipe it started from and *untested* or *cooked* |
| **cook_log** | What you cooked, when, how many portions, rating, taste notes |
| **plan**, **shopping** | Coming meals; what to buy |
| **profile** | Allergies, dislikes, equipment, portions |
| **proposal** | What the AI wants to change, waiting for your tap |

Your recipes point to ingredients by their fixed id. So `knowledge.db` can be rebuilt without breaking anything of yours.

## The first ingredient list

[data/ingredients.txt](../data/ingredients.txt): 726 ingredients, 2,594 English and Dutch names, 211 relations.

| Check | Result |
|---|---|
| All 32,194 ingredient lines in the recipes | 86.2% sure, 10.9% unsure, 2.9% unknown |
| 100 random A and B recipes, 863 lines, "sure" ones read by the AI | about 98% right; roughly 12 of 768 wrong or incomplete. Those patterns were fixed afterwards and not measured again |
| Dutch names against Wikipedia | 469 had a Dutch page, 303 agree. Most others are different page types ("Citroen" for lemon juice); the real mistakes I saw are fixed |
| Recipes where every line is sure | 1,179 of 3,236 |
| Flavour pairs | 17,530 from FlavorGraph, 7,802 from our own recipes. Salmon now gives dill, shiso and lemon |

**Not finished.** The goal is 95% of lines matched right. And the allergens are a **draft by the AI**: every ingredient is marked *draft*
until a person checks it.
