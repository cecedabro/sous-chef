# What is in the data

*Made by `python3 -m pipeline report`. Do not edit.*

## How far are we

| What | How many | Of all |
|---|---|---|
| ingredients | 1,727 |  |
| with a nutrition profile of their own | 1,183 | 69% |
| with a weight for a piece or a spoon | 525 | 30% |
| with a number in Wikidata | 1,311 | 76% |
| with numbers in other databases | 770 | 45% |
| with a page in the open cookbook | 366 | 21% |
| with something that can replace it | 52 | 3% |
| with a footprint | 541 | 31% |
| with a measured taste | 134 | 8% |
| with vegan or vegetarian known | 1,054 | 61% |
| recipes | 3,699 |  |
| claims with a source | 12,024 |  |

Of the 32,194 ingredient lines in the recipes we understand 88% with confidence.

## Where the nutrition comes from

A profile always comes from one table. The first table that has the food wins; we never mix.

| Table | Foods | Links by hand | Links by name |
|---|---|---|---|
| Ciqual French food composition table 2025 | 3484 | 857 | 36 |
| McCance and Widdowson's Composition of Foods Integrated Dataset 2021 (CoFID) | 2887 | 649 | 42 |
| Norwegian Food Composition Table (Matvaretabellen) 2026 | 2121 | 517 | 26 |
| Swedish Food Composition Database (Livsmedelsdatabasen) | 2606 | 1 | 350 |
| Swiss Food Composition Database 7.1 | 1215 | 4 | 345 |
| USDA FoodData Central, SR Legacy 2018 | 7793 | 169 | 471 |

## Sources

| Source | Kind | Version | Our copy | Licence |
|---|---|---|---|---|
| Agribalyse 3.1, synthesis | calculated | 3.1 | 2026-12-27 | Licence Ouverte (Open Licence, Etalab) |
| Ciqual French food composition table 2025 | measured | 2025 | 2026-12-26 | Licence Ouverte (Open Licence, Etalab) |
| McCance and Widdowson's Composition of Foods Integrated Dataset 2021 (CoFID) | measured | 2021 | 2026-12-26 | Open Government Licence v3.0 |
| Taste, Fat and Texture Database (Smaak, Vet en Textuur), version 4 | measured | 4 | 2026-12-26 | CC BY-SA 4.0 |
| FlavorGraph | counted | 2019-11-20 | 2026-12-25 | Apache-2.0 |
| Norwegian Food Composition Table (Matvaretabellen) 2026 | measured | 2026 | 2026-12-26 | CC BY 4.0 |
| Open Food Facts, the ingredient taxonomy | written |  | 2026-12-26 | Open Database Licence (ODbL) 1.0 |
| Milieubelasting van voedingsmiddelen, database 3.0 (23 September 2024) | calculated | 2024-09-23 | 2026-12-27 | CC BY 4.0 |
| Swedish Food Composition Database (Livsmedelsdatabasen) | measured |  | 2026-12-27 | CC BY 4.0 |
| Swiss Food Composition Database 7.1 | measured | 7.1 | 2026-12-27 | Free to use, also commercially, when the source is named |
| USDA FoodData Central, SR Legacy 2018 | measured | 2018-04 | 2026-12-27 | CC0 1.0 (public domain) |
| Wikibooks Cookbook | written |  | 2026-12-25 | CC BY-SA 4.0 |
| Wikidata | written |  | 2026-12-27 | CC0 1.0 |
| Wikipedia articles on spice mixtures, flavour bases and wild plants | written |  | 2026-12-26 | CC BY-SA 4.0 |

## Wrong

Nothing.

## Still missing, most used first

**No nutrition:** seasoned-salt (58), dijon-mustard (50), barbecue-rub (43), ground-crayfish (41), food-coloring (28), rice-vinegar (26), plum-tomato (24), berbere (23), ginger-paste (18), italian-seasoning (18), lemon-pepper (18), garlic-paste (15), palm-sugar (15), pandan-leaf (15), rosewater (15), garlic-salt (14), ginger-garlic-paste (14), mixed-spice (13), shrimp-paste (13), star-anise (13), chipotle-powder (12), citric-acid (12), locust-bean (12), malt-vinegar (12), orange-blossom-water (12), almond-extract (11), banana-leaf (11), chipotle-in-adobo (11), potash (11), sambal (11).

