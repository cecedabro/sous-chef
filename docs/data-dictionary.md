# Every table and column

*Made by `python3 -m pipeline report`. Do not edit.*

The database is `data/knowledge.db`. Open it with any SQLite program, or ask it something:

```bash
sqlite3 data/knowledge.db "SELECT what, says, source_id, url FROM claim WHERE ingredient_id = 'leek'"
```

## source

37 rows. Columns: `id`, `name`, `makers`, `url`, `licence`, `kind`, `gives`, `limits`, `retrieved`, `version`.

## ingredient

1,734 rows. Columns: `id`, `name_en`, `name_nl`, `grp`, `storage`, `status`.

## alias

SAME THING, other name. One name, one language, one ingredient.

5,836 rows. Columns: `name`, `lang`, `ingredient_id`.

## relation

How two ingredients relate. The direction matters. kind_of    : cheddar -> cheese. Cheddar satisfies "cheese"; "cheese" does not satisfy "cheddar". made_from  : lemon juice -> lemon. A hint to show ("you have lemons"), never an automatic match.

786 rows. Columns: `from_id`, `to_id`, `type`.

## substitute

A swap is not a match: it changes the dish, so it says how.

83 rows. Columns: `from_id`, `to_id`, `effect`, `source_id`, `url`.

## guide

What the open cookbook says about choosing, keeping, season and use. Their words, never ours.

1,246 rows. Columns: `ingredient_id`, `topic`, `text`, `file`, `url`, `revision`, `source_id`.

## allergen

No row here means UNKNOWN, not safe. Only ingredient.status = 'checked' makes "no row" mean "no".

1,106 rows. Columns: `ingredient_id`, `allergen`, `level`, `source_id`, `record`.

## recipe

4,651 rows. Columns: `id`, `title`, `file`, `category`, `servings`, `time`, `quality`, `source_id`, `source_url`, `language`.

## recipe_word

11,202 rows. Columns: `recipe_id`, `points_to`.

## recipe_cuisine

2,504 rows. Columns: `recipe_id`, `cuisine`.

## recipe_line

40,021 rows. Columns: `recipe_id`, `pos`, `text`, `match`.

## recipe_line_ingredient

More than one row for a line means "or": butter OR margarine.

41,129 rows. Columns: `recipe_id`, `pos`, `ingredient_id`.

## pairing

What goes together, with the evidence kept apart per source.

39,254 rows. Columns: `a_id`, `b_id`, `source_id`, `score`, `recipes`, `record`.

## recipe_method

Which cooking methods a recipe names. Found by word, see knowledge/methods.yaml.

20,909 rows. Columns: `recipe_id`, `method`.

## recipe_work

How much work the text of a recipe is, for engine/effort.py. No row = no steps that we can read: work and tools are UNKNOWN.

4,639 rows. Columns: `recipe_id`, `steps`, `sentences`, `longest`.

## recipe_tool

Which kitchen tools a recipe asks for, with the sentence that proves it. Found by word, see knowledge/tools.yaml and engine/tools.py. No row for a recipe that is in recipe_work: it names no special tool.

3,928 rows. Columns: `recipe_id`, `tool`, `need`, `one_of`, `how`, `place`, `sentence`.

## recipe_vessel

The pans, trays and dishes of a size or kind that not every dish needs, see engine/vessels.yaml. No filter uses them.

1,724 rows. Columns: `recipe_id`, `vessel`, `need`, `one_of`, `place`, `sentence`.

## recipe_serving

What is in one serving, counted by engine/portion.py from the raw food, times what is left after cooking where a table says it. One row for every recipe; `why` says why there are no numbers, NULL = there are.

4,651 rows. Columns: `recipe_id`, `servings`, `pieces`, `piece`, `why`, `lines`, `left_out`, `grams`, `unweighed`, `no_grams`.

## cooking_kind

What is left of a nutrient after cooking (data/fill/cooking.csv), and which ingredient is which kind of food there (knowledge/cooking.yaml). No row: NOT KNOWN, then it is counted raw.

710 rows. Columns: `ingredient_id`, `kind`.

## cooking_left

3,511 rows. Columns: `kind`, `method`, `liquid`, `nutrient`, `share`, `source_id`, `line`.

## cooking_weight

How heavy food is after cooking, divided by before (data/fill/cooking-weight.csv). Only for the weight of a dish, never for its nutrients.

52 rows. Columns: `kind`, `method`, `weight`, `source_id`, `line`.

## recipe_nutrition

The numbers of the recipes that have them.

125,064 rows. Columns: `recipe_id`, `nutrient`, `amount`, `missing`.

## taste_food

Taste, measured by a panel: 0 to 100. A missing row means NOT MEASURED, never zero.

