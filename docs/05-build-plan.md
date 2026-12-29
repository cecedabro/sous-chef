# Build plan: from groceries to a salmon dinner

26 December 2026. **The plan from before the app; kept as it was.** What is built now: [the app](08-app.md) and [where we are](decisions.md#where-we-are). Built around Cédric's use case. It replaces section 8 (order of work) of
[the first plan](03-plan-kitchen-app.md); the rest of that document still counts.

## 1. The evening we build for

| Moment | What you see | What happens behind it |
|---|---|---|
| Home with groceries | Type "zal", tap *salmon*, done. The date and usual amount are filled in | Ingredient list, storage table, what you bought before |
| "I want to use my salmon" | At once: real recipes, sorted by what you have. A little later: two or three AI ideas, clearly marked | Code finds and sorts. The AI only understands the question and adds ideas |
| Tap a recipe | A calm, beautiful page. Each ingredient shows *have, low, missing* | Recipe lines linked to your pantry |
| Tap "why?" at a step | Where it comes from: a recipe, a cooking rule, a calculation, or "AI idea" | Every part of a recipe has a stored origin |
| Tap an ingredient | Your digital pantry, at that item | Same ingredient id everywhere |
| Cook | One step per screen, timers | Structured steps |
| "I cooked this" | Pantry goes down, nutrition counts, you rate it | One event feeds everything |

## 2. What I found when I tested this evening

I ran it on our data with a made-up pantry of 21 ordinary items and salmon.

| Test | Result | What it means |
|---|---|---|
| Recipes with fresh salmon, quality A or B | **24** (cod 8, mackerel 2) | The library is thin for "what can I make with X". Importing recipes must come early |
| Nothing missing | 2 | |
| Two things missing | 6 more | "Almost there" must be a main feature |
| Recipes with a photo | **0** | "Visually stunning" needs its own solution, see section 5 |
| A source for "4 minutes skin side down" in a pan | **None found** | The app must be able to say "no source for this time" and give a sign of doneness instead |
| A source for "pat dry, then hot pan" | Yes, rules R21 and R22 | |
| A source for garlic and onions together | The library says **onions first, garlic later**, because garlic burns | The app would have improved your own example |

## 3. Feedback: what I would change

1. **Raw chicken is not good for 5 days.** The storage guide of the Voedingscentrum, as printed by [gezondheid.be](https://www.gezondheid.be/artikel/gezonde-voeding/bewaarwijzer-voor-voedingsmiddelen-2969), says
   2 days in the fridge, mince 1 day, salmon 1 to 2 days. So: the date on the pack always wins; if you skip it, the app takes the *short*
   estimate. Two kinds of date: **use by** (safety, app says "do not eat") and **best before** (quality, app says "look, smell, taste").
   "Freeze it" is one tap and gives new time.
2. **"Nothing is hallucinated" needs a precise meaning.** No system can promise that an AI is never wrong. We can promise: *nothing is shown as
   a fact without a source that code has checked; everything else is labelled "AI idea, not tested"*.
3. **Rough amounts, yes, but in steps:** *full, half, little, gone*. If the pack size is known, the app shows "about 300 g". You are never asked for grams.
4. **Daily goals for calories, protein, fibre and salt; weekly goals for vitamins and minerals.** A single day says little about iron or
   vitamin D. And you see how complete it is: "from what you logged: 5 dinners, no lunches".
5. **Barcodes later: agreed.** But we reserve the place now, so it fits in without rebuilding.
6. **First answers come from code, not from the AI.** The local model needs roughly half a minute to write a full recipe (about 43 tokens a second, measured in October), and longer if the PC sleeps. Real
   recipes appear at once; AI ideas arrive when ready.

## 4. The foundation

Everything you asked for stands on these seven. In this order, because each needs the one before.

| # | Part | Why it is foundation | Now |
|---|---|---|---|
| 1 | **Ingredient list and matching** | Every link in the app goes through it | 726 items, 86% sure; goal 95% |
| 2 | **Amounts to grams** ("1 onion", "1 cup") | Needed for portions, pantry and nutrition | Missing |
| 3 | **Storage times**, per place, opened or not, with *safety* or *quality* | Dates without typing | Missing |
| 4 | **Structured recipe**: steps with ingredients, heat, time, sign of doneness | Cook mode, clickable items, checks | We only have text |
| 5 | **Origin of every part** | Your "clear lineage" | Missing |
| 6 | **Pantry as a list of events** (bought, used, frozen, thrown away) | Undo, history, nutrition, better date guesses | Designed |
| 7 | **Nutrition link** to NEVO | Goals | Missing; needs you, see section 8 |

### How lineage works

Each ingredient choice, step, time and temperature in a recipe has one or more origins:

| Label on screen | Means | Checked by |
|---|---|---|
| **From the source** | Literally in the recipe, book or page. You can open it | Code: the quote must be found in the saved source text |
| **Adapted** | From a real recipe, with what was changed and why | Code: the original and the change are both stored |
| **Cooking rule** | One of our rule cards, with its grade A, B or C | Code: the card exists and fits this step |
| **Often together** | "In 41 recipes in our data", never "science proves it" | Code: counted |
| **Calculated** | Portions, grams, nutrition | Code did it |
| **AI idea, not tested** | No source. Allowed, but it says so | After you cook and rate it: *tested by you* |

**Hard rule:** numbers for time, temperature and food safety may never be only an AI idea. They come from a source or rule, or the app shows
a sign of doneness ("flakes easily, 63 °C inside") instead of a made-up number.

A source that says something is not proof that it is *right*. So a chef's book, a volunteer website and our own rule look different on screen.

## 5. The pages

1. **Home:** use this first, tonight's ideas, this week's goals.
2. **Kitchen:** a drawn fridge, cupboard and freezer with your items inside, and a switch to a plain list.
3. **Find:** "I want to use my salmon", in normal words, plus filters. Works without AI by searching for the ingredient.
4. **Recipe:** story and origin on top, ingredients with pantry colours, steps, a small arrow per step that opens its source, a small "AI" label where needed.
5. **Cook:** one step per screen, big text, timers.
6. **Recipe builder:** by yourself, or with help. The checker looks along. Each save is a version.
7. **Library:** your recipes, imports, the catalogue.
8. **Goals:** day and week.

**Photos.** Never show an AI picture as if it were the dish. Order: the picture of an imported recipe (private), your own photo after cooking, an
open-licence photo with its maker named, and otherwise a strong design with type and colour that needs no photo. The page must be
beautiful without one.

## 6. Where recipes come from

| Way | How | Note |
|---|---|---|
| **Catalogue** | Already there | 3,236 in quality A or B |
| **Paste a link** | Most recipe sites hide a neat data block in the page; the free library [recipe-scrapers](https://github.com/hhursev/recipe-scrapers) (MIT) reads it. No AI needed | First to build: the biggest gain for the least work |
| **Search the internet** | Our own SearXNG searches, code reads the page, you see a preview before anything is saved | Sends only food words, never your pantry list, allergies or goals. Sites that block robots stay blocked |
| **Import a book** | E-book or PDF first, photos of pages later. AI splits it into recipes, the checker compares every amount with the original | Hardest one, so later |

Imported recipes are **private**: they stay in your own database, never in the public repo. Ingredient lists as such are usually not
protected, but the written text and photos can be. I could not confirm the exact Dutch rule for copying a whole book you own, so: only books you own,
only for yourself.

### What we borrow from the local AI repo

Read on 26 December in `local-ai-agent/chat/coder/`. It is your own code and it has tests.

| File | Gives us |
|---|---|
| `tools.py` | `web_search` (SearXNG) and `fetch_page`, which refuses private network addresses |
| `verify.py` | Checks that a quote really is in its source. **This is the core of our lineage** |
| `gateway.py` | Talking to the model through the existing queue |
| `research.py` | The pattern: code does the searching, the model only plans and writes |

We copy these files with a note of where they came from, rather than link to them. Then Dewdrop can change without breaking the kitchen.

## 7. What the AI may do

| Job | AI | Code |
|---|---|---|
| Understand "I want to use my salmon" | Yes, turns it into a search | Runs the search |
| Rank recipes | No | Yes |
| New ideas and combinations | **Yes, freely**, from our ingredients | Shows how common the pair is |
| Write steps | Yes, starting from real recipes and rule cards | Refuses times and temperatures without a source |
| Explain why | Yes, but only with the stored origins | Checks each reference |
| Allergens, safety, nutrition, dates | **No** | Yes |
| Read web pages | Yes, but in a step without any power to save | A page may contain text that tries to steer the AI |
| Save anything | Only a proposal | Saves after your tap |

## 8. Order of work

I changed the order: **one complete evening first, thin but whole**, then widen it. That shows early whether it feels right.

| Step | What | Finished when |
|---|---|---|
| **0. Look and feel** | Clickable mock-up of Pantry, Find and Recipe with the salmon example. No real functions | You say "yes, this is it" |
| **1. Foundation** | Parts 1 to 5 of section 4. Structured steps first for about 100 good recipes, not all 3,699 | 95% matching; every step of those 100 shows its origin |
| **2. The salmon evening, without AI** | Add groceries, pantry, find, recipe page, cook mode, "I cooked this", on your laptop | You can do the whole evening from section 1 |
| **3. More recipes** | Paste a link; recipe builder without AI | 20 of your own favourites are in |
| *Use it* | *Two weeks at home. Needs the homelab and phone access, so your yes first* | *The pantry is still about right* |
| **4. The AI** | First the 40-task test, then questions in words, own ideas, help in the builder, all with lineage | No safety errors, no number without a source, and you prefer it to a plain chat |
| **5. Goals** | Day and week goals, "what fills the gap" | One week matches a calculation by hand |
| **6. Reach** | Internet search, then books | 9 of 10 imports need no correction of amounts |
| **7. Scanning** | Barcode, then receipt | Unpacking a full bag takes under two minutes |

**Why this order**

- *Mock-up first:* you care about how it looks, and changing a drawing is cheap.
- *AI only at step 4:* it can only be as good as the pantry and recipes it looks things up in.
- *Links before books and internet search:* 24 salmon recipes is too few, and a link is by far the easiest fix.
- *Goals after the AI:* they need weeks of logged meals to mean anything.
- *Barcodes last:* they only speed up something that must already work. A test product (Albert Heijn brown beans) was found in Open Food Facts; how
  complete it is for Dutch shops I do not know yet.

### Technology

FastAPI, SQLite and an installable web app, as planned before. Dewdrop uses the same base, so its parts fit. The laptop first; the homelab only
after step 3.

### What is needed from you

1. **NEVO**, the Dutch nutrition table: free, but you must accept RIVM's conditions yourself. Not before step 5.
2. **Goals and allergies:** you enter them in the app, not in chat or in this repo.
3. **Ten dishes you love**, as links or names, for step 3.
4. **Which cookbooks**, and as e-book, PDF or paper. For step 6.
5. **A yes for hosting and phone access**, after step 3.

## 9. Biggest risks

| Risk | What we do |
|---|---|
| Too big to ever finish | Every step is useful alone; stop anywhere |
| Pantry gets out of date | Test it for two weeks before building the AI |
| A guessed date makes someone ill | Short estimates, pack date wins, safety dates look different |
| Lineage becomes decoration | Code checks it; without a check it is shown as "AI idea" |
| Turning recipe text into steps goes wrong | 100 first; the original text always stays visible |

## Sources and how far I read them

Read: the table on gezondheid.be, which cites the Voedingscentrum (its date is unknown to me, and I could not open the original guide); the code of the local AI repo;
one Open Food Facts product. Search summary only: recipe-scrapers, NEVO conditions, copyright. Not available: the American
FoodKeeper table refused my download. The storage times need a proper source check in step 1.