**No weight:** water (1029), tomato-paste (138), beef (118), stock-cube (107), oregano (106), bacon (103), cheese (102), ground-beef (91), mixed-meat (86), chile-powder (82), white-wine (78), stock (72), fish (65), vegetable-stock (62), chile-flakes (60), seasoned-salt (58), shrimp (58), mixed-vegetables (57), mozzarella (56), chocolate-chips (52), pork (52), tomato-sauce (51), bean (50), chocolate (50), dijon-mustard (50), smoked-paprika (49), self-rising-flour (47), allspice (46), hard-boiled-egg (45), yeast (45).

**No wikidata number:** egg (734), brown-sugar (209), mixed-meat (86), dry-yeast (77), chile-flakes (60), red-chili-pepper (50), smoked-paprika (49), barbecue-rub (43), mixed-herbs (43), ground-crayfish (41), desiccated-coconut (35), lamb (29), hamburger-bun (23), zucchini (23), ginger-paste (18), tabasco (18), mixed-minced-meat (17), bacon-fat (14), ginger-garlic-paste (14), sliced-almond (14), corn-flour (13), chipotle-powder (12), hot-dog (12), locust-bean (12), squash (12), chipotle-in-adobo (11), stewing-beef (11), adobo-sauce (10), whipped-topping (10), yellow-bell-pepper (9).

## Numbers to look at

Foods whose own numbers do not add up. They come from the source like this; we do not change them.

| Ingredient | Food | Source | What |
|---|---|---|---|
| baking-powder | Leavening agents, baking powder, double-acting, sodium aluminum sulfate | usda-sr-legacy | 53 kcal, but the parts make 110 |
| carob-powder | Carob flour | usda-sr-legacy | 222 kcal, but the parts make 300 |
| chervil | Spices, chervil, dried | usda-sr-legacy | 237 kcal, but the parts make 302 |
| cocoa-powder | Cocoa, dry powder, unsweetened | usda-sr-legacy | 228 kcal, but the parts make 359 |
| oat-bran | Oat bran, raw | usda-sr-legacy | 246 kcal, but the parts make 367 |
| rose-hip | Rose Hips, wild (Northern Plains Indians) | usda-sr-legacy | 162 kcal, but the parts make 114 |
| rosemary | Rosemary, dried | norwegian-food-table | 110 g in 100 g |
| rosemary | Rosemary, dried | cofid | 118 g in 100 g |
| taco-seasoning | Seasoning mix, dry, taco, original | usda-sr-legacy | 322 kcal, but the parts make 223 |

## Links that were thrown away

The name fitted, but the numbers or a rule did not. Is one of these right after all? Put it in the link file by hand.

