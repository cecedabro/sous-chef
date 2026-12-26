# Clickable mock-up (step 0)

Open `index.html` in a browser. It shows the salmon evening from the [use case](../docs/use-case.md): a drawn kitchen (fridge, cupboard, freezer), add groceries, find a dish, recipe page, cook mode.

Version 3, 26 December: the same app in five art styles (flat, storybook, clay, paper, retro print). It opens on a page that compares them; the bar at the bottom switches style on every page. Version 1 (`bc05923`) and version 2 (`30c65b6`) are in the git history.

The items are drawn once. A style is a colour change (`tint`) plus lines, light and texture (CSS and SVG filters).

- **Only a drawing of the app.** The pantry is a made-up sample, five recipes are built in, nothing is saved, no AI is running.
- The recipe called "AI idea" was written by Claude by hand to show how lineage looks. The local model has not made anything yet.
- Four recipes are real, from the Wikibooks Cookbook (CC BY-SA 4.0). Shortened steps are labelled "Adapted". Quotes were checked by script against `catalogue/`.
- Dates come from one storage table for salmon, chicken and mince. All other dates are rough guesses and say so.
- This code is for looking at, not the start of the real app.
