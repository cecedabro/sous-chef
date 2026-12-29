# Wave 3: started 28 December 2026

**Closed: live since 0.11.0.** Kept because it says why things are the way they are.

Cédric asked for [these eight points](../feedback/2026-12-28-learn-nutrition-smooth.md) and said the chats may build them. The numbers below are his points. Read them in his words first.

## Measured before we start (0.8.1, on the server, from the Mac at home)

- **Nutrition: 760 of 4,267 recipes have numbers.** 2,641 do not say for how many people they are, and about 870 have a food or a weight that we do not know.
- **First byte:** Kitchen 0.6 s, Cook 0.45 s, Learn 0.14 s, Week 0.03 s. Each tab is a new page, so that wait is what he sees.

## Engine: three pull requests, in this order

Before you build: write name, input and an example answer of every new function in `engine.md` and send them to UX, as in wave 2.

1. **Fast answers (4) and what UX waits for (6, 7).** Kitchen and Cook under 0.15 s to the first byte on the server, with the same answer as before; measure what takes the time first. A test that fails when it gets slow again, but not one that depends on a busy computer. Storage in the kitchen database, not in the browser, so phone and laptop show the same:
   - saved recipes: save, take off, list, newest first
   - how far you were: the ticked steps, for how many people, when. Saved at each tap, "started" and "finished" apart; an old one goes quiet by itself. The database he uses now must keep working: test with one from 0.8.1
2. **Nutrition in the recipes (2, 3).**
   - The breakdown: for one recipe and one nutrient, each ingredient with its grams, its amount, its share of the total, the table the number comes from, and the foods without a number, by name. The parts add up to the total: test it on all recipes with numbers
   - More recipes with numbers. A recipe that does not say for how many people gets the numbers **of the whole dish**: that is no guess. Per person only when the recipe says it, or as an estimate with the word "estimate" and why (sources 2). A total with a food missing is "at least", as in E15. Never a made-up number
   - **The way it is cooked counts, roughly (8).** A script reads the method from the steps (`recipe_method` is there already) and per food, where the steps say it: boiled, fried, baked, stewed, raw. Then the share of each vitamin and mineral that stays, from an official table (sources 3). Boiled and the water thrown away is not the same as a soup or a stew, where it stays in the pan. Oil to fry in: say what we count. No method found: count it raw and say so. Never correct twice: a value that was measured in cooked food is already after cooking
   - **Always the lineage and a disclaimer (8):** for each number the amount, the weight and where it comes from, the table of the food, the method and its factor. One short line on the page: an estimate from the ingredients, not measured, not medical advice
   - Then the 870 others: the foods and weights that stop most recipes first. Say how many recipes became complete, before and after
3. **Search in the ingredients (1).** Filter and sort all ingredients: on any nutrient per 100 g (at least, at most, the most first), group, in season, at home, diet, allergens, nutrition known or not. Raw or cooked must be clear, and dried herbs must not win "most iron" without a word about how little you eat of them: a choice between "per 100 g" and "per normal portion", when sources has the portion. Not known is said, never hidden

After that the rest of wave 2: which pasta (3 there), reasons as rows, D10 to D12 as far as they are not done here.

## UX: three pull requests, in this order

1. **Smooth and back (4, 5).** Needs nobody, so begin now.
   - From page to page and tab to tab without a white flash or a jump: the bar stays still, the page changes softly, the place where you were is kept when you go back. It must stay plain links that work without the script, and follow "reduce motion". Fast before pretty: no movement longer than about 250 ms, nothing that waits for a movement
   - One back button, at the same place on every page that is not a main page. It goes to where you came from, with your filter and place kept; opened from a link, to the main page above it. The browser's own back does the same
   - Try it on a phone size and with a slow connection. Say in the hand-over what you measured before and after
2. **The recipe page (2, 3, 6, 7).** After engine's first and second. Macros first, then vitamins and minerals, all of them behind one tap. Tap a value: which ingredient gives how much, as bars with the number; tap the ingredient: its page; back brings you to the same place. Save button, a list of saved recipes in Cook, and on Cook or Kitchen one quiet line "go on with …, step 4 of 9". This goes together with what was left of wave 2 for this page (11, 12, 13 there)
3. **The filter in Learn (1).** After engine's third. The same cabinet and the same ways as in Cook, so there is nothing new to learn; only the choices are different. It starts with what he named: the most iron per 100 g in two taps. The nutrients pages link to it. Learn itself (round 14) waits for his yes; this filter must fit both the old and the new Learn

## Sources: three pull requests

1. **What stops the numbers (2):** values for ingredients that have none and are in most recipes, and weights for the lines that stop most recipes. Ask engine for that list. Same rules as S10
2. **Portions, from official Dutch or European sources:** a normal portion per kind of food (for the filter in Learn), and per kind of dish (soup, main dish, sauce), so engine can say "estimate: 4 people" with a reason. Our own copy and a card for each source. When the page a recipe comes from does say for how many people, that goes before any estimate

3. **What stays after cooking (8), do this one first after the portions:** how much of each vitamin and mineral is left per way of cooking and kind of food, and how much weight food gains or loses. Official or scientific tables, Europe first, with a card and our own copy where the licence allows. Say where there is no factor

## For all three

- Start from the newest `main`, a new branch per pull request, no merging, nothing live. Hand over as usual.
- Stop at 85% of the 5-hour limit and go on after it resets. No paid extra usage.
- What he likes stays: the cards on Cook, the odd idea, "one thing you'll learn", the safety part, the filter.

## Main

Checks and merges together, asks Cédric before it goes live. Meanwhile: the pictures.
