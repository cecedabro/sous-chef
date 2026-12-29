# The sandbox: encyclopedia, analysis, ideas and nudges

*26 December 2026. **Built:** the data layout, the [encyclopedia](../encyclopedia/README.md) as pages, the idea tool and the analysis in the terminal, the safety
rules. **Built later:** the encyclopedia as the page Learn, the odd idea and the daily push in [the app](08-app.md); the AI helper, not connected yet. The analysis stays in the terminal: no scores for now.*

His idea in one line: one big sandbox of real knowledge. You can read it, throw a recipe at it, and let the AI play in it.

```
 datasets, recipes, books          (data/sources, catalogue)
            │  build
     knowledge.db ── engine ──┬── Encyclopedia   read it
                              ├── Analysis       take a recipe apart
                              ├── Ideas          combine what nobody combines
                              └── Nudges         your pantry + what you cooked + this knowledge
                                     │
                                     AI          chooses, combines, tells the story
```

## 1. Encyclopedia (built as pages, later a tab in the app)

Read it here: **[encyclopedia/](../encyclopedia/README.md)**. The AI gets the same pages through `engine/encyclopedia.py`.

Every page is **built from the data**, not written by the AI. So it grows when a dataset is added.

| Page | Shows | From |
|---|---|---|
| **Ingredient** | Taste profile per state (raw onion: bitter 31, boiled: 4), family, what it goes with, cuisines, recipes | Taste database, pairs, recipes |
| **Method** | What it does, dry or wet heat, which ingredients and cuisines use it, the science text | `knowledge/methods.yaml`, `catalogue/techniques` |
| **Combination** | Proof per source, side by side, with example recipes | Pairs |
| **Cuisine** | Signature combinations, favourite methods, dishes, history | `catalogue/cuisines`, counts |
| **Taste** | The six tastes, the strongest foods, what balances what, where the science disagrees | Taste database, `docs/01` |
| **Spice mix** | What is in it, in what share if the source gives amounts, and which mixes look like it | Recipes, Wikipedia |
| **Wild plant** | What it is, which part, what it is mistaken for | `knowledge/wild-plants.yaml`, `safety/` |
| **Source** | What a dataset is, who made it, what it **cannot** tell | `source.yaml` |

Every number has a small arrow to its origin: the row in the dataset, the recipe, or the page in the book. Everything links to everything,
so you can wander: onion → frying → browning → French cooking → onion soup.

## 2. Analysis (built)

```
python3 -m engine analyse m/mesquite-bbq-salmon
```

It gives: strong taste sources, how common the combinations are in percentages, what is new, which cuisine it looks like, and the methods.
Each with its reasons. **No total score.**

**What we do not show: "this dish is 62% salty".** We tested whether that can be calculated. The panel tasted brown bread with honey: sweet 65.
Averaging the bread, spread and honey by weight gives about 24 (with a slice of 35 g, our assumption). Bread with butter: fat 39, calculated 20. A number that is so far off should not be on
the screen. This fits [earlier research](https://arxiv.org/abs/2604.20206).

**How good is the cuisine guess?** Measured on 849 recipes that did not count themselves: right the first time in 51%, in the first three in 75%.
Guessing gives 7%. When it says 50% it is right 56% of the time. It is weak for British (9%) and Mexican (31%), good for Ethiopian, Chinese and
Austrian (over 80%). American is left out: that group is a mix of everything and was recognised in only 3%. So an American barbecue recipe gets
a wrong answer. More recipes per cuisine is the way to improve it. Repeat it with `python3 tools/measure_cuisines.py`.

## 3. Ideas (built, without AI)

```
python3 -m engine surprise salmon 1     →  salmon + yogurt, joined by dill
```

The reasoning is a chain: salmon goes with dill, dill goes with yogurt, salmon with yogurt is new for our data. Dill is the bridge.

- "New" means *new for our data*, not for the world. Some ideas turn out to be classics. That is a good sign for the method, and a reminder that our
  collection is small.
- Of the 375 ingredients with enough recipes, 361 give an idea.
- It gives a combination and a method, not a recipe. Amounts, order and safety come from the engine and a real recipe.

## 4. How the AI plays with it

The AI gets these tools and may not make up what they do not give:

| Tool | Gives |
|---|---|
| `look_up` | An encyclopedia page |
| `pairs` | What goes with this, with proof |
| `surprise` | An unusual chain |
| `find_recipes` | Real recipes to start from |
| `analyse` | What its own proposal looks like |
| `check` | Safety and logic, from the engine of [06](06-engine.md) |

One slider: **safe → different → crazy**.

| | Combinations | Methods | Start |
|---|---|---|---|
| Safe | All common | Usual for the ingredient | One real recipe |
| Different | One new link, with a bridge | Usual | A recipe from another cuisine |
| Crazy | Two or more new links, each with a bridge | One borrowed from another ingredient | Two recipes from two cuisines |

"Make something crazy" then works like this: the engine gives five chains, the AI picks one and builds a dish on a real recipe, the engine
checks it, and the screen shows what is proven and what is a gamble. **Crazy is about combinations, never about safety.**

## 5. Nudges

A nudge is a rule that finds something true, and a sentence around it. **The engine decides what is true, the AI only makes it sound nice.**

| Example | True because | Needs |
|---|---|---|
| "Based on your pantry and what you cooked, you might like this" | Shares combinations with dishes you rated well, and you have most of it | Pantry, cook log |
| "Feeling Mediterranean today?" | You have the signature ingredients at home, and did not cook it for weeks | Pantry, cook log |
| "This Turkish breakfast covers 70% of your B12" | Nutrition per portion, and your own goal | **Nutrition table**, amounts in grams |
| "Connect with your old French roots" | A recipe from a real old book, with title and year | **Medieval sources** |
| "Try a crusader's stew" | Only with a real source from that time. Otherwise it says *inspired by* | **Medieval sources** |
| "You never fried a cucumber" | Method and ingredient that you never combined | Cook log |

Rules: at most one a day, never about weight or guilt, always with "why this?", and "not for me" teaches it something. The 70% above is an example,
not calculated.

## 6. What is missing

| Missing | For | Option |
|---|---|---|
| Nutrition for the other ingredients | B12 and weekly goals | **In:** the French, Norwegian and British tables, 1,187 of 1,726 ingredients. The Dutch NEVO table could fill gaps, but he has to accept its conditions himself |
| Weight of "1 onion" or "1 cup" | Portions and nutrition | **Partly in:** pieces, cloves, slices and spoons of 310 ingredients, from the Norwegian table. RIVM Portie-online (Dutch) has more, same kind of conditions as NEVO |
| Medieval cookery that a modern cook can follow | Old French dishes | **In:** The Forme of Cury (about 1390) and Le Viandier, but in Middle English and old French. They need a translation with the original next to it |
| More recipes per cuisine | Better cuisine guesses and fewer false "new" combinations | See the datasets in [06](06-engine.md) |
| A check by a person | The taste links and method list are AI drafts | Go through [the link table](../data/links/dutch-taste-database.csv) |

## 7. Order

1. **Rules and safety:** done for the salmon evening.
2. **Nutrition:** done for 1,187 ingredients, with weights for 310.
3. **Encyclopedia:** done as pages. Next a mock-up in his style, then the first real tab, because it needs nothing personal.
4. **AI with tools**, then pantry and nudges.
