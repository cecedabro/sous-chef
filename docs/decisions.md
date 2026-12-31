# Decisions

What is decided, by whom, and why. Newest at the bottom. A changed decision gets a **new** row that names the old one; rows are not rewritten.
**Agreed** = Cédric said yes. **Proposed** = in the plan, he has seen it and did not object, but did not confirm it separately.

| # | Date | Decision | Why | Status |
|---|---|---|---|---|
| 1 | 2026-12-25 | The repo is public. Personal data (allergies, pantry, goals, imported recipes) never goes in it | He asked for public | Agreed |
| 2 | 2026-12-25 | Use real source texts, do not let an AI write the knowledge | His words: "pull real and relevant docs" | Agreed |
| 3 | 2026-12-26 | Our own app, not an extension of Mealie | One ingredient list through everything | Agreed |
| 4 | 2026-12-26 | The AI is a helper inside a normal app, tight between tools and code, creative when asked | Realistic, checkable results | Agreed |
| 5 | 2026-12-26 | Pantry stays simple: no grams asked | Too much work means it is not kept up | Agreed; refined by 10 |
| 6 | 2026-12-26 | Web app and data model first; fridge screen parked | Focus | Agreed |
| 7 | 2026-12-26 | Barcode scanning comes later | Only speeds up what must already work | Agreed |
| 8 | 2026-12-26 | Start with a clickable mock-up of pantry, salmon search and recipe page | Changing a drawing is cheap | Agreed |
| 9 | 2026-12-26 | Order: mock-up, foundation, one evening without AI, links and builder, AI, goals, internet and books, scanning | See build plan, section 8 | Proposed |
| 10 | 2026-12-26 | Rough amounts as *full, half, little, gone*, with "about 300 g" if the pack size is known | He wants rough amounts; nobody wants to weigh | Proposed |
| 11 | 2026-12-26 | Dates: the pack wins; otherwise the short estimate. *Use by* (safety) and *best before* (quality) look different | Raw chicken keeps about 2 days, not 5 | Proposed |
| 12 | 2026-12-26 | Nothing is shown as fact unless code checked its source. The rest is labelled "AI idea, not tested" | The only honest form of "nothing hallucinated" | Proposed |
| 13 | 2026-12-26 | Times, temperatures and safety never come from the AI alone | Mistakes there make people ill | Proposed |
| 14 | 2026-12-26 | Calories and macros per day, vitamins and minerals per week | One day says little about iron | Proposed |
| 15 | 2026-12-26 | Never show an AI picture as if it were the dish | It would be a made-up fact | Proposed |
| 16 | 2026-12-26 | App in English, ingredient names in English and Dutch | Most sources are English | Proposed |
| 17 | 2026-12-26 | Laptop first. Homelab and phone access only after Cédric's separate yes | House rule | Agreed (standing rule) |
| 18 | 2026-12-26 | The recipe page keeps one big picture as its focus | He liked that page a lot | Agreed |
| 19 | 2026-12-26 | The pantry is a drawn fridge, cupboard and freezer. The items sit inside and can be clicked. A switch shows a plain list | The first version was cluttered, with too many small items | Agreed: his idea, and he found the drawn version "way better" |
| 20 | 2026-12-26 | Warm off-white background, and another font than the first version | His taste | Agreed; the font now used (Plus Jakarta Sans) is Proposed |
| 21 | 2026-12-26 | Works equally well on phone and laptop. Phone shows one place at a time | He uses both | Agreed; the phone form is Proposed |
| 22 | 2026-12-26 | No "Why?" button. A small arrow opens the explanation, and it leads to a real source | "Why?" was too aggressive | Agreed |
| 23 | 2026-12-26 | Anything from the AI gets a small label "AI" | Clear, but quiet | Agreed |
| 24 | 2026-12-26 | One art style everywhere: flat drawn shapes, soft shadow, light from the left, no outlines | Fits the recipe pictures he liked, and one style can be repeated for hundreds of items | One style everywhere: Proposed. Which style: open, see 27 |
| 25 | 2026-12-26 | The drawing shows the rough amount: fuller jar, more onions | Less text needed | Proposed |
| 26 | 2026-12-26 | Later, maybe: AI makes the picture for AI recipes, in our art style and with the "AI" label. Refines 15 | His idea, "later" | Idea, not planned |
| 27 | 2026-12-26 | Choose from five art styles before drawing the full item list: flat, storybook, clay, paper, retro print | He asked to compare first. I recommended storybook; he still likes flat best | Replaced by 30 |
| 28 | 2026-12-26 | Keep the drawing of an item apart from its style: one set of drawings, the style adds colours, lines and texture | A later change of style does not mean drawing everything again | Proposed; works in the mock-up for all sample items |
| 29 | 2026-12-26 | Every mock-up round is kept as HTML and pictures, in the repo and in his Downloads folder | He wants the artistic journey logged | Agreed |
| 30 | 2026-12-26 | Art style: Dutch old master, Japanese woodblock print, or realistic small versions of each item. A switch in the app can offer more than one | His favourites after seeing real examples. He is setting up image generation on his own PC to make the pictures | Agreed as shortlist, final choice open |
| 31 | 2026-12-26 | Recipes from his paid memberships are imported for his own use only. They live in `private/`, which git ignores | He pays for them and wants to cook them with less effort. The rights stay with the maker | Agreed |
| 32 | 2026-12-26 | The engine (ingredients, methods, rules, recipes) is designed and built before tools, screens and AI | His words: "that logical framework should first be built" | Agreed |
| 33 | 2026-12-26 | Six building blocks: Ingredient, Method, Fact, Rule, Link, Recipe. See [06](06-engine.md) | Small enough to understand, each with one job | Agreed in outline ("it looks solid") |
| 34 | 2026-12-26 | Knowledge lives in readable text files with a source per fact; the database is built from them. Onion is data, not a class | Can be checked and corrected without programming | Agreed in outline ("it looks solid") |
| 35 | 2026-12-26 | Temperature limits belong to family, method and goal; "goes with" is a link with its evidence, not a property | An onion has no single maximum temperature, and mixed scores are a black box | Agreed in outline ("it looks solid") |
| 36 | 2026-12-26 | Build the salmon evening first, then one very different dish (advice: bread), then all ingredients | Shows early whether the model holds | Proposed |
| 37 | 2026-12-26 | A step also knows amount (original words plus estimated grams), state (raw, dried, tinned, sliced) and goal (soft, brown, crisp) | Without them safety, heat and bread cannot be right | Agreed |
| 38 | 2026-12-26 | Taste: panel scores as facts, "goes with" per kind of proof, balance as advice. No total tastiness score | Real recipes predict more than shared molecules; taste stays personal | Proposed |
| 39 | 2026-12-26 | Use the Dutch taste database (Wageningen, CC BY-SA 4.0) | 627 foods scored by a trained panel, linked to NEVO | Agreed, in the repo |
| 40 | 2026-12-26 | Every dataset gets its own folder with the untouched original, a card with its limits, and a separate link table | His words: "structure the repo in such a way that it fits these type of databases" | Agreed |
| 41 | 2026-12-26 | The app gets an encyclopedia tab: ingredients, methods, combinations, cuisines and the science, built from the data with lineage | His idea | Agreed, design in [07](07-sandbox.md) |
| 42 | 2026-12-26 | A tool analyses a recipe with labels and percentages, for fun and insight, not as a rating | His idea | Agreed, first version built |
| 43 | 2026-12-26 | The AI may play with the whole sandbox, from safe to crazy, and gives personal nudges | His idea | Agreed, design in [07](07-sandbox.md) |
| 44 | 2026-12-26 | No calculated "how salty is this dish" number | Tested: bread with honey is 65 sweet, the calculation says 24 | Proposed |
| 45 | 2026-12-26 | In a nudge the engine decides what is true, the AI only words it. Historical dishes need a real source, or say "inspired by" | Otherwise it becomes nice-sounding nonsense | Proposed |
| 46 | 2026-12-26 | Safety gets its own folder, [safety/](../safety/README.md), with official sources only: Dutch first, then EU. No USDA | His words: "use real confirmed sources, I prefer dutch and european regulatory things" | Agreed |
| 47 | 2026-12-26 | No more work on scores and percentages for recipes. What exists of 42 stays | His words: "we dont need to nerd out on random scores" | Agreed, narrows 42 |
| 48 | 2026-12-26 | The encyclopedia of spice combinations and flavour mixes comes first, to learn from and for the AI | His wish | Agreed, first version built |
| 49 | 2026-12-26 | Every ingredient has a nutrient profile in the data model. No match = "not known" | His wish | Agreed. 1,187 of 1,726 filled, see 53 |
| 50 | 2026-12-26 | Wild herbs and weeds ("onkruid") are part of the ingredient list | His wish | Agreed, 63 plants |
| 51 | 2026-12-26 | The app never tells you a wild plant is the right one, and never suggests comfrey, borage, cow parsley or hogweed | Mistakes can kill; NVIC and BfR warn for it | Proposed |
| 52 | 2026-12-26 | A big ingredient list, linked to real sources: nutrition, weight, what it is, allergens | His wish | Agreed, built: 1,726 ingredients |
| 53 | 2026-12-26 | Nutrition comes from the French table, else the Norwegian, else the British. One profile = one table, never mixed | Tables count some nutrients in different ways; mixed numbers would look exact and be wrong | Proposed |
| 54 | 2026-12-26 | Volunteers (Open Food Facts, Wikidata) may add a warning, never take one away or call something free from | A label or a person decides, not a wiki | Proposed |
| 55 | 2026-12-26 | Food item pictures are made with his own image generation, which is ready. Old master style first | He named this style; it was on his shortlist | Prompts ready in [art/](../art/food-pictures.md), pictures not made yet |
| 56 | 2026-12-26 | Build a first version of all five points: test pictures, encyclopedia pages, stock, AI helper, bread with nudges and nutrients | "You can do all five points" | Agreed |
| 57 | 2026-12-26 | The app opens on one computer only and refuses other websites. Phone or hosting is a separate decision (made in 60) | It holds personal data and has no login | Proposed |
| 58 | 2026-12-26 | The week in nutrients uses the EU label amounts, counts only logged meals, and advises from five meals | One official number for everybody; with fewer meals it is a guess | Proposed |
| 59 | 2026-12-26 | A weight comes from the recipe or the Norwegian table, otherwise it is unknown | A guessed weight makes a wrong nutrition look exact | Proposed |
| 60 | 2026-12-27 | The app runs on his home server, on the home network only, without a login | "Deploy the app on the homelab on the local network only" | Agreed, also without a login: "it doesn't need a login now". Again on 2026-12-27: "I don't think a login is needed for now I mainly want to get the code deployed so it's ready for feedback" |
| 61 | 2026-12-27 | The data can be updated by script, without AI: `python3 -m pipeline update` | "I want it to all run from code and scripts" | Agreed, built |
| 62 | 2026-12-27 | Nutrition order is now France, Norway, Britain, Switzerland, Sweden, and America last. Links by name are made by script, with a check on the numbers | More ingredients filled; his wish for Europe first stays | Proposed, replaces 53 |
| 63 | 2026-12-27 | Every claim has a line with its source, record and how it was linked (view `claim`), shown on every ingredient page | "traceable with lineage in claims" | Agreed, built |
| 64 | 2026-12-27 | Three looks for the pictures: drawing (standard), Dutch master, and old print | Drawing and Dutch master are his wish; old print is my choice, close to the woodblock print and realistic styles he liked | First two agreed, third proposed |
| 65 | 2026-12-27 | The week is compared with the advice of the Dutch Health Council in grams of food, not only with nutrients | Food groups are what the advice is about, and easier to act on | Proposed |
| 66 | 2026-12-27 | Footprint numbers are shown but never ranked or compared | RIVM asks this for its own numbers | Proposed |
| 67 | 2026-12-27 | A shopping list, filled from a recipe or from what is low | The missing step between "what can I cook" and cooking | Proposed |
| 68 | 2026-12-27 | Fresh AI readers review the app, the data and the code; what we do with each point is written in [reviews/](reviews/) | Cédric asked for rounds of feedback, and for a judgement on each point | Agreed |
| 69 | 2026-12-27 | "Plan this dish": a few dishes, one shopping list with the amount for each dish | The biggest thing the home cook missed | Proposed |
| 70 | 2026-12-27 | An allergen counts when it is in any choice of a line, "often in it", or in the title | Leaving out a dish too many is better than one too few | Proposed |
| 71 | 2026-12-27 | Lists of what must not be linked (`never-*.csv`), each with a reason | A script that runs again must not bring back a mistake that somebody corrected | Proposed |
| 72 | 2026-12-27 | Three more sources: the German food table, the season calendar of the EU, the plant list of EFSA | More ingredients with their own numbers, all from Europe, all free to use | Proposed |
| 73 | 2026-12-27 | Dry, cooked and tinned are counted apart | A tin of chickpeas was counted as dry chickpeas: three times too much | Proposed |
| 74 | 2026-12-27 | With "pregnant or vulnerable" on, the app never proposes liver, tuna, mackerel or alcohol, and says why on their page | Advice of the Voedingscentrum | Proposed |
| 75 | 2026-12-27 | One safety source from outside Europe: cassava and bamboo shoots, from Australia and New Zealand | We found no Dutch or European advice for cooks, and saying nothing is worse. Its card says so | Proposed |
| 76 | 2026-12-27 | "Tonight, and one thing you'll learn": three dinners from home, each with a reason, and one small lesson with a source at the step where it matters. What you cooked with stays in "What I learned" | This is what no recipe site has: the knowledge base comes to the stove | Proposed |
| 77 | 2026-12-27 | Every file that people edit is checked before a build; all mistakes in one list | A correction that is silently ignored looks like success | Proposed |
| 78 | 2026-12-27 | Oil to fry in does not count in the nutrition, and the page says so | Most stays in the pan; we do not know how much | Proposed |
| 79 | 2026-12-27 | Tonight only proposes dishes whose main thing (meat, fish, beans, else a vegetable) is at home, with at most four things to buy and two hours of work | "You have the salt and the pepper" is no reason to propose a steak | Proposed |
| 80 | 2026-12-27 | No total for a dish when we do not know the weight of something heavy in it | 17 kcal for a curry is worse than no number | Proposed |
| 81 | 2026-12-27 | A profile with calories goes before one without; a cup or spoon may be weighed with the closest food, a piece may not | Half an answer hid a whole one | Proposed |
| 82 | 2026-12-27 | The Dutch cookbook of Wikibooks is in: 568 recipes, kept in Dutch, never translated. For allergies the app also looks inside Dutch words ("roomboter" has milk), too strict on purpose | Hardly any Dutch dish was in the app; a translation would be a text that nobody wrote | Proposed |
| 83 | 2026-12-27 | No made-up pictures of wild plants, sorrel and bilberry; they keep the small drawing. All other pictures are looked at one by one | The model painted a wrong plant as wild garlic, and somebody could pick by the picture | Proposed |
| 84 | 2026-12-27 | No number of people in a recipe? Then we guess: 150 g of meat or fish each, and the page says it is our guess | Most recipes do not say it, and a dish without portions has no nutrition per person. 150 g is a normal raw portion, not a health advice | Proposed |
| 85 | 2026-12-27 | "Three others" and "never show me this one" under the dinners; no star ratings | He said scores on recipes can wait. This is enough to never see the same three twice | Proposed |
| 86 | 2026-12-27 | Leftovers stay on the first page for two days, and eating them logs the same food | Voedingscentrum: two days in the fridge. Throwing away less is one of his goals | Proposed |
| 87 | 2026-12-27 | Words count as a second net for allergies and diets: title, ingredients and steps. Too many hits on purpose | In 12 Dutch recipes the egg, mustard or butter was only named in a step | Proposed |
| 88 | 2026-12-27 | Minced meat never gets the temperature of a pink steak, whatever it is minced from | Mincing brings the outside in. The exception of the Voedingscentrum is for one whole piece | Proposed |
| 89 | 2026-12-27 | An update counts what our own reader gets out of a new file, not how many lines it has | A file with other column names looked fine and took away 237 confirmed allergens | Proposed |
| 90 | 2026-12-27 | Every claim names its record, also when it comes from a parent: "mollusc > cockles" | Otherwise you cannot look it up | Proposed |
| 91 | 2026-12-27 | "Goes with" is ordered by how strong the proof is (log-likelihood ratio, [Dunning 1993](https://aclanthology.org/J93-1003/)), not by how many times more than by chance | Three recipes by accident beat sixty that mean it: cinnamon went with everclear before cloves | Proposed |
| 92 | 2026-12-27 | A number of people that we guessed never changes the amounts, and we do not guess for food with shell or bones | It made a recipe for 2 kg of mussels into 300 g, silently | Proposed |
| 93 | 2026-12-27 | No total of nutrients when less than half of the lines has a weight, or when flour, sugar or butter with an amount is not in it; no salt when it is more than 10 g for one person | A wrong number is worse than no number | Proposed |
| 94 | 2026-12-27 | Buy more of something you still have, and the date of the old pack stays until you say it is gone or give a new date | The old pack is the one that makes you ill | Proposed |
| 95 | 2026-12-27 | We leave out the water of the Norwegian table, and what grows in the pan is worked out inside one table | It is exactly 100 minus the rest in 9 of 10 foods, also in salt: worked out, not measured. Mixing it with others gave lentils that grow too little | Proposed |
| 96 | 2026-12-27 | "Without" in the search leaves out every recipe that names it anywhere, also as a choice, and says what it could not leave out | Somebody may search like that around an allergy | Proposed |
| 97 | 2026-12-27 | 128 cuisines have a page. For most we have few recipes, so we count what their article names often and the others seldom, and say that | He wants to be nudged to new cuisines. An article is no statistic about what people eat | Proposed |
| 98 | 2026-12-27 | "What is left after peeling" is the difference between two foods in one British table, and names both | Measured by one maker in one way. No pair in the table = we say nothing | Proposed |
| 99 | 2026-12-27 | A can without a size weighs what our other recipes write for that can: the middle of three, or two that agree | A third of the dinners had no total because of it. It comes from recipes and says so | Proposed |
| 100 | 2026-12-27 | A link that the AI made is called "chosen by AI, not checked by a person". `python3 -m pipeline review` asks a person, and only that changes the label | "By hand" sounded as if somebody had looked | Proposed |
| 101 | 2026-12-27 | Dinners alone get no judgement about fruit, whole grain and nuts | Those are eaten at breakfast and lunch, and we would nag every week | Proposed |
| 102 | 2026-12-27 | "Zonder vlees" leaves out all meat and what is made from it, also when a word in the steps names it. Fish stays | That is what people mean. Vegetarian is a stricter filter | Proposed |
| 103 | 2026-12-27 | A number in one food table that is more than 3 times the middle of two or more others is left out, and the rest of that profile stays | One profile comes from one table and is never mixed. Not known is better than potato as a source of selenium | Proposed |
| 104 | 2026-12-27 | Rather an allergen too many: a product that often has it gets "may contain", also when some brands do not | Strictest rule wins. It costs a few dishes in the search | Proposed |
| 105 | 2026-12-27 | Meat with bone counts without the bone, by the British table, unless the line says boneless | Whole chicken gave half as much protein again | Proposed |
| 106 | 2026-12-27 | Dutch master is the only look of the app; the other picture styles go | Cédric: "The old masters look will just be the look period" | Agreed |
| 107 | 2026-12-27 | The work is split over chats: UX and UI, engine and data model, sources and lineage, and a main chat that plans, checks and releases. Each has its own files, see [areas](areas/README.md) | Cédric: "experts" on the different aspects | Agreed |
| 108 | 2026-12-27 | One stylesheet with all settings on top, and a page with every element that follows by itself; a test guards both | Cédric asked for both | Agreed |
| 109 | 2026-12-27 | Only the main chat makes pictures; UX asks for them in words | One computer makes them, one list at a time. Cédric leaves open that UX may do it too | Proposed |
| 110 | 2026-12-27 | First the data behind the filter, then the filter itself. The [shared list](areas/filter-data.md) says what is needed, who makes it and what is ready | Cédric | Agreed |
| 111 | 2026-12-27 | We keep our own copy of every source. In git only where the licence allows it, otherwise on his Mac with a fingerprint in git | Cédric wants references that stay true; the repo is public | Agreed |
| 112 | 2026-12-28 | Everybody has an own kitchen. Friends come in with an invite link of the owner, or look around as a guest. No strict system | Cédric: people must be able to keep their own preferences, "it's not as strict of course" | Agreed |
| 113 | 2026-12-28 | Nutrition of a dish is per 100 g and is called an estimate, not "for one person" | Cédric. A recipe for a crowd gave almost 2,000 kcal for one | Agreed |
| 114 | 2026-12-28 | Two old cookbooks are out of the catalogue; 12 are left | Cédric said yes | Agreed |
| 115 | 2026-12-28 | Pizza dough is our own recipe from the rules of Naples: flour, water, salt and yeast. It is shown first | Cédric | Agreed |
| 116 | 2026-12-28 | The new filter, the calmer recipe page and cooking one step at a time are built like mock-up 23 | Cédric: "put it all live and I trust your judgement" | Agreed |
| 117 | 2026-12-28 | A model may look for wrong ingredient pictures, but only makes a list. A person judges it, and only then a picture is painted again | Cédric: "Don't let the pc re-design the ingredients on its own" | Agreed |
| 118 | 2026-12-28 | One painter for all pictures: Z-Image Turbo | He looked at two painters without knowing which was which, and chose this one in five of six dishes; the sixth was a tie | Proposed |
| 119 | 2026-12-31 | After a photo of groceries or a receipt, the app asks about every food one by one. Nothing goes into the kitchen without a tap, and there is no "yes to all" | Cédric: "human in the loop principle" | Agreed |

## Still open

- How to show a very full fridge: group similar items, or let a shelf scroll.

- Ten dishes he loves, as links or names (for step 3).
- Which cookbooks, and in what form (for step 6).
- Accepting RIVM's conditions for the nutrition table NEVO: he must do that himself (for step 5).
- An app or website whose look he loves.
- A licence for our own code.
- Learn, Me and the page of an idea: mock-up 14 waits for his answer.
- Open to friends on the internet: after his test of Face ID and an invite link.

## Where we are

*31 December 2026, version 0.16.0. The steps are those of the [build plan](05-build-plan.md).*

| Part | State |
|---|---|
| Mock-ups | [30 rounds](../mockup/journey/README.md). The look is fixed: Dutch master |
| Foundation | 1,734 ingredients, linked to real sources ([the counts](data-report.md)). 88% of the recipe lines matched with confidence, goal 95% |
| Engine | Built: matching, amounts, taste, nutrition with what is lost by cooking, safety rules, tools, effort, unusual ideas, the [encyclopedia](../encyclopedia/README.md) |
| [The app](08-app.md) | Live at home: kitchen, cook with filters, recipe, cooking step by step, shopping, learn, week, accounts |
| Pictures | 1,613 ingredients, 25 dishes. Now: a better loop for the other dishes, and a check of all ingredient pictures |
| AI helper | Built and tested with a pretend AI. Not connected to a real one |
| Design | He is not happy with every page yet: a design round, one page at a time |
| Not started | Recipe builder, importing cookbooks, searching the internet, scanning barcodes, the fridge screen |
