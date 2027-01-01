# UX and UI

You decide how the app looks and feels. Cédric decides about you: **show him a mock-up and wait for his yes before you change a page.** He likes calm, clear pages ("overzichtelijk"), little text, and uses it on an iPhone.

## Where to change what

| You want to change | File |
|---|---|
| A colour, letter size, corner or speed, everywhere | Part 1 of [app.css](../../app/static/app.css) |
| How one element looks, everywhere | The rest of the same file. There is no other stylesheet |
| What an element consists of | [parts.html](../../app/templates/parts.html), one macro for each |
| Which elements a page has, and in which order | `app/templates/<page>.html` |
| The filter on Cook: its address, words and lists | [filter.py](../../app/pages/filter.py) and [filter.html](../../app/templates/filter.html). What fits is decided in `app/logic/filters.py` |
| The filter in Learn | [foods.py](../../app/pages/foods.py), [foods.html](../../app/templates/foods.html) and [foods-filter.html](../../app/templates/foods-filter.html). What fits is decided in `app/logic/foods.py`. Both filters share the script, the macros and the look |
| What a page gets to show | `app/pages/<page>.py`. It asks `app/logic/` and does not calculate itself |
| Timers, suggestions, ticking steps, going from page to page | [app.js](../../app/static/app.js) |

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
| 1 | **The filter** (6, 8): one good-looking, smooth way to filter, on Cook and in the kitchen | Built like round 11: [pictures](../../mockup/journey/13-the-filter-in-the-app/after-cook.png). [Nutrition](../../mockup/journey/13-the-filter-in-the-app/after-nutrition.png) is in it, with "also show the ones we do not know" and the number of dishes on a quick pick. Mediterranean waits for D18, sex and age for the page Me |
| 2 | **A kitchen that feels real** (5, 7): fridge, freezer, pantry, spice rack with the food in them, your food first, ideas at the bottom | Built like [round 11](../../mockup/journey/11-the-quiet-cabinet/index.html): places, four facts, your food first. [Pictures](../../mockup/journey/12-the-kitchen-in-the-app/after.png). The button "Show, sort" comes with the filter |
| 3 | Timer that covers the Ingredients button (12), tables that break words on a phone (13) | Done, in the pull request of this chat |
| 4 | Smooth (14), and points 4 and 5 of [28 December](https://github.com/cecedabro/sous-chef/pull/18): soft changes, one back button | Built: [phone](../../mockup/journey/16-smooth-and-back/after-phone.png), [laptop](../../mockup/journey/16-smooth-and-back/after-laptop.png). How it works is below. Kitchen and Cook still wait for the server: engine makes that faster. Not yet tried on a real iPhone |
| 5 | Me: "I must not have" without the long list (3), no save button (4) | [Mock-up 14](../../mockup/journey/14-learn-me-idea/index.html), waits for his yes |
| 6 | Cook: the filter of 1 with cuisine, at home, time, effort, diet, tools (8, 10) | Done with 1 |
| 7 | Cook: the map (9) | The blocks of round 11 are in the filter, with the real numbers. A real map comes later |
| 8 | Me: weekly goals that fill themselves in (2). Recipe: share of your week (11) | Needs engine: weekly goals |
| 9 | Learn in a better order, and the why of an idea without the wall of text (points 14 and 5 of [21:45](../feedback/2026-12-27-2145.md)) | Mock-up 14, waits for his yes |
| 10 | The recipe page, wave 3 step 2: macros and vitamins, what each ingredient gives, save, go on where you were. **Nutrition always shows where it comes from** (Cédric, 28 December, through the main chat): one short line with the numbers, "an estimate from the ingredients, not measured, not medical advice". Behind a tap, for each ingredient: how much, which food table, how it was cooked and what that changes. The number first, the rest quiet | Built: [phone](../../mockup/journey/17-the-recipe-page/phone.png), [laptop](../../mockup/journey/17-the-recipe-page/laptop.png). [One normal portion](../../mockup/journey/18-one-normal-portion/phone.png) of a whole dish is on it too. Choosing which pasta waits for engine |
| 11 | The filter in Learn, wave 3 step 3: the most iron per 100 g in two taps, per 100 g or per normal portion, with the cabinet of Cook | Built: [phone](../../mockup/journey/19-the-filter-in-learn/phone.png), [the filter](../../mockup/journey/19-the-filter-in-learn/filter.png), [laptop](../../mockup/journey/19-the-filter-in-learn/laptop.png). Its own page, `/learn/find`, so it fits the old Learn and the one of round 14 |
| 12 | Share with friends, wave 4: start page, invite, guest, account, invites of the owner | Built like [mock-up 21](../../mockup/journey/21-share-with-friends/index.html), which still waits for his yes: [phone](../../mockup/journey/22-accounts-in-the-app/phone.png), [laptop](../../mockup/journey/22-accounts-in-the-app/laptop.png). Not tried on a real iPhone or with real Face ID |
| 13 | The filter and the recipe page "still need work" (Cédric, 28 December). Filter: quick picks on Cook itself; four parts on top instead of eight at the side; what is on stands at the top; a number behind every choice; no empty sliders. Recipe: time, work, people and tools in one line; what you still need first; ingredients, steps and nutrition one tap away; cook one step at a time; safety with the step where it matters | [Mock-up 23](../../mockup/journey/23-filter-and-recipe-ideas/index.html), he said yes to all of it (28 December, through the main chat: "put it all live and I trust your judgement"). In this order: 1. one step at a time, built: [phone](../../mockup/journey/26-cook-step-by-step/phone.png), [laptop](../../mockup/journey/26-cook-step-by-step/laptop.png). 2. the recipe page, built: [phone](../../mockup/journey/27-the-recipe-page-in-parts/phone.png), [laptop](../../mockup/journey/27-the-recipe-page-in-parts/laptop.png). 3. the filter, built: [phone](../../mockup/journey/28-the-filter-with-four-parts/phone.png), [laptop](../../mockup/journey/28-the-filter-with-four-parts/laptop.png) |
| 14 | Judging new pictures on the phone (Cédric, 31 December, through the main chat): "a sort of subpage which I can find from my profile, where I can validate the recipe and ingredient images" | Built, not seen by him yet: [phone](../../mockup/journey/29-pictures-to-judge/phone.png). Proposed: Keep is always in the same place, straight below the picture; the question before "keep all the rest" shows those pictures; after changing an answer you stay with that picture. Not tried on a real iPhone |
| 15 | A photo of your groceries or a receipt, and a search that forgives spelling and understands tags (wave 4) | [Mock-up 30](../../mockup/journey/30-photo-and-search/index.html), waits for his yes. Nothing is built |

## The design round

Cédric is not happy with the design of the pages yet (28 December 2026). He goes through this list, says what to rework, keep or drop, and then we do them one by one. **He has not answered yet: build nothing from it.**

| # | What | Where it stands |
|---|---|---|
| 1 | Learn: a better order | Mock-up 14, waits for his answer |
| 2 | Me: allergies without the long list, no save button, sex and age | Mock-up 14, waits for his answer |
| 3 | Idea page: the "why" without the wall of text | Mock-up 14, waits for his answer |
| 4 | Overall look: letters, colours, spacing, cards, buttons | Built |
| 5 | Kitchen: places, food cards, the "Show, sort" box | Built |
| 6 | Cook: quick picks, dish cards, "Tonight" | Built |
| 7 | Filter on Cook: four parts, numbers behind every choice | Built, new in 0.14.0 |
| 8 | Recipe page: the calmer version | Built, new in 0.14.0 |
| 9 | Cooking step by step | Built, new in 0.14.0 |
| 10 | Filter in Learn: still has the names on the left | Built |
| 11 | Login, invites and account | Built. The login pages: "that side looks great" |
| 12 | Shop | No design round of its own yet |
| 13 | Week | No design round of its own yet |
| 14 | Smaller pages: ingredient, nutrient, saved, surprise, taste, sources | No design round of their own yet |
| 15 | Weekly goals that fill themselves in, and a recipe's share of your week | Later, needs engine |
| 16 | A real map for cuisines | Later |
| 17 | "Mediterranean" as a quick pick | Later, waits for D18 |
| 18 | Choosing which pasta a recipe uses | Later, needs engine |
| 19 | A test on a real iPhone: smoothness, Face ID, the screen staying on | Later, by Cédric |

Proposed order: 4, 6, 8, 5, 1, 2, 3, then 12 and 13.

How we do one page, to save tokens (proposed):

1. Cédric sends one iPhone screenshot with 3 to 5 remarks: what annoys, what must stay, what he wants to do first there. An example of an app he likes helps.
2. A proposal in words, about 10 lines. No code yet.
3. One mock-up, phone size only, two versions next to each other.
4. One round of corrections, all remarks in one message.
5. Build it, with one full check and one set of pictures at the end.

## How going from page to page works

Every page is a plain link and every button a plain form. Without the script, or in an older browser, all of it still works, only less softly.

- **To another page:** the stylesheet does it (`@view-transition`). The bar stays, the rest fades in 0.18 s. Nothing waits for it. With "reduce motion" there is no movement.
- **A button that keeps you on the page** (Buy, Plan, Add, one person more): the script asks the page again and changes only what is different (`visit` in app.js). You stay where you were, and what happened stands in a line below the bar. A form that leads to another page opens that page.
- **Another version of the same page** has `data-swap` on its link or form: the amounts, "Show more", another list in Learn. It is no step in the history, so back never goes through them one by one.
- **Back:** the macro `back`, shown when `above()` in `app/context.py` gives a main page. With the script it goes to where you came from, like the button of the browser. Opened from a link, it goes to that main page.
- **An old page after back:** it comes at once as it was, and when something was changed since, it asks for the new version.
- **A page never keeps loading itself.** Without a tap, the script opens the same address once at most (`alone` in app.js). After that, or when the server does not answer, the page stays and a line says that it may be old. Measured in WebKit on 30 December 2026.
- A new page or button needs nothing special for this. Do not attach things to an element when the page loads: it may be replaced. Listen on the document, as app.js does.

## What Cédric said

Newest on top, short and close to his words. Feedback on a mock-up also gets one line in [the journey](../../mockup/journey/README.md).

| Date | About | What he said |
|---|---|---|
| 2026-12-28 | Accounts | The login pages: "that side looks great" |
| 2026-12-28 | The amount in the kitchen | The same sign as in the filter (three bars), the colours as they are, and a "medium" too: 3, 2, 1 or 0 bars |
| 2026-12-28 | Tabs | Better, but the lit pill must slide smoothly to the tab you choose, on the laptop and the phone |
| 2026-12-28 | Nutrition of a recipe | Per 100 g as the standard, clearly an estimate, not "for one person": Pickert said almost 2,000 kcal |
| 2026-12-28 | Filter and recipe page | "Still need work" |
| 2026-12-28 | Mock-up 23, filter and recipe page | "Put it all live and I trust your judgement" (through the main chat) |
| 2026-12-28 | How it feels | "Still the app is a bit choppy, I want the transition between pages, tabs etc everything to be smooth and more comfortable." And a back button as soon as you are deeper than a main page |
| 2026-12-27 | Round 10, the looks | The wood does not look good, drop it. A texture only if the picture generator on his computer makes it properly. "Show 4 dishes" is ugly, the font does not work there |
| 2026-12-27 | Round 10, the buttons | "Show, sort" is nice, but with a filter sign instead of the dot. It goes below the row of places, on Cook below the switch; the top right is for the profile. The signs for each section are great, the dots there are crowding. "Start again" becomes "Reset filter" |
| 2026-12-27 | Round 10, food | The text under the food looks like one long sentence. Different colours, something between, or on the picture |
| 2026-12-27 | Round 10, nutrition | Sliders must all go the same way. Micros get a list to choose from, like "100% of goal" and "more than goal". "Most" maybe out |
| 2026-12-27 | Round 10, moving | Everything smooth: changing section, changing options, ticking |
| 2026-12-27 | Round 9, which one | First A, then on second thought mainly C on Cook: "the big filter page is nice on the cook side". In the kitchen C too, but as a square under the row of places, not the whole page |
| 2026-12-27 | Round 9, the looks | In A not everything fits. Use different textures, colours and kinds of buttons that explain their function: "now it all looks the same" |
| 2026-12-27 | Round 9, nutrition | Comes from the profile by default and can be changed. Macros: sliders with a number. Micros: a list of what is included, and a "most included" button that orders the recipes by that one. "A nerdy feature, but I'd be curious myself" |
| 2026-12-27 | Round 9, quick picks | A + button to make your own filter preset |
| 2026-12-27 | Mock-up round 8 | Asked for real research, with sources and real filters, and three other options that still fit the app |
| 2026-12-27 | Mock-up round 7, in general | "I don't really like it." Keep the smooth animations, "that's great". It is a big list of items and nothing more, "sad", but the kitchen comes later. The row of words for the places is fine for now |
| 2026-12-27 | Round 7, the filter box | It comes from the top, not from below. Great looking, clear, in theme, "not random AI slop". Big sections, each its own box that opens; never all options at once. Different functions get different controls: a switch is a switch, a tick is a tick. The buttons are too big and too in your face |
| 2026-12-27 | Round 7, the kitchen | "Under the name" becomes a list of boxes to tick: date added, amount, last used, days until spoiled. The order follows one of those. "By place" says nothing |
| 2026-12-27 | Round 7, Cook | Any, all in stock and buy up to 3 are solid, but is this the place? "Duration" with a slider and a box you can type in. Diet comes from the profile, visible, and can be changed here |
| 2026-12-27 | Round 7, cuisine | More than one. All by default, or from the profile. Layers that open: continent, then Greek or Indian, then regional ones like Scottish or from the Pyrenees, and Mediterranean has a place too. A map button next to it, a heat map to choose a region with |
| 2026-12-27 | Round 7, new sections | Nutrients per serving with a minimum. Allergies and preferences, from the profile and changeable, also for "I do not like tomatoes" |
| 2026-12-27 | How we work | The filter is made hand in hand with the engine chat, which knows what data there is |
| 2026-12-27 | Mock-up round 6 | "It didn't feel like a real kitchen, and the rounded crop with glow just doesn't fit the aesthetic" |
| 2026-12-27 | What comes first | Most important is how we build in the filter: "good looking, functional, smooth" |
| 2026-12-27 | How we work | Keep a list of what is left, start with the first item, and write feedback in one sensible place, not scattered over the repo |

## What the research says about filters

Read on 27 December 2026, for round 9. "Tested" means they watched people use it. Nobody tested a filter for one household, so this is about shops and government sites.

| What they found | Source | What round 9 does with it |
|---|---|---|
| Keep results in sight while filtering, and the number of results always visible | [NN/g, 2015](https://www.nngroup.com/articles/mobile-faceted-search/), advice from their tests | A and B leave dishes in view; all three have "Show 12 dishes" |
| Show the chosen filters above the list, each easy to remove. Otherwise people forget them and think there is nothing more | [Baymard, 2026](https://baymard.com/research-articles/how-to-design-applied-filters), tested | Labels with a cross in A and C. In B the sentence itself |
| Put the most used filters in the open: saves a trip into the panel | [Baymard, 2023](https://baymard.com/research-articles/promoting-product-filters), tested | The row in A, the quick picks in C |
| A slider is hard to put on an exact number, and a thumb hides what is below it | [NN/g, 2015](https://www.nngroup.com/articles/gui-slider-controls/), advice | The value and the marks are above the slider, and marks can be tapped |
| Most sliders have an even scale while most things sit at one end. Always add a box to type in | [Baymard, 2015](https://baymard.com/research-articles/slider-interfaces), tested | Small steps up to 50 minutes, bigger ones after. The box stays |
| Sections that fold open save room, but a long open one makes people lose their place | [NN/g, 2015](https://www.nngroup.com/articles/mobile-accordions/), observed | No long folding list any more: one section at a time, its name stays in view |
| Do not hide choices behind menus; use round ticks instead of a drop-down | [DWP, British government](https://design-system.dwp.gov.uk/contribute/filters), their own research | Allergies are ticks now, no menu |
| Wait for an "Apply" button, or change at once? They say wait on a phone, because pages load slowly | [NN/g, 2016](https://www.nngroup.com/articles/applying-filters/) and DWP | We change at once: the server is in the house. To check with the real 4,267 recipes |

Real example: Allerhande (seen 27 December 2026, only the list of filters, then the site blocked the browser) starts with a mixed group of popular ones, such as easy, main course, vegetarian and quick, and has the number of recipes behind every choice.

Not found: a test of filters written as a sentence (B), or of panels from the top against panels from below. Reaching the top of a phone with a thumb is harder, so closing is always possible lower on the screen.

## A look for each kind of button

Made for round 10, without the wood since round 11. Flat colours, no texture. Proposed.

| It does | It looks like | Where |
|---|---|---|
| Opens the filter | A brass line around a filter sign and a word; filled when it is open | Under the row of places, under the switch on Cook |
| Goes to a section | A sign and a name; the lit block slides to the one you are in | Left in the filter |
| One of these | A block that slides, or a round tick | At home, macros or micros, diet |
| As many as you like | A square box with a tick | Cuisine, tools |
| An amount | A slider with a box to type in. Left is always "any" | Duration, macros |
| One from a short list | A field with an arrow; a brass line when it is set | Micros |
| Is on now, tap to take off | A cream label with a cross | Under the title on Cook |
| Puts in order | Blue round ticks | Sort by |
| Leaves out | Red clay with a cross | Allergies, what I do not like |
| A ready-made choice | A small painting | Quick picks |
| Go | Solid cream, only one in sight | Show 12 dishes, Save |

Facts with a food: days left and the amount are on the picture, days in red or yellow when it is urgent. Date added and last used are below the name, each with the same sign as in "Show with each".

Why, read on 27 December 2026:

- Buttons that hardly look like buttons took people 22% longer, measured with 71 people: [NN/g, 2017](https://www.nngroup.com/articles/flat-ui-less-attention-cause-uncertainty/).
- Few colours, one meaning for each, and the strongest one only for the main button: [NN/g, 2021](https://www.nngroup.com/articles/color-enhance-design/), advice. Real research on what a colour "means" hardly exists, they say.
- Never colour alone: always a shape, sign or word too, and lines and signs need a contrast of 3 to 1: [W3C on colour](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html) and [on contrast](https://www.w3.org/WAI/WCAG22/Understanding/non-text-contrast.html), the official web standard.
- Real materials help when they explain what something does. As decoration they are clutter: [NN/g, 2024](https://www.nngroup.com/articles/skeuomorphism/), advice.
- Round is one choice, square is as many as you like: [NN/g, 2004](https://www.nngroup.com/articles/checkboxes-vs-radio-buttons/), advice.
- Own presets: a clear name, and apart from the ready-made ones: [Cloudscape](https://cloudscape.design/patterns/general/filter-patterns/saved-filter-sets/), [Pencil & Paper](https://www.pencilandpaper.io/articles/ux-pattern-analysis-enterprise-filtering). Only advice, no test found.

About the numbers in the nutrition part:

- "It is in the dish" means at least 15% of a day in one serving. That comes from the [European rule for food labels](https://www.legislation.gov.uk/eur/2011/1169/annex/XIII), which counts it for 100 g. Using it for a serving is our own choice.
- Only 694 of 4,267 recipes have nutrition we dare to show. If the profile limits everything by default, most dishes would be gone. So dishes without numbers stay in sight by default, and say so. Ask for a vitamin and they go, because then it is about the number.
- A whole daily goal in one serving is rare, so the list also has 15% and 50%. "100%" means at least 100, "over my goal" means more than 100: nearly the same.
- Folate is not in the tables for most of the foods in this mock-up, so it is not in the list yet.

## What version 1 of the filter needs

Cédric chose [round 11](../../mockup/journey/11-the-quiet-cabinet/index.html) as the first version. Counted on 27 December 2026 on our 4,267 recipes. **1** = version 1 does not work without it, **2** = makes it much better, **3** = later.

**Already there, thank you:** days left and amount in the kitchen; at home, time, effort, diet, tools and one cuisine in `app/logic/filters.py`; allergies in the kitchen settings; continent and region per cuisine.

The state of each point is kept in [filter-data.md](filter-data.md), the shared list.

### Engine and data model

| # | First | What | What the page needs back |
|---|---|---|---|
| D1 | 1 | Date added and last used for each thing in the kitchen. The log has the raw facts | Per item two dates, or "not yet". Only changing the amount is not "added" |
| D2 | 1 | Nutrition per serving for a dish: energy, protein, carbohydrate, fat, fibre, and the vitamins and minerals | Per nutrient: amount, unit, part of the daily goal, and yes or no for "complete". Or unknown, with the reason |
| D3 | 1 | A nutrition filter in `Wish`: at most or at least for energy and macros; for vitamins and minerals at least 15, 50 or 100% of the daily goal, or above it | Yes, no or unknown, like the other filters, with how many it hides. The page can choose to show the unknown ones too |
| D4 | 1 | More cuisines at once, and a whole continent or region | A dish fits when one of them fits, with the number of dishes per cuisine, region and continent |
| D5 | 1 | Allergies in `Wish` | The same three answers. Never "free from" |
| D6 | 1 | "I do not like": ingredients to leave out, for now or always | A place to keep them, and a search by name |
| D7 | 1 | Own quick picks: a name and a set of choices | Save, change, remove. A choice that no longer exists must not break it |
| D8 | 1 | Own standard for energy and macros in the profile | The numbers the sliders start with. Empty = "any" |
| D9 | 1 | How many dishes fit, while he moves a slider | Fast enough for each change. Now about 0.15 s on the Mac; not measured on the server |
| D10 | 2 | More recipes with nutrition. Only 694 have numbers we dare to show. 2,641 do not say for how many people, and for 1,102 that is the only thing missing | An idea how to handle those, for example an estimate that says it is one. Not a silent guess |
| D11 | 2 | Heavy ingredients without a weight: 1,889 recipes, for 365 the only problem. Most often flour, cheese, bacon, potato, chicken, butter, sugar, rice, beef, bread | Fewer of them |
| D12 | 2 | More recipes with a time: 1,788 have one | A time from the steps, marked as an estimate |

### Guidelines, sources and lineage

| # | First | What | Why |
|---|---|---|---|
| D13 | 1 | Which daily goal belongs to "15% of goal" for iron, calcium, magnesium, zinc, potassium, selenium and vitamins A, C, D, E and B12 | The mock-up uses the EU food label numbers. S6 says D, E and selenium are no weekly goal. May they be in this list, with which number and which words? |
| D14 | 1 | What to say at "over my goal", and for which nutrients there is an upper limit | More is not always better, and "over" must not look like advice |
| D15 | 2 | Missing values in the food tables, for the foods that are used most. See below | One missing food makes the whole dish uncertain |
| D16 | 2 | Weights for a cup, a piece or a slice of the foods in D11, from a source | Without a weight no nutrition |
| D17 | 2 | A check of the allergens for the most used ingredients | They are still an unchecked draft, and this filter leans on them |
| D18 | 3 | Cuisines over borders, such as Mediterranean, and regional kitchens, with a source and the recipes that belong to them | 105 cuisines have a dish, but regional is almost only Scottish. 2,108 recipes name no cuisine |

**Built by engine on 27 December 2026** (branch `claude/kitchen-dates`, not merged yet): D1, `kitchen.dates()`. "Last used" is the last dish he logged with it. When that branch is in: pass `leftovers=True` to `kitchen.cooked(...)` on the `/leftover` page in `app/pages/kitchen.py`, or eating leftovers counts as using the food again. Not before, because the function does not know the word yet.

**Answered by sources on 27 December 2026** (S7 and S8, proposed; on their branch, not merged yet):

- D13: the EFSA amount for one day, by sex and age; not known = the highest. So not the food label numbers of the mock-up. Vitamin D, E and selenium may be in the list, each with a short note.
- D14: above 100% the page says "More than a whole day", never that it is better. Seven nutrients have an upper limit; for vitamin A only retinol counts. Without a limit the page says nothing about it.
- Never "source of", "rich in" or "high in" because of this filter. A missing number is unknown, never little.

For D15, of the 694 dishes with numbers, this many have a value for every food of 25 g or more per serving:

| Nutrient | Complete | Missing most often in |
|---|---|---|
| Folate | 162 | onion, water, milk, flour, sugar, potato. Left out of the filter for now |
| Selenium | 301 | flour, sugar, potato, tomato, chicken stock |
| Vitamin D | 541 | tomato, butter, chicken stock |
| Vitamin B12 | 574 | tomato, chicken, basmati rice |
| Vitamin A | 597 | cheese, spaghetti, shrimp |
| Vitamin C | 625 | chicken breast, cheese, basmati rice |
| Iron | 628 | rice, chicken, leek |
| Vitamin E, zinc | 629, 634 | basmati rice; butter |
| Magnesium, potassium, calcium | 661, 669, 671 | basmati rice, self-raising flour |
| Fibre, salt, protein, carbohydrate, fat | 677 to 694 | almost complete |

Some gaps may be a real zero that the table leaves empty, such as B12 in a tomato or folate in water. Only fill in zero when a source says so.

## Plan for the filter, round 8

**He said yes to a mock-up of this plan.** That there is too little data for some filters comes later; he takes that up with the engine chat himself. One panel that comes down from the top, the same on Kitchen and Cook, with other sections in it. Closed, each section is one line with its choice behind it, so the closed panel is also the summary. One section open at a time. Results change at once, with the animation of round 7.

| Section | Control | What the data can do today (counted on 4,267 recipes) |
|---|---|---|
| Kitchen: show with each item | Tick boxes: days until spoiled, amount, date added, last used. One of them, or the name, is the order | First two: ready. Added and last used: the log has it, engine makes the function |
| Cook: at home | A small switch outside the panel: any, all in stock, buy up to 3 | Ready |
| Cook: duration | Slider with a box to type in. The end of the slider is "no limit" | 1,788 have a time |
| Cook: diet | One line, "from your profile", to change for now or for good | Ready. No meat fits 1,285 for sure and is unknown for 1,334; vegetarian 535 and 1,776; vegan 133 and 640 |
| Cook: cuisine | A tree with ticks: continent, region, cuisine, regional kitchen. Groups over borders, such as Mediterranean, apart. A map button | 2,159 name a cuisine, 105 cuisines have a dish. Continent and region: ready. Regional: almost only Scottish. Groups: not there. The filter takes one cuisine now, must take more |
| Cook: nutrition per serving | A line for each wish: nutrient, at least or at most, a number. "+ Add" for more | 694 have numbers we dare to show |
| Cook: allergies and preferences | Allergies from the profile; "I do not like" with a search field | Allergies: ready, a draft. Dislikes: not kept anywhere yet |
| Cook: effort and tools | Ticks | Ready |

Two rules for all sections: what comes from the profile says so, and a change here is only for now, unless you press "make this my standard". Every section can say how many dishes it hides because we do not know.

What it needs from the other chats: see [the list above](#what-version-1-of-the-filter-needs).

## Decisions

| # | Date | Decision | Status |
|---|---|---|---|
| U1 | 2026-12-27 | No rounded cut-outs and no glow around the food pictures | Agreed |
| U2 | 2026-12-27 | The filter comes first, then the look of the kitchen | Agreed |
| U3 | 2026-12-27 | The list and the feedback of this chat live in this file, nowhere else | Proposed |
| U4 | 2026-12-27 | The filter comes from the top of the screen and has sections that open one by one | Agreed |
| U5 | 2026-12-27 | Changes in a list stay animated, like in round 7 | Agreed |
| U6 | 2026-12-27 | Cook gets the cabinet: a big filter page, names on the left, choices on the right. The kitchen gets the same as a small box under the row of places | Agreed |
| U7 | 2026-12-27 | Every kind of button has its own look and colour, see the table above. Which ones exactly | Proposed |
| U8 | 2026-12-27 | No wood or other texture for now. Only if the picture generator makes it | Agreed |
| U9 | 2026-12-27 | The profile is at the top right, the filter button below the row of places or the switch | Agreed |
| U10 | 2026-12-27 | Round 11 is the first version of the filter | Agreed |
| U11 | 2026-12-27 | On the kitchen page the strip "Use first" is gone: in each place, what must go first stands in front, red at 2 days or less, yellow at 5 or less | Proposed |
| U12 | 2026-12-27 | Spices are the herbs and spices in the cupboard, the pantry is the rest of it. In the data both stay "cupboard" | Proposed |
| U13 | 2026-12-27 | How much there is of a food: three blocks, all green = enough, one yellow and the word "low" = low. The same sign for every food | Proposed |
| U14 | 2026-12-27 | "I cooked this" is a small button, below the title and after the last step. The questions come in a window | Proposed |
| U15 | 2026-12-27 | "What kind" (dinner, breakfast, bread) is a part of the filter too. Round 11 did not have it, and the old list next to the search box went away | Proposed |
| U16 | 2026-12-27 | An allergy that is off for now always shows above the dishes, and the web address holds only what differs from Me, so an old link never hides a new allergy | Proposed |
| U17 | 2026-12-27 | "Sort by" in the kitchen sorts inside each place. Round 11 made one long list, but the places are what makes it a kitchen | Proposed |
| U18 | 2026-12-27 | Every slider starts at the left with "any", also the time. Protein and fibre are "at least", the rest "at most"; a tap turns it around | Proposed |
| U19 | 2026-12-27 | Calories and protein stand on every dish card that we can count. Bars only for the vitamins and minerals you asked for | Proposed |
| U20 | 2026-12-27 | Dishes that surely fit always come first and give the number on the button. The ones we do not know come after them, under their own heading, for every filter with "Also show" and also for a standard from Me | Proposed |
| U21 | 2026-12-28 | One back button, at the left in the bar, in the place of the name Sous-chef. Not on the five parts and Me | Proposed |
| U22 | 2026-12-28 | No movement takes longer than 0.25 s, also in the filter (that was 0.32). After 0.2 s of waiting a thin line in the bar says that something is on its way | Proposed |
| U23 | 2026-12-28 | A button that keeps you on the page does not load the page again, and other amounts of a recipe are no steps in the history | Proposed |
| U24 | 2026-12-28 | The recipe page shows four numbers at once and all others behind one tap. A tap on a number opens its breakdown on the same page, so the address keeps it and back brings you to it again | Proposed |
| U25 | 2026-12-28 | An ingredient that gives less than 1% of a number has no row, only its name under "almost nothing from" | Proposed |
| U26 | 2026-12-28 | We no longer guess for how many people a recipe is, also not for the amounts. It follows E22 | Proposed |
| U27 | 2026-12-28 | "Go on with" stands on top of Kitchen and Cook, for two dishes at most, with "not now". Saved recipes have a button next to the filter, and a page of their own | Proposed |
| U28 | 2026-12-28 | One normal portion of a whole dish stands in its own box below the numbers of the dish, always with what it is and where it comes from. No portion known: no box | Proposed |
| U29 | 2026-12-28 | The filter in Learn is a page of its own, with six nutrients in sight and the rest in the filter. Learn, the lists and the pages of the nutrients lead to it | Proposed |
| U30 | 2026-12-28 | It starts per 100 g. When dried herbs win, one line says that you eat little of them and offers normal portions | Proposed |
| U31 | 2026-12-28 | "At least" and "at most" for vitamins and minerals are amounts here, not a part of a day as on Cook. A part of a day per 100 g looks like the rule for a claim on a label, and that we never make | Proposed |
| U32 | 2026-12-28 | One amount for a day on every page: EFSA, and the EU food label only where EFSA has no fixed amount. The page names which one | Agreed (through the main chat) |
| U33 | 2026-12-28 | The choice on Me is now "what I need in a day": the highest, for men or for women, and it counts everywhere. Year of birth and menopause wait for the page Me of round 14 | Proposed |
| U34 | 2026-12-28 | The start page and an invite have a painting and no bar. Name and password always stand first, Face ID below them, so it works on every device | Proposed |
| U35 | 2026-12-28 | A guest sees only the tabs Cook and Learn, on every page the line that we do not know their allergies, and dishes at once instead of "your kitchen is empty". No "missing" with a dish or an ingredient | Proposed |
| U36 | 2026-12-28 | Account, invites and people stand below Me as it is now. An invite asks one number of people, so there is no switch between one person and a group. The page of an invite asks the server what the invite says, with the code in the form and never in an address | Proposed |
| U37 | 2026-12-28 | Deleting an account asks the password, removing somebody asks their name. Both in a window, both in red | Proposed |
| U38 | 2026-12-28 | The amount of a food is the sign with three bars: 3 green is enough, 2 green is medium, 1 yellow is low, 0 is gone. It has a name for a screen reader | Agreed; the colour of medium is proposed |
| U39 | 2026-12-28 | The lit pill in the bar slides to the tab you tap, 0.24 s, and goes on in the new page from where it was. Not with "reduce motion", and not between a tab and Me | Agreed; the last part is proposed |
| U40 | 2026-12-28 | Nutrition of a dish is per 100 g, and the title says "an estimate". A share of a day stands only with the numbers for one person, never with 100 g: a part of a day per 100 g looks like a claim on a label (U31). When something is missing, 100 g and a normal portion say "about" (≈), not "at least" (≥): what is missing has a weight too | Agreed: per 100 g and "an estimate". The rest is proposed |
| U41 | 2026-12-28 | "For one person" stays as the second choice, with a warning when it cannot be a normal plate. When we do not know the weight of a dish, the old numbers stay, with the reason | Proposed |
| U42 | 2026-12-28 | A card on Cook says per 100 g too. When you filter on nutrition it says "in one serving", because the filter counts that | Proposed |
| U43 | 2026-12-28 | Cooking shows one step at a time in big letters, with the food for it, a timer, and Previous and Next. "Next" is what marks a step as done, so the kitchen knows where you were. The whole list stays, one tap away | Agreed (through the main chat) |
| U44 | 2026-12-28 | Safety while cooking: step 1 shows every line. After that a line stands with each step that names its food, and with each later step that heats something. A line that fits no step stands above all steps. The recipe page keeps its whole list. Rather one time too many than lost | Proposed |
| U45 | 2026-12-28 | The lower button says "Previous", not "Back": the bar already has a Back, to the page before. Two hours or more is written as hours: "13 hours", not "775 min" | Proposed |
| U46 | 2026-12-28 | The recipe page starts with one line of facts: time, effort, people, what you need. What we do not know is left out, never guessed | Agreed (through the main chat) |
| U47 | 2026-12-28 | What you still need stands first, with its button. "You have the rest" only when that is sure; with a "maybe" or "check" in it, it says "The rest" | Agreed (through the main chat); the words are proposed |
| U48 | 2026-12-28 | Ingredients, steps and nutrition are three parts on a phone, one at a time. On a laptop, and without the script, everything is in sight. Safety stands above the steps, and the ingredients lead to it | Agreed (through the main chat); the laptop and the place of safety are proposed |
| U49 | 2026-12-28 | The filter on Cook has four parts on top: basics, nutrition, cuisine, leave out. What is on stands above them, each with a cross. Quick picks stand on Cook itself | Agreed (through the main chat) |
| U50 | 2026-12-28 | Behind a choice stands how many dishes surely fit when you choose it, with everything else as it is. No number for allergies, and none after "without onion" in the search box: rather none than a wrong one | Agreed (through the main chat): a number; what it means is proposed |
| U51 | 2026-12-28 | Nutrition is filtered per 100 g, and a slider is only there when you add it. A choice "in one serving" from before stays and counts too, with a cross, but there are no new ones | Agreed (through the main chat); how older ones stay is proposed |
| U52 | 2026-12-28 | The time keeps its slider and its box, which mock-up 23 did not have: Cédric asked for both on 27 December | Proposed |
| U53 | 2026-12-30 | A page opens another address by itself once at most, until you tap something. When the server does not answer, the page stays as it was, with a line that it may be old | Proposed |
| U54 | 2026-12-30 | "Soup" is a quick pick on Cook, and "Only soup" a tick under Kind of dish in the filter, so it stays on when you change something else. It works next to the kind: dinner and soup | Asked through the main chat; the place of the tick is proposed |
| U55 | 2026-12-31 | After a photo, every food is asked one by one, also the ones we are sure of. No "yes to all". The ones with a doubt, and raw meat and fish, may come first. Mock-up 30 still shows one page for the sure ones: that page goes (decision 119) | Agreed |
| U56 | 2026-12-31 | "Sure" is decided by code, never by what the model says about itself: the line was right before, or its name is exactly one of our foods. Raw meat, raw fish and look-alikes are never in that group. Since U55 it only decides the order and the words on the card, never whether we ask | Proposed |
| U57 | 2026-12-31 | The date on a pack is one tap on a day, and that tap is also the yes. No date found: the food goes in with "date missing", never with an estimate | Proposed |
| U58 | 2026-12-31 | What the search made of your words stands right below the box, with a way to search for exactly what you typed. After a search the quick picks make room for the dishes | Proposed |
| U59 | 2026-12-31 | No result: first what you get when you take one thing off, with the number, then dishes close to it. Never an offer to take off an allergy. An unknown word after "without" shows no dishes at all | Proposed |
