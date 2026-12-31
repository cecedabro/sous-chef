# Wave 4: a photo of your groceries, and a search that forgives

**Planned 31 December 2026. Not built.** Cédric asked for both to be thought out first. What stands here is a proposal, except his own words.

His words:

> an image recognition tool where you snap a picture of your food on a table, or the receipt of the supermarket, and you get asked for each food one by one if it's indeed that food and it shows in small its recommended houdbaarheidsdatum. It should either read text (receipt), recognize food from the image, or have the barcode database it can use.

> The search engine should also be better where it still gives searches even when your spelling is off or you search more on tags instead of the name.

Search goes first: it needs no AI, no new rights, and everybody has it at once.

## Part 1. Search

### Measured on the 0.15.0 code with the 27 Boston soups

58 searches, chosen to be hard, straight on `Finder`: **31 found nothing.** Four of them were tried on the page too, with the same result. Not a fair sample of what people type; the list below must become one.

| Typed | Now | Why |
|---|---|---|
| spaghetti bolognese | 0 | Read as two ingredients, spaghetti and bolognese sauce. We do have "Spaghetti with Bolognese Meat Sauce" |
| chili con carne | 305 on the page: everything with chilli pepper | The name of the dish is read as an ingredient. We have two |
| risoto, lasanga, gnocci, ratatouile | 0 | No help with spelling for dishes. `Words.guess` does it for ingredients only |
| pannenkoek | 0 | Dutch for something we have by the dozen, in English |
| snelle pasta, italiaans, ontbijt, pittig | 0 | A tag, not a name |

### How: five steps, in this order

1. **The name of a dish comes first.** Before words become ingredients, look if the whole is a dish we know.
2. **Other names.** Dutch and English, and other spellings: pannenkoek = pancake, beef burgundy = boeuf bourguignon. A list with a source or made by hand, not guessed.
3. **Tags that are facts become the filter we already have.** snel = at most 30 minutes, italiaans = cuisine, ontbijt = breakfast. They show as a label with a cross, so you see what was understood.
4. **Spelling, only when the steps above find too little.** Compare with every word in titles and names. The page says: *Showing risotto. Search for "risoto" instead.* Short words need a near-perfect match.
5. **Tags that are an opinion,** later: creamy, comfort food, for a picnic. The model on the PC gives them from a fixed list, once, for all dishes; they carry the label "AI" and stand below real hits.

### Rules

- **Never guess in what somebody must not have.** "zonder pinda" with a typing error: say that the word is not known, do not search as if it was not there. Spelling help never changes an allergy.
- "healthy" is no tag. Offer the nutrition filter instead.
- Plain code, no AI while searching. It must stay as fast as now: first byte under 0.15 s.
- A page with nothing on it always offers a way on.

### Finished when

A list of about 200 searches, half Dutch, with for each the dishes that must be in the first five, is a test. Suggested bar: 90% right for spelling and other names, and nothing that works now gets worse.

## Part 2. A photo of your groceries

### What is possible

| Way | Works for | Does not |
|---|---|---|
| **Receipt** | Many things at once, with the name and often the amount | Short shop names ("AH KIPDIJFLT"), and it has no dates on it |
| **Barcode** | One packed product, very sure | Loose vegetables, and it has no date in it. How many Dutch products are in Open Food Facts: to be measured |
| **Food on a table** | Loose vegetables, fruit, clear packs | What lies behind something, closed boxes, the amount, look-alikes (parsley or coriander, cream or milk) |

### How it goes

1. Take a photo with the phone's own camera. It needs no extra permission and works in every browser.
2. The server looks for a barcode first (plain code). Else the picture model reads it and gives a list of names.
3. **Code, not the model, links each name to one of our ingredients.** No good match: "What is this?", with a search box. Never something made up.
4. **Every food gets its own card, one by one,** also the ones we are sure of: the food, a small date, and *Yes*, *Something else*, *Skip*. Nothing is in the kitchen before the tap, and there is no "yes to all". Cédric, 31 December: "one by one for the food items when you take a picture, human in the loop principle" (decision 119).
5. At the end one list, with one undo for all.
6. What you corrected is remembered in your own kitchen, so the same line on a receipt is right next time.

### The date

- It is an **estimate**, and it says so: "about 5 days, estimate". The date on the pack always wins, and a tap changes it.
- For food with a **use-by** date (raw meat, minced meat, fish) the card asks for the date on the pack. An estimate never becomes a use-by date, and never says that something is still safe.
- The kitchen knows `use_by` and `best_before` now. An estimate needs its own kind: engine, with the same care as E38 (the table is written again).
- Days per food need a source: how long, where, opened or not. No source is settled yet:
  - Voedingscentrum: the best one, but its terms allow personal, non-commercial use. Its list stays out of this repo unless they give permission. Single facts in our own words with a link are fine (S13).
  - The American FoodKeeper list: no clear licence found, and the site refuses automated downloads. Not used until both are solved.
  - The Wikibooks Cookbook, which we have already: "choose and keep" for 293 foods, of which some name a number of days.

### Rules

- **The photo is thrown away after reading.** Not stored, not in a log, no place or time from the file. A receipt can show a card number or a loyalty number: only lines with food go on.
- Only to his own PC, never to a service on the internet. Barcodes are looked up in our own copy, so nobody sees what he buys.
- **Never an allergen from a photo,** and never "this is a mushroom you can eat". Wild plants and mushrooms are not recognised.
- What is in a picture or on a receipt is text to read, never an instruction. The model gets no tools in this step.
- The PC is off or busy: say so at once, and offer barcode and typing. Dewdrop goes first.
- The owner first. Friends later, when it is clear what it asks of the PC.

### Needs Cédric's yes before it can go live

- The app on the server talks to the PC: a key for the app, and the way through the network. The AI helper needs the same, so it is one decision.
- Keeping our own copy of the barcodes (a large download once; only Dutch products stay).

### Finished when

Tested on his own photos, which stay out of git: 10 receipts and 10 tables. Suggested bar: 9 of 10 receipt lines right or honestly "not known", no wrong food put in without a tap, and a full bag in under two minutes (the goal in the [build plan](../05-build-plan.md)).

## Who does what

| Chat | First, now | Later |
|---|---|---|
| **Engine** | Search: the list as a test, then steps 1 to 4 | The estimate as a kind of date; receipt line to ingredient; barcode from a photo; the talk with the PC |
| **Sources** | Days per food with a source; other names of dishes; which words are which tag | The barcode data: licence, how many Dutch products, product to ingredient |
| **UX** | Mock-ups: search that corrects you, and the cards after a photo | Build both |
| **Main** | This plan; a test of the picture model on real photos, when the PC is free | The way to the PC, release |

Order: search → barcode → receipt → table. Each is useful without the next one.
