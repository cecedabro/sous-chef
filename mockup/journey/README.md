# The design journey

Every round of mock-ups, oldest first. Each folder has the pictures and the clickable `index.html` of that round. They are never changed afterwards.

## 1. First idea (26 December 2026)

A plain pantry list with coloured blocks, and recipe pages with one big picture.
**Cédric:** loved the big recipe pictures. Found the pantry cluttered, did not like the font, and found the "Why?" button too aggressive. He asked for a real fridge, cupboard and freezer with the food inside.

![Kitchen](01-first-idea/01-kitchen-laptop.png)
![Recipe](01-first-idea/03-recipe-laptop.png)

## 2. The drawn kitchen (26 December 2026)

Fridge, cupboard and freezer with clickable food, off-white background, another font, a small arrow instead of "Why?".
**Cédric:** "way better". Asked to see the same idea in other art styles before settling.

![Kitchen](02-drawn-kitchen/01-kitchen-laptop.png)

## 3. Five art styles (26 December 2026)

Flat, storybook, clay, paper and retro print. Same drawings, other look.
**Cédric:** still likes the original flat style best. Asked for five more styles, much further away, with real examples before anything is drawn.

![All five styles](03-five-art-styles/00-compare-all.png)

## 4. Five very different ideas (26 December 2026)

Not a mock-up: a page with real examples made by other people. Felt and wool, Delft blue, pixel art, Japanese woodblock print, Dutch old master. Credits are under each picture.
**Cédric:** "really cool". Wants the Dutch old master, the Japanese print, or realistic small versions of each item, perhaps with a switch. The pictures will come from image generation on his own PC.

![Style ideas](04-style-ideas/00-all-ideas.png)

## 5. Pictures in the app (night of 27 December 2026)

Each ingredient in three styles: flat, Dutch master and old print. Here are 60 of them [next to each other](05-pictures-in-the-app/index.html). Every picture was looked at by the AI; Cédric has not seen them yet.

![Dutch master](05-pictures-in-the-app/dutch.jpg)

## 6. Feedback on 0.5.0: one look (27 December 2026)

Cédric chose Dutch master as the only look. [Clickable](06-feedback-one-look/index.html): a real fridge, pantry and spice rack, filters, a map, his own week, and a timer that covers nothing. His words and the plan: [feedback of 12:26](../../docs/feedback/2026-12-27-1226.md). **He does not like it:** "it didn't feel like a real kitchen, and the rounded crop with glow just doesn't fit the aesthetic."

![Kitchen](06-feedback-one-look/01-kitchen.png)

## 7. The filter (27 December 2026)

