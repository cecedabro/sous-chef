-- knowledge.db: everything the app KNOWS. Rebuilt by python3 -m pipeline build, read-only in the app.
-- Nothing personal goes in here. Stock, own recipes, ratings and allergies live in kitchen.db (see docs/04).
PRAGMA foreign_keys = ON;

CREATE TABLE source (
  id TEXT PRIMARY KEY, name TEXT NOT NULL, makers TEXT NOT NULL, url TEXT NOT NULL, licence TEXT NOT NULL,
  kind TEXT NOT NULL CHECK (kind IN ('measured','calculated','counted','written')), gives TEXT NOT NULL, limits TEXT NOT NULL,
  retrieved TEXT NOT NULL,                  -- when we got this copy
  version TEXT);                            -- what the makers call it

CREATE TABLE ingredient (
  id TEXT PRIMARY KEY,                      -- 'spring-onion'; never reused for something else
  name_en TEXT NOT NULL, name_nl TEXT NOT NULL,
  grp TEXT NOT NULL,                        -- vegetable, spice, dairy and egg, ...
  storage TEXT NOT NULL CHECK (storage IN ('staple','fresh','fridge','freezer','drink')),
  status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','checked')));

-- SAME THING, other name. One name, one language, one ingredient.
CREATE TABLE alias (
  name TEXT NOT NULL,                       -- normalised: lower case, singular
  lang TEXT NOT NULL CHECK (lang IN ('en','nl')),
  ingredient_id TEXT NOT NULL REFERENCES ingredient(id),
  PRIMARY KEY (name, lang));

-- How two ingredients relate. The direction matters.
--   kind_of    : cheddar -> cheese. Cheddar satisfies "cheese"; "cheese" does not satisfy "cheddar".
--   made_from  : lemon juice -> lemon. A hint to show ("you have lemons"), never an automatic match.
CREATE TABLE relation (
  from_id TEXT NOT NULL REFERENCES ingredient(id),
  to_id   TEXT NOT NULL REFERENCES ingredient(id),
  type    TEXT NOT NULL CHECK (type IN ('kind_of','made_from')),
  PRIMARY KEY (from_id, to_id, type), CHECK (from_id <> to_id));

-- A swap is not a match: it changes the dish, so it says how.
CREATE TABLE substitute (
  from_id TEXT NOT NULL REFERENCES ingredient(id),
  to_id   TEXT NOT NULL REFERENCES ingredient(id),
  effect TEXT NOT NULL,                     -- the sentence of the source, word for word
  source_id TEXT NOT NULL REFERENCES source(id), url TEXT NOT NULL,
  PRIMARY KEY (from_id, to_id));

-- What the open cookbook says about choosing, keeping, season and use. Their words, never ours.
CREATE TABLE guide (
  ingredient_id TEXT NOT NULL REFERENCES ingredient(id),
  topic TEXT NOT NULL CHECK (topic IN ('what-it-is','use','choose-and-keep','season','swap','prepare')),
  text TEXT NOT NULL, file TEXT NOT NULL, url TEXT NOT NULL, revision TEXT, source_id TEXT NOT NULL REFERENCES source(id),
  PRIMARY KEY (ingredient_id, topic));

-- No row here means UNKNOWN, not safe. Only ingredient.status = 'checked' makes "no row" mean "no".
CREATE TABLE allergen (
  ingredient_id TEXT NOT NULL REFERENCES ingredient(id),
  allergen TEXT NOT NULL CHECK (allergen IN ('gluten','crustacean','egg','fish','peanut','soy','milk','nut',
    'celery','mustard','sesame','sulphite','lupin','mollusc')),
  level TEXT NOT NULL CHECK (level IN ('contains','may_contain')),
  source_id TEXT REFERENCES source(id),     -- NULL: only our own draft. Else: this source says so too
  record TEXT,                              -- the name in the source where it stands. "soy sauce > light soy sauce": it is said of the first, and the second is a kind of that
  PRIMARY KEY (ingredient_id, allergen));

CREATE TABLE recipe (
  id TEXT PRIMARY KEY, title TEXT NOT NULL, file TEXT NOT NULL, category TEXT, servings TEXT, time TEXT,
  quality TEXT, source_id TEXT NOT NULL REFERENCES source(id), source_url TEXT NOT NULL,
  language TEXT NOT NULL);                                 -- en or nl: the text is never translated
CREATE TABLE recipe_word (                                 -- what the words of the title, the ingredients and the steps point to (engine/allergens.py)
  recipe_id TEXT NOT NULL REFERENCES recipe(id), points_to TEXT NOT NULL,        -- an allergen, or 'meat'
  PRIMARY KEY (recipe_id, points_to));
CREATE TABLE recipe_cuisine (
  recipe_id TEXT NOT NULL REFERENCES recipe(id), cuisine TEXT NOT NULL, PRIMARY KEY (recipe_id, cuisine));

CREATE TABLE recipe_line (
  recipe_id TEXT NOT NULL REFERENCES recipe(id), pos INTEGER NOT NULL,
  text TEXT NOT NULL,                       -- the original words, always kept
  match TEXT NOT NULL CHECK (match IN ('sure','unsure','unknown')),
  PRIMARY KEY (recipe_id, pos));
-- More than one row for a line means "or": butter OR margarine.
CREATE TABLE recipe_line_ingredient (
  recipe_id TEXT NOT NULL, pos INTEGER NOT NULL, ingredient_id TEXT NOT NULL REFERENCES ingredient(id),
  PRIMARY KEY (recipe_id, pos, ingredient_id),
  FOREIGN KEY (recipe_id, pos) REFERENCES recipe_line(recipe_id, pos));
CREATE INDEX rli_ingredient ON recipe_line_ingredient(ingredient_id);

-- What goes together, with the evidence kept apart per source.
CREATE TABLE pairing (
  a_id TEXT NOT NULL REFERENCES ingredient(id), b_id TEXT NOT NULL REFERENCES ingredient(id),
  source_id TEXT NOT NULL REFERENCES source(id),
  score REAL NOT NULL,                      -- only comparable within one source
  recipes INTEGER,                          -- how many recipes have both, where known
  record TEXT,                              -- the two names in the file of the source: more names can be one ingredient of ours, the strongest link counts
  PRIMARY KEY (a_id, b_id, source_id), CHECK (a_id < b_id));

-- Which cooking methods a recipe names. Found by word, see knowledge/methods.yaml.
CREATE TABLE recipe_method (
  recipe_id TEXT NOT NULL REFERENCES recipe(id), method TEXT NOT NULL, PRIMARY KEY (recipe_id, method));

-- How much work the text of a recipe is, for engine/effort.py. No row = no steps that we can read: work and tools are UNKNOWN.
CREATE TABLE recipe_work (
  recipe_id TEXT PRIMARY KEY REFERENCES recipe(id), steps INTEGER NOT NULL CHECK (steps > 0), sentences INTEGER NOT NULL,
  longest REAL);                            -- minutes: the longest single time in a step. NULL: no step names a time

-- Which kitchen tools a recipe asks for, with the sentence that proves it. Found by word, see knowledge/tools.yaml and engine/tools.py.
-- No row for a recipe that is in recipe_work: it names no special tool.
CREATE TABLE recipe_tool (
  recipe_id TEXT NOT NULL REFERENCES recipe(id), tool TEXT NOT NULL,
  need TEXT NOT NULL CHECK (need IN ('needed','one of','optional')),
  one_of INTEGER,                           -- tools of one recipe with the same number: one of them is enough
  how TEXT NOT NULL CHECK (how IN ('named','action')),       -- action: "bake" asks for an oven, without the word oven
  place TEXT NOT NULL CHECK (place IN ('equipment','step','title')),
  sentence TEXT NOT NULL,                   -- the words of the recipe
  PRIMARY KEY (recipe_id, tool), CHECK ((need = 'one of') = (one_of IS NOT NULL)));

-- The pans, trays and dishes of a size or kind that not every dish needs, see engine/vessels.yaml. No filter uses them.
CREATE TABLE recipe_vessel (
  recipe_id TEXT NOT NULL REFERENCES recipe(id), vessel TEXT NOT NULL,
  need TEXT NOT NULL CHECK (need IN ('needed','one of','optional')), one_of INTEGER,
  place TEXT NOT NULL CHECK (place IN ('equipment','step')),
  sentence TEXT NOT NULL,                   -- the words of the recipe
  PRIMARY KEY (recipe_id, vessel), CHECK ((need = 'one of') = (one_of IS NOT NULL)));

-- What is in one serving, counted by engine/portion.py from the raw food, times what is left after cooking where a table says it. One row for every recipe; `why` says why there are no numbers, NULL = there are.
CREATE TABLE recipe_serving (
  recipe_id TEXT PRIMARY KEY REFERENCES recipe(id),
  servings INTEGER CHECK (servings > 0),    -- NULL: the recipe does not say for how many people it is
  pieces INTEGER CHECK (pieces > 0), piece TEXT,          -- "makes 12 muffins" (data/fill/servings.csv). NULL: it does not say that either
  why TEXT, lines INTEGER NOT NULL,
  left_out TEXT NOT NULL,                   -- JSON: the lines that are not in the numbers
  grams REAL CHECK (grams > 0),             -- the whole dish, as it goes in, before water evaporates. NULL: not known, then no numbers per 100 g
  unweighed REAL NOT NULL,                  -- grams that can be missing in that at most
  no_grams TEXT,                            -- why the weight is not known
  CHECK ((grams IS NULL) = (no_grams IS NOT NULL)),
  CHECK (why IS NOT NULL OR servings IS NOT NULL));
-- What is left of a nutrient after cooking (data/fill/cooking.csv), and which ingredient is which kind of food there (knowledge/cooking.yaml). No row: NOT KNOWN, then it is counted raw.
CREATE TABLE cooking_kind (ingredient_id TEXT PRIMARY KEY REFERENCES ingredient(id), kind TEXT NOT NULL);
CREATE TABLE cooking_left (
  kind TEXT NOT NULL, method TEXT NOT NULL,             -- boil, simmer, steam, fry, bake, grill. For the kind alcohol: how long, "30 min"
  liquid TEXT NOT NULL CHECK (liquid IN ('away','kept','')),       -- the water: thrown away, eaten too, or '' = the table makes no difference
  nutrient TEXT NOT NULL REFERENCES nutrient(id), share REAL NOT NULL CHECK (share > 0 AND share <= 1),
  source_id TEXT NOT NULL REFERENCES source(id), line TEXT NOT NULL,      -- line: the one in that table
  PRIMARY KEY (kind, method, liquid, nutrient));
-- How heavy food is after cooking, divided by before (data/fill/cooking-weight.csv). Only for the weight of a dish, never for its nutrients.
CREATE TABLE cooking_weight (
  kind TEXT NOT NULL, method TEXT NOT NULL, weight REAL NOT NULL CHECK (weight > 0), source_id TEXT NOT NULL REFERENCES source(id), line TEXT NOT NULL,
  PRIMARY KEY (kind, method));
-- The numbers of the recipes that have them.
CREATE TABLE recipe_nutrition (
  recipe_id TEXT NOT NULL REFERENCES recipe_serving(recipe_id), nutrient TEXT NOT NULL REFERENCES nutrient(id),
  amount REAL,                              -- in one serving, or in the WHOLE dish when recipe_serving.servings is NULL. NULL: of none of its foods. Never zero because we do not know
  missing TEXT NOT NULL,                    -- JSON: the foods without a number. Not empty = the real amount is this or MORE
  PRIMARY KEY (recipe_id, nutrient));

-- Taste, measured by a panel: 0 to 100. A missing row means NOT MEASURED, never zero.
CREATE TABLE taste_food (
  code TEXT PRIMARY KEY, name_en TEXT NOT NULL, name_nl TEXT NOT NULL, product TEXT, grp TEXT, preparation TEXT,
  source_id TEXT NOT NULL REFERENCES source(id));
CREATE TABLE taste_score (
  code TEXT NOT NULL REFERENCES taste_food(code),
  sense TEXT NOT NULL CHECK (sense IN ('sweet','sour','bitter','umami','salt','fat')),
  score REAL NOT NULL CHECK (score BETWEEN 0 AND 100), sd REAL, panellists INTEGER,
  PRIMARY KEY (code, sense));
-- Which tasted food is which ingredient, and in what state (raw, boiled, fried, tinned, as-sold ...).
CREATE TABLE taste_link (
  ingredient_id TEXT NOT NULL REFERENCES ingredient(id), state TEXT NOT NULL, code TEXT NOT NULL REFERENCES taste_food(code),
  PRIMARY KEY (ingredient_id, state, code));

-- Nutrition per 100 g. A missing row means NOT KNOWN, never zero. "trace" and "below" are kept as the source says it.
CREATE TABLE nutrient (id TEXT PRIMARY KEY, name TEXT NOT NULL, name_nl TEXT NOT NULL, unit TEXT NOT NULL, grp TEXT NOT NULL, pos INTEGER NOT NULL);         -- from knowledge/nutrients.yaml
CREATE TABLE nutrition_food (code TEXT PRIMARY KEY, name_en TEXT NOT NULL, grp TEXT, source_id TEXT NOT NULL REFERENCES source(id), url TEXT);        -- url: the page of this one food
CREATE TABLE nutrition_value (
  code TEXT NOT NULL REFERENCES nutrition_food(code), nutrient TEXT NOT NULL REFERENCES nutrient(id),
  amount REAL NOT NULL CHECK (amount >= 0), note TEXT CHECK (note IN ('trace','below','calculated')),      -- calculated: by us, from the same table (pipeline/tables.py)
  PRIMARY KEY (code, nutrient));
CREATE TABLE nutrition_link (
  ingredient_id TEXT NOT NULL REFERENCES ingredient(id), state TEXT NOT NULL, code TEXT NOT NULL REFERENCES nutrition_food(code),
  match TEXT NOT NULL CHECK (match IN ('same','close')),
  how TEXT NOT NULL CHECK (how IN ('hand','checked','name')),         -- hand: data/links/<table>.csv, chosen by the AI. checked: the same, and a person called it right (pipeline/review.py). name: found by pipeline/link.py
  PRIMARY KEY (ingredient_id, state, code));
-- One number of a table that stands alone against the other tables (pipeline/outliers.py). The app leaves it out: not known.
CREATE TABLE outlier (
  ingredient_id TEXT NOT NULL REFERENCES ingredient(id), state TEXT NOT NULL, code TEXT NOT NULL REFERENCES nutrition_food(code), nutrient TEXT NOT NULL REFERENCES nutrient(id),
  amount REAL NOT NULL, middle REAL NOT NULL, others INTEGER NOT NULL,       -- what this table says, the middle of the others, and how many others
  PRIMARY KEY (ingredient_id, code, nutrient));
-- An empty place in a profile, filled with the number of the same food in another table (data/fill/fill.csv). Only used where the profile has no number, and always named.
CREATE TABLE nutrition_fill (
  ingredient_id TEXT NOT NULL REFERENCES ingredient(id), state TEXT NOT NULL, nutrient TEXT NOT NULL REFERENCES nutrient(id),
  code TEXT NOT NULL REFERENCES nutrition_food(code), match TEXT NOT NULL CHECK (match IN ('same','close')),
  PRIMARY KEY (ingredient_id, state, nutrient), FOREIGN KEY (code, nutrient) REFERENCES nutrition_value(code, nutrient));
-- What one piece, clove, slice or spoon weighs. Only from a table, never guessed.
CREATE TABLE portion (
  ingredient_id TEXT NOT NULL REFERENCES ingredient(id), unit TEXT NOT NULL, grams REAL NOT NULL CHECK (grams > 0), code TEXT NOT NULL REFERENCES nutrition_food(code),
  PRIMARY KEY (ingredient_id, unit));

-- How much is left after peeling, boning or shelling. Worked out by us from one table that has the food with and without (pipeline/edible.py).
CREATE TABLE edible (
  ingredient_id TEXT PRIMARY KEY REFERENCES ingredient(id), away TEXT NOT NULL, share REAL NOT NULL CHECK (share > 0 AND share < 1),
  code_with TEXT NOT NULL REFERENCES nutrition_food(code), code_without TEXT NOT NULL REFERENCES nutrition_food(code));

-- The cuisines of the world that have an article, and which ingredients that article names. articles = in how many of all these articles it is named.
CREATE TABLE cuisine (id TEXT PRIMARY KEY, title TEXT NOT NULL, file TEXT NOT NULL, url TEXT NOT NULL);
CREATE TABLE cuisine_word (
  cuisine_id TEXT NOT NULL REFERENCES cuisine(id), ingredient_id TEXT NOT NULL REFERENCES ingredient(id), times INTEGER NOT NULL, articles INTEGER NOT NULL,
  PRIMARY KEY (cuisine_id, ingredient_id));

-- The country of a cuisine, for a map (knowledge/cuisine-places.yaml, by the list of the United Nations). Two rows: the word covers two countries. No row: no single country.
CREATE TABLE cuisine_place (
  cuisine TEXT NOT NULL, country TEXT NOT NULL CHECK (length(country) = 2),       -- ISO 3166: NL
  country_name TEXT NOT NULL, place TEXT NOT NULL,                                 -- place: what to call it, Scotland in the country United Kingdom
  region TEXT NOT NULL, continent TEXT NOT NULL, PRIMARY KEY (cuisine, country));

-- What it is, outside our own list. The number links to Wikidata, which links to everything else.
CREATE TABLE identity (
  ingredient_id TEXT PRIMARY KEY REFERENCES ingredient(id), wikidata TEXT NOT NULL, label TEXT, description TEXT, latin TEXT, article_en TEXT, article_nl TEXT,
  dutch_name TEXT CHECK (dutch_name IN ('confirmed','differs')), how TEXT NOT NULL,      -- name, article or hand: how we found the number
  source_id TEXT NOT NULL REFERENCES source(id));

-- Vegan or vegetarian, by the source. No row = unknown.
CREATE TABLE diet (
  ingredient_id TEXT NOT NULL REFERENCES ingredient(id), diet TEXT NOT NULL CHECK (diet IN ('vegan','vegetarian')), answer TEXT NOT NULL CHECK (answer IN ('yes','no','maybe')),
  source_id TEXT NOT NULL,     -- a source, or 'our own draft' when our allergen list is stricter than the source
  record TEXT,                 -- as in the table allergen
  PRIMARY KEY (ingredient_id, diet));

-- Spice mixtures, marinades and flavour bases. A share only when the source gives amounts we can compare; otherwise the source only names the ingredient.
CREATE TABLE mix (id TEXT PRIMARY KEY, title TEXT NOT NULL, kind TEXT NOT NULL CHECK (kind IN ('recipe','article')), file TEXT NOT NULL, source_id TEXT NOT NULL REFERENCES source(id));
CREATE TABLE mix_ingredient (mix_id TEXT NOT NULL REFERENCES mix(id), ingredient_id TEXT NOT NULL REFERENCES ingredient(id), share REAL, PRIMARY KEY (mix_id, ingredient_id));

-- What a kilo of it costs the planet. NOT for comparing one food with another: RIVM says so itself.
CREATE TABLE footprint_food (
  code TEXT PRIMARY KEY, name_en TEXT NOT NULL, name_nl TEXT, co2 REAL NOT NULL, land REAL, water REAL,
  stage TEXT NOT NULL CHECK (stage IN ('supermarket','plate')),     -- up to where it was counted; two stages cannot be compared
  source_id TEXT NOT NULL REFERENCES source(id));
CREATE TABLE footprint_link (
  ingredient_id TEXT NOT NULL REFERENCES ingredient(id), code TEXT NOT NULL REFERENCES footprint_food(code),
  how TEXT NOT NULL CHECK (how IN ('name','code')), PRIMARY KEY (ingredient_id, code));

-- When it is in season in the climate of the Netherlands.
CREATE TABLE season (
  ingredient_id TEXT NOT NULL REFERENCES ingredient(id), season TEXT NOT NULL CHECK (season IN ('spring','summer','autumn','winter')), word TEXT NOT NULL,
  source_id TEXT NOT NULL REFERENCES source(id), PRIMARY KEY (ingredient_id, season));

-- Substances of possible concern in a part of the plant. This is no verdict: the list helps experts to look further.
CREATE TABLE botanical (
  ingredient_id TEXT NOT NULL REFERENCES ingredient(id), latin TEXT NOT NULL, part TEXT NOT NULL, substances TEXT NOT NULL,
  source_id TEXT NOT NULL REFERENCES source(id), PRIMARY KEY (ingredient_id, part));

-- The same thing in other databases, by way of Wikidata: species, plant registers, food vocabularies.
CREATE TABLE external_id (
  ingredient_id TEXT NOT NULL REFERENCES ingredient(id), scheme TEXT NOT NULL, name TEXT NOT NULL, value TEXT NOT NULL, url TEXT NOT NULL,
  source_id TEXT NOT NULL REFERENCES source(id), PRIMARY KEY (ingredient_id, scheme));

-- LINEAGE. Every single thing we claim about an ingredient, with who says it and where to look it up.
-- Where one number comes from: SELECT * FROM number_claim WHERE ingredient_id = 'leek' AND nutrient = 'vitamin-c'. In the file of the source, look for `record` without the letters in front.
CREATE VIEW number_claim AS
  SELECT ingredient_id, state, nutrient, amount, unit, note, source_id, code AS record, name_en AS food, url, 'data/sources/' || source_id AS folder, match, how
  FROM nutrition_link JOIN nutrition_food USING (code) JOIN nutrition_value USING (code) JOIN nutrient ON nutrient.id = nutrition_value.nutrient;

CREATE VIEW claim AS
  SELECT ingredient_id, what, says, source_id, record, coalesce(said.url, source.url) AS url, how FROM (          -- no page for this one thing: then the page of the source
  SELECT ingredient_id, 'nutrition, ' || state AS what, name_en AS says, source_id, code AS record, url, CASE match WHEN 'same' THEN 'the same food, ' ELSE 'the closest food, ' END || CASE how WHEN 'hand' THEN 'chosen by AI, not checked by a person' WHEN 'checked' THEN 'checked by a person' ELSE 'found by name' END AS how FROM nutrition_link JOIN nutrition_food USING (code)
  UNION ALL SELECT ingredient_id, 'weight of a ' || unit, grams || ' g', source_id, code, url, name_en FROM portion JOIN nutrition_food USING (code)
  UNION ALL SELECT ingredient_id, 'left without ' || away, round(share * 100) || '%', source_id, CASE WHEN code_with = code_without THEN code_with ELSE code_with || ' next to ' || code_without END, url, CASE WHEN code_with = code_without THEN 'the table says so: ' ELSE 'worked out by us: ' END || name_en FROM edible JOIN nutrition_food ON code = code_with
  UNION ALL SELECT ingredient_id, 'taste, ' || state, name_en, source_id, code, NULL, 'chosen by AI, not checked by a person' FROM taste_link JOIN taste_food USING (code)
  UNION ALL SELECT ingredient_id, 'what it is', label || coalesce(': ' || description, ''), source_id, wikidata, 'https://www.wikidata.org/wiki/' || wikidata, CASE how WHEN 'hand' THEN 'chosen by AI, not checked by a person' WHEN 'article' THEN 'by the title of the article' ELSE 'by name' END FROM identity
  UNION ALL SELECT ingredient_id, 'allergen', allergen || ' (' || level || ')', coalesce(source_id, 'our own draft'), record, NULL, CASE WHEN source_id IS NULL THEN 'not checked by a person' ELSE 'also in our draft or added by them' END FROM allergen
  UNION ALL SELECT ingredient_id, diet, answer, source_id, record, NULL, CASE source_id WHEN 'our own draft' THEN 'from our allergen list and food groups' ELSE 'by name' END FROM diet
  UNION ALL SELECT ingredient_id, 'footprint', name_en || ': ' || co2 || ' kg CO2e per kg, up to the ' || stage, source_id, code, NULL, CASE how WHEN 'hand' THEN 'chosen by AI, not checked by a person' ELSE 'found by name' END FROM footprint_link JOIN footprint_food USING (code)
  UNION ALL SELECT ingredient_id, 'in season', group_concat(season, ', '), source_id, word, 'https://agriculture.ec.europa.eu/farming/crops/fruit-and-vegetables/calendar_en', 'by name' FROM season GROUP BY ingredient_id, source_id
  UNION ALL SELECT ingredient_id, 'substances of possible concern, ' || part, substances, source_id, latin, 'https://doi.org/10.5281/zenodo.1212387', 'by the Latin name' FROM botanical
  UNION ALL SELECT ingredient_id, topic, substr(text, 1, 120), source_id, file, url, 'the title of the page is our name' FROM guide
  UNION ALL SELECT from_id, 'can be replaced by ' || to_id, effect, source_id, NULL, url, 'named in the text about swaps' FROM substitute
  UNION ALL SELECT ingredient_id, 'number in ' || name, value, source_id, value, url, 'by way of Wikidata' FROM external_id
  ) AS said LEFT JOIN source ON source.id = said.source_id;