| Table | Food | Would be | Why not |
|---|---|---|---|
| ciqual | Mixed vegetables, frozen, raw | mixed-vegetables | fried, with fat and salt |
| ciqual | Cider, dry | cider | dry cider is not dried |
| ciqual | Liquid caramel | caramel | fat is 0, the others say about 22 |
| norwegian-food-table | Coriander, raw | coriander-seed | a raw spice is a fresh plant, not what is in the jar |
| norwegian-food-table | Chicken, thigh (leg without drumstick), with skin, raw | chicken-thigh | energy-kcal is 194, the others say about 116 |
| norwegian-food-table | Coriander, dried | coriander-seed | protein is 21.9, the others say about 12.4 |
| norwegian-food-table | Pepper sauce | hot-sauce | energy-kcal is 158, the others say about 12 |
| norwegian-food-table | Jam, without added sugar | jam | energy-kcal is 22, the others say about 235 |
| norwegian-food-table | Salad dressing, no fat | salad-dressing | energy-kcal is 61, the others say about 303 |
| cofid | Catfish, raw | catfish | in Britain this is wolffish |
| cofid | Peppermints | peppermint | sweets not a herb |
| cofid | Beef, fillet steak, raw, lean | beef-steak | energy-kcal is 140, the others say about 229 |
| cofid | Beef, fat, average, raw | beef-tallow | energy-kcal is 558, the others say about 884 |
| cofid | Pork, fat, average, raw | pork-back-fat | water is 33.6, the others say about 7.69 |
| swiss-food-table | Banana, dried | banana | water is 28, the others say about 3 |
| swiss-food-table | Black pudding | black-pudding | energy-kcal is 149, the others say about 277 |
| swiss-food-table | Hard caramels | caramel | water is 4.1, the others say about 34 |
| swiss-food-table | Chestnut, roasted | chestnut | water is 44.4, the others say about 68.2 |
| swiss-food-table | Chocolate sauce | chocolate-syrup | energy-kcal is 122, the others say about 308 |
| swiss-food-table | Ham, raw | ham | energy-kcal is 229, the others say about 113 |
| swiss-food-table | Hollandaise sauce | hollandaise | energy-kcal is 212, the others say about 717 |
| swiss-food-table | Lamb (sheep), cutlet, raw (Switzerland) | lamb-chop | energy-kcal is 179, the others say about 277 |
| swiss-food-table | Liver sausage | liver-pate | fat is 19.1, the others say about 35.9 |
| swiss-food-table | Margarine, 35 - 40 % fat | margarine | energy-kcal is 357, the others say about 898 |
| swiss-food-table | Chestnut puree (for vermicelli) | marron-glace | water is 41.3, the others say about 18.2 |
| swiss-food-table | Nut sticks | mixed-nuts | protein is 10.7, the others say about 23.8 |
| swiss-food-table | Seaweed, Nori, dried | nori | water is 6.5, the others say about 37 |
| swiss-food-table | Popcorn | popcorn | fat is 4.2, the others say about 23.5 |
| swiss-food-table | Pork, loin, raw | pork-loin | energy-kcal is 138, the others say about 238 |
| swiss-food-table | Mashed potatoes, instant, prepared (with water and butter) | potato-flakes | energy-kcal is 80, the others say about 320 |
| swiss-food-table | Lamb (sheep), racks, raw (Australia, New Zealand) | rack-of-lamb | energy-kcal is 156, the others say about 283 |
| swiss-food-table | Raw sausages (average) | sausage | energy-kcal is 443, the others say about 288 |
| swiss-food-table | Sour cream 15% fat | sour-cream | energy-kcal is 173, the others say about 335 |
| swiss-food-table | Tzatziki | tzatziki | energy-kcal is 138, the others say about 76 |
| swiss-food-table | Wasabi Paste | wasabi | energy-kcal is 308, the others say about 103 |
| swiss-food-table | Water ice | water | energy-kcal is 88, the others say about 0.024 |
| swiss-food-table | Yeast, dried | yeast | energy-kcal is 354, the others say about 169 |
| swedish-food-table | Agar dried | agar | energy-kcal is 165, the others say about 16 |
| swedish-food-table | Bearnaise sauce 8% fat | bearnaise | energy-kcal is 112, the others say about 455 |
| swedish-food-table | Black pudding cooked | black-pudding | fat is 9.4, the others say about 21.5 |
| swedish-food-table | Caramel | caramel | water is 8.6, the others say about 34 |
| swedish-food-table | Butterscotch sauce | caramel-sauce | fat is 18.5, the others say about 0 |
| swedish-food-table | Cheese hard 10% fat | cheese | energy-kcal is 226, the others say about 400 |
| swedish-food-table | Chestnuts roasted | chestnut | water is 40.5, the others say about 68.2 |
| swedish-food-table | Sausage chorizo 9% fat | chorizo | energy-kcal is 160, the others say about 360 |
| swedish-food-table | Cream cheese 5% fat | cream-cheese | energy-kcal is 116, the others say about 278 |
| swedish-food-table | Duck breast raw | duck-breast | energy-kcal is 119, the others say about 337 |
| swedish-food-table | Pepper sauce | hot-sauce | protein is 12.9, the others say about 1.29 |
| swedish-food-table | Instant coffee powder | instant-coffee | protein is 22.5, the others say about 11.2 |
| swedish-food-table | Mango chutney | mango-chutney | energy-kcal is 110, the others say about 189 |
| swedish-food-table | Milk powder 1% fat | milk-powder | fat is 0.8, the others say about 26.2 |
| swedish-food-table | Pigeon raw | pigeon | energy-kcal is 137, the others say about 213 |
| swedish-food-table | Pork chop cooked | pork-chop | energy-kcal is 133, the others say about 211 |
| swedish-food-table | Cheese processed 4% fat | processed-cheese | energy-kcal is 117, the others say about 297 |
| swedish-food-table | Rice noodles boiled | rice-noodle | energy-kcal is 108, the others say about 180 |
| swedish-food-table | Scallop | scallop | protein is 9.5, the others say about 17.9 |
| swedish-food-table | Sour cream 12% fat | sour-cream | energy-kcal is 128, the others say about 335 |
| swedish-food-table | Wasabi paste | wasabi | energy-kcal is 280, the others say about 103 |
| usda-sr-legacy | Epazote, raw | epazote | a raw spice is a fresh plant, not what is in the jar |
| usda-sr-legacy | Arrowroot, raw | arrowroot | energy-kcal is 65, the others say about 355 |
| usda-sr-legacy | Beef, retail cuts, separable fat, cooked | beef | energy-kcal is 680, the others say about 240 |
| usda-sr-legacy | Beef, retail cuts, separable fat, raw | beef | energy-kcal is 674, the others say about 131 |
| usda-sr-legacy | Beef, tenderloin, steak, separable lean only, trimmed to 1/8" fat, select, raw | beef-steak | energy-kcal is 148, the others say about 229 |
| usda-sr-legacy | Beans, black, mature seeds, raw | black-bean | energy-kcal is 341, the others say about 70 |
| usda-sr-legacy | Blood sausage | black-pudding | fat is 34.5, the others say about 20.6 |
| usda-sr-legacy | Chicken, broilers or fryers, separable fat, raw | chicken | energy-kcal is 629, the others say about 168 |
| usda-sr-legacy | Corn, dried (Navajo) | corn | energy-kcal is 386, the others say about 251 |
| usda-sr-legacy | Dates, medjool | date | energy-kcal is 277, the others say about 124 |
| usda-sr-legacy | Cheese, goat, hard type | goat-cheese | energy-kcal is 452, the others say about 194 |
| usda-sr-legacy | Beans, french, mature seeds, cooked, boiled, without salt | green-bean | energy-kcal is 129, the others say about 29.4 |
| usda-sr-legacy | Beans, french, mature seeds, raw | green-bean | energy-kcal is 343, the others say about 31.9 |
| usda-sr-legacy | Pork, fresh, ground, cooked | ground-pork | energy-kcal is 297, the others say about 191 |
| usda-sr-legacy | Pork, fresh, ground, raw | ground-pork | energy-kcal is 263, the others say about 164 |
| usda-sr-legacy | Sauce, horseradish | horseradish-sauce | energy-kcal is 503, the others say about 153 |
| usda-sr-legacy | Mustard, prepared, yellow | mustard | energy-kcal is 60, the others say about 151 |
| usda-sr-legacy | Pork, fresh, separable fat, cooked | pork | energy-kcal is 626, the others say about 207 |
| usda-sr-legacy | Pork, fresh, separable fat, raw | pork | energy-kcal is 632, the others say about 160 |
| usda-sr-legacy | Pork, fresh, belly, raw | pork-belly | energy-kcal is 518, the others say about 253 |
| usda-sr-legacy | Prunes, dehydrated (low-moisture), uncooked | prune | water is 4, the others say about 34.9 |
| usda-sr-legacy | Rice noodles, cooked | rice-noodle | energy-kcal is 108, the others say about 180 |
| usda-sr-legacy | Soybeans, mature seeds, dry roasted | soybean | energy-kcal is 449, the others say about 157 |
| usda-sr-legacy | Cake, sponge, commercially prepared | sponge-cake | energy-kcal is 290, the others say about 463 |
| usda-sr-legacy | Wasabi | wasabi | energy-kcal is 292, the others say about 103 |
| usda-sr-legacy | Beans, yellow, mature seeds, cooked, boiled, without salt | wax-bean | energy-kcal is 144, the others say about 35 |
| usda-sr-legacy | Beans, yellow, mature seeds, raw | wax-bean | energy-kcal is 345, the others say about 37.6 |