One filter for the kitchen and for Cook, drawn in three ways to choose from: [clickable](07-the-filter/index.html). Tabs with a sheet, a sentence with words you tap, and a row that opens. Every choice says how many things are left. The food pictures are whole now, side by side, so their tables make one shelf. The kitchen itself is the next round. **Cédric:** "I don't really like it", but keep the smooth animations. The filter must come from the top, in sections that open, with other controls for other functions. All his points: [the guide of UX](../../docs/areas/ux.md#what-cédric-said).

![Tabs](07-the-filter/01-tabs.png)
![Tabs, the sheet](07-the-filter/02-tabs-sheet.png)
![A sentence](07-the-filter/04-sentence.png)
![A row that opens](07-the-filter/05-row.png)

## 8. The filter from the top (27 December 2026)

One panel that comes down, with sections that open one by one: [clickable](08-filter-from-the-top/index.html). Ticks for what to show with each item, a slider with a box for the duration, cuisines in layers with a map button, nutrition per serving, allergies and preferences from the profile. The dishes and the profile are examples; the numbers on the map are real. The map is only blocks for now. **Cédric:** asked for research and three other options.

![Kitchen, the filter](08-filter-from-the-top/02-kitchen-filter.png)
![Cook, the filter closed](08-filter-from-the-top/04-cook-filter.png)
![Duration](08-filter-from-the-top/05-duration.png)
![Cuisine](08-filter-from-the-top/06-cuisine.png)
![Map](08-filter-from-the-top/07-map.png)

## 9. Three filters (27 December 2026)

Made after [research](../../docs/areas/ux.md#what-the-research-says-about-filters): [clickable](09-three-filters/index.html), switch between them on top. **A Labels:** a row of labels, one opens at a time, the dishes stay in view. **B Sentence:** the filter is a sentence, tap a word to change it. **C Cabinet:** names on the left, choices on the right, starting with quick picks as paintings. Same pretend dishes in all three. **Cédric:** C for Cook, C as a small box for the kitchen; not everything should look the same; nutrition from the profile; own quick picks.

![A, duration](09-three-filters/02-a-duration.png)
![A, cuisine](09-three-filters/03-a-cuisine.png)
![B, nutrition](09-three-filters/05-b-nutrition.png)
![B, the kitchen](09-three-filters/06-b-kitchen.png)
![C, quick picks](09-three-filters/07-c-cabinet.png)
![C, cuisine](09-three-filters/08-c-cuisine.png)

## 10. The cabinet (27 December 2026)

C worked out, with [a look for each kind of button](../../docs/areas/ux.md#a-look-for-each-kind-of-button): [clickable](10-the-cabinet/index.html). Nutrition comes from the profile: macros with sliders, micros with ticks and a "Most" button that puts the dishes in order. A + makes your own quick pick. The kitchen has a small box under the row. Dishes, amounts and profile are examples; what is in each food comes from our own tables. **Cédric:** the signs are great, the wood goes, the text under the food needs air, sliders the same way round, everything smoother.

![Cook](10-the-cabinet/01-cook.png)
![Quick picks](10-the-cabinet/02-quick-picks.png)
![Make your own](10-the-cabinet/03-make-your-own.png)
![Macros](10-the-cabinet/04-macros.png)
![Micros](10-the-cabinet/05-micros.png)
![Most iron first](10-the-cabinet/06-most-iron.png)
![The kitchen](10-the-cabinet/10-kitchen.png)

## 11. The quiet cabinet (27 December 2026)

Round 10 without wood: [clickable](11-the-quiet-cabinet/index.html). The filter button has a sign and sits below the row; the profile is at the top right. Facts about the food are on the picture and below the name, apart from each other. Sliders all start at "any" on the left. Micros have a list: 15, 50 or 100% of the daily goal, or more. Only what changes is redrawn, so ticks, blocks and lists move softly. **Cédric:** this is the first version of the filter.

![The kitchen](11-the-quiet-cabinet/01-kitchen.png)
![Show with each](11-the-quiet-cabinet/02-kitchen-show.png)
![Cook](11-the-quiet-cabinet/04-cook.png)
![Quick picks](11-the-quiet-cabinet/05-quick-picks.png)
![Macros](11-the-quiet-cabinet/06-macros.png)
![Micros](11-the-quiet-cabinet/07-micros.png)
![The goal on a dish](11-the-quiet-cabinet/08-goal-on-a-dish.png)

## 12. The kitchen in the app (27 December 2026)

No mock-up but the real page, with pretend food: the kitchen of round 11, still without "Show, sort". The dishes and ideas moved to the bottom, see [the whole page](12-the-kitchen-in-the-app/after-whole.png). **Cédric:** not seen yet.

![Before](12-the-kitchen-in-the-app/before.png)
![After](12-the-kitchen-in-the-app/after.png)

## Adding a round

1. Copy `mockup/index.html` to `mockup/journey/NN-name/index.html` and write a `shots.json` next to it (see an older round).
2. Run `python3 tools/save_mockup_round.py NN-name`. It makes the pictures and puts a copy of everything in `~/Downloads/sous-chef-mockups/`.
3. Add the round here, with what Cédric said about it.

## 13. The filter in the app (27 December 2026)

Not a mock-up: round 11 built, with pretend food and the real recipes. Also the new sign for the amount and the small "I cooked this". Nutrition came a little later, with the functions of engine.

![Before: Cook, Kitchen, a recipe](13-the-filter-in-the-app/before.png)
![Cook with the filter](13-the-filter-in-the-app/after-cook.png)
![Nutrition: macros, micros, and on the dishes](13-the-filter-in-the-app/after-nutrition.png)
![Kitchen and a recipe](13-the-filter-in-the-app/after-kitchen-and-recipe.png)

## 14. Learn, Me and the why of an idea (27 December 2026)

One clickable page, after his feedback of 21:45. The counts on Learn and the three ideas come from our data; the person on Me is made up. Waits for his answer.

![Learn](14-learn-me-idea/01-learn.png)
![Me](14-learn-me-idea/02-me.png)
![Me, allergies open](14-learn-me-idea/03-me-open.png)
![An idea](14-learn-me-idea/04-idea.png)

## 16. Smooth, and one back button (28 December 2026)

No mock-up but the app itself, with pretend food. The bar stays and the rest fades, every page below a main page has a back button, and a button such as "Plan this dish" keeps you where you are. Number 15 is the round of recipe pictures of the main chat.

![From Kitchen to Cook, on a slow line](16-smooth-and-back/to-another-page.png)
![Phone](16-smooth-and-back/after-phone.png)
![Laptop](16-smooth-and-back/after-laptop.png)

## 17. The recipe page (28 December 2026)

The app itself, with pretend food. Four numbers at once, vitamins and minerals behind one tap, and each number shows which ingredient gives how much and how we know it. Saving, and going on where you were.

![Phone](17-the-recipe-page/phone.png)
![Laptop](17-the-recipe-page/laptop.png)

## 18. One normal portion (28 December 2026)

The app itself. A dish that does not say for how many people it is now also shows one normal portion, when the Norwegian food table has one for that kind of dish.

![Phone](18-one-normal-portion/phone.png)
![Laptop](18-one-normal-portion/laptop.png)

## 19. The filter in Learn (28 December 2026)

The app itself, with pretend food. Which food has the most iron, in two taps, per 100 g or per normal portion. The filter is the cabinet of Cook with other choices in it.

![Phone](19-the-filter-in-learn/phone.png)
![The filter](19-the-filter-in-learn/filter.png)
![Laptop](19-the-filter-in-learn/laptop.png)

## 20. One amount for a day (28 December 2026)

The app itself, with pretend food. The page of a nutrient, the list in Learn, the bars of a food and the choice on Me all use the amounts of EFSA now, as the filters did already.

![Phone](20-one-amount-for-a-day/phone.png)
![Laptop](20-one-amount-for-a-day/laptop.png)

## 21. Share it with friends (28 December 2026)

A mock-up, with an invented name and invites. The start page, an invite, what a guest sees, my account, and the invites of the owner. Waits for Cédric's answer.

![Start](21-share-with-friends/01-start-laptop.png)
![Invite](21-share-with-friends/05-invite-phone.png)
![Guest](21-share-with-friends/08-guest-phone.png)
![Account](21-share-with-friends/09-account-phone.png)
![Invites](21-share-with-friends/11-invites-phone.png)

## 22. Accounts in the app (28 December 2026)

The app itself, with made-up people and food. Different from round 21: invites stand on Me, and ask one number of people.

![Phone](22-accounts-in-the-app/phone.png)
![Laptop](22-accounts-in-the-app/laptop.png)

## 23. Ideas for the filter and the recipe page (28 December 2026)

Cédric: "the filters and recipe pages still need work". Five ideas for each, with invented numbers, so he can react. Nothing of it is built.

![Filter](23-filter-and-recipe-ideas/filter.png)
![Recipe page](23-filter-and-recipe-ideas/recipe.png)

## 24. Nutrition per 100 g (28 December 2026)

The app itself, with pretend food. Per 100 g is the standard now; one person is the second choice, and says so when it cannot be right. The dish is the Pickert that Cédric named.

![Phone](24-nutrition-per-100-g/phone.png)
![Laptop](24-nutrition-per-100-g/laptop.png)

## 25. Three bars and the sliding tab (28 December 2026)

The app itself, with pretend food. The amount of a food as three bars, now with a medium. The third picture is halfway on the way from Kitchen to Learn, in slow motion: the lit pill slides along.

![Phone](25-bars-and-the-sliding-tab/phone.png)
![Laptop](25-bars-and-the-sliding-tab/laptop.png)

## 26. Cooking one step at a time (28 December 2026)

The app itself, with a pretend kitchen: the first part of mock-up 23 that is built. From left to right on the phone: the button on the recipe page, the first step, the step where the heat is, the longest step of all our recipes, and the end.

![Phone](26-cook-step-by-step/phone.png)
![Laptop](26-cook-step-by-step/laptop.png)

## 27. The recipe page in parts (28 December 2026)

The app itself, with a pretend kitchen: the second part of mock-up 23. The facts in one line, what you still need first, and on a phone three parts. On a laptop everything stays in sight, side by side.

![Phone](27-the-recipe-page-in-parts/phone.png)
![Laptop](27-the-recipe-page-in-parts/laptop.png)

## 28. The filter with four parts (28 December 2026)

The app itself, with a pretend kitchen: the last part of mock-up 23. Quick picks on Cook, four parts on top, what is on above them, the number of dishes behind every choice, and nutrition per 100 g with only the sliders you add.

![Phone](28-the-filter-with-four-parts/phone.png)
![Laptop](28-the-filter-with-four-parts/laptop.png)

## 29. Pictures to judge (31 December 2026)

The app itself, with a made-up round of pictures that are in the app already. From left to right: the link on Me, one picture, "paint again" with the proposal filled in, the next picture with Undo, all pictures, and the question before the rest of a group is kept.

![Phone](29-pictures-to-judge/phone.png)

## 30. A photo of your groceries, and a search that forgives (31 December 2026)

Two mock-ups for [wave 4](https://github.com/cecedabro/sous-chef/pull/66), nothing is built: [clickable](30-photo-and-search/index.html). The groceries, the receipt and **all numbers of days are pretend**; the dishes and how many there are come from the app. **Photo:** a camera next to Add. Every food gets its own card, "human in the loop" (Cédric, 31 December, decision 119). First the ones that need you: raw meat and fish (tap the date on the pack), a doubt, a line that is not known. Yes is always in the same place and the next card comes at once: 23 foods are 23 taps when nothing is wrong. You can step back, or stop and go on later. The first version had one yes for all the sure ones; that page is gone. **Search:** what it made of your words stands right below the box, with a way back; a page without results always offers a way on; an unknown word after "without" stops the search.

![Photo, the start and the cards](30-photo-and-search/photo-1.png)
![Photo, a doubt, not known, look-alikes, the list, the PC is off, not readable](30-photo-and-search/photo-2.png)
![Search](30-photo-and-search/search.png)