627 rows. Columns: `code`, `name_en`, `name_nl`, `product`, `grp`, `preparation`, `source_id`.

## taste_score

3,643 rows. Columns: `code`, `sense`, `score`, `sd`, `panellists`.

## taste_link

Which tasted food is which ingredient, and in what state (raw, boiled, fried, tinned, as-sold ...).

195 rows. Columns: `ingredient_id`, `state`, `code`.

## nutrient

Nutrition per 100 g. A missing row means NOT KNOWN, never zero. "trace" and "below" are kept as the source says it.

54 rows. Columns: `id`, `name`, `name_nl`, `unit`, `grp`, `pos`.

## nutrition_food

27,246 rows. Columns: `code`, `name_en`, `grp`, `source_id`, `url`.

## nutrition_value

1,125,001 rows. Columns: `code`, `nutrient`, `amount`, `note`.

## nutrition_link

4,294 rows. Columns: `ingredient_id`, `state`, `code`, `match`, `how`.

## outlier

One number of a table that stands alone against the other tables (pipeline/outliers.py). The app leaves it out: not known.

1,053 rows. Columns: `ingredient_id`, `state`, `code`, `nutrient`, `amount`, `middle`, `others`.

## nutrition_fill

An empty place in a profile, filled with the number of the same food in another table (data/fill/fill.csv). Only used where the profile has no number, and always named.

1,597 rows. Columns: `ingredient_id`, `state`, `nutrient`, `code`, `match`.

## portion

What one piece, clove, slice or spoon weighs. Only from a table, never guessed.

1,081 rows. Columns: `ingredient_id`, `unit`, `grams`, `code`.

## edible

How much is left after peeling, boning or shelling. Worked out by us from one table that has the food with and without (pipeline/edible.py).

42 rows. Columns: `ingredient_id`, `away`, `share`, `code_with`, `code_without`.

## cuisine

The cuisines of the world that have an article, and which ingredients that article names. articles = in how many of all these articles it is named.

128 rows. Columns: `id`, `title`, `file`, `url`.

## cuisine_word

15,287 rows. Columns: `cuisine_id`, `ingredient_id`, `times`, `articles`.

## cuisine_place

The country of a cuisine, for a map (knowledge/cuisine-places.yaml, by the list of the United Nations). Two rows: the word covers two countries. No row: no single country.

134 rows. Columns: `cuisine`, `country`, `country_name`, `place`, `region`, `continent`.

## identity

What it is, outside our own list. The number links to Wikidata, which links to everything else.

1,436 rows. Columns: `ingredient_id`, `wikidata`, `label`, `description`, `latin`, `article_en`, `article_nl`, `dutch_name`, `how`, `source_id`.

## diet

Vegan or vegetarian, by the source. No row = unknown.

2,500 rows. Columns: `ingredient_id`, `diet`, `answer`, `source_id`, `record`.

## mix

Spice mixtures, marinades and flavour bases. A share only when the source gives amounts we can compare; otherwise the source only names the ingredient.

144 rows. Columns: `id`, `title`, `kind`, `file`, `source_id`.

## mix_ingredient

1,103 rows. Columns: `mix_id`, `ingredient_id`, `share`.

## footprint_food

What a kilo of it costs the planet. NOT for comparing one food with another: RIVM says so itself.

2,827 rows. Columns: `code`, `name_en`, `name_nl`, `co2`, `land`, `water`, `stage`, `source_id`.

## footprint_link

637 rows. Columns: `ingredient_id`, `code`, `how`.

## season

When it is in season in the climate of the Netherlands.

35 rows. Columns: `ingredient_id`, `season`, `word`, `source_id`.

## botanical

Substances of possible concern in a part of the plant. This is no verdict: the list helps experts to look further.

145 rows. Columns: `ingredient_id`, `latin`, `part`, `substances`, `source_id`.

## external_id

The same thing in other databases, by way of Wikidata: species, plant registers, food vocabularies.

1,948 rows. Columns: `ingredient_id`, `scheme`, `name`, `value`, `url`, `source_id`.

## number_claim

LINEAGE. Every single thing we claim about an ingredient, with who says it and where to look it up. Where one number comes from: SELECT * FROM number_claim WHERE ingredient_id = 'leek' AND nutrient = 'vitamin-c'. In the file of the source, look for `record` without the letters in front.

176,732 rows. Columns: `ingredient_id`, `state`, `nutrient`, `amount`, `unit`, `note`, `source_id`, `record`, `food`, `url`, `folder`, `match`, `how`.

## claim

14,738 rows. Columns: `ingredient_id`, `what`, `says`, `source_id`, `record`, `url`, `how`.

