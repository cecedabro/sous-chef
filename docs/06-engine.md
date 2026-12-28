# The engine: a proposal

*26 December 2026. Status: outline agreed ("it looks solid"); state, goal and amounts added at his request; the taste layer in section 5 is
built, see [07](07-sandbox.md). Step B, the salmon evening, is **built**: `python3 -m engine check crispy-salmon`.*

The engine is the part that knows ingredients, cooking methods, rules and recipes, and can reason with them. It has no
screen and no AI. The app and the AI are both users of it.

## In short

- Others have built parts of this. I found nobody who combined ingredients, methods, sourced rules and recipes in one readable
  model for a home kitchen. The parts that worked are worth copying.
- The idea "an ingredient is a thing with properties" is right. Two changes: **onion is data, not its own class**, and
  **maximum temperature and synergy do not belong on the onion**.
- Six building blocks: **Ingredient, Method, Fact, Rule, Link, Recipe**.
- Every answer comes with its reasons. "Unknown" is a normal answer.
- Build it for one evening first (the salmon dinner), then one very different dish, and only then make it big.

## 1. Who tried this, and what we learn

| Who | How they did it | What we take | Where it stops |
|---|---|---|---|
| [MUHAI](https://aclanthology.org/2024.lrec-main.3.pdf), universities, 2024 | 38 cooking actions with typed inputs and outputs. A simulated kitchen can carry them out | A **small fixed list of methods**; each step takes something in and gives something back | 30 recipes, for testing language software |
| [Action graph](https://arxiv.org/html/2509.04159v1), Ashoka University, 2025 | A recipe is a network of steps, not a list. Methods come from a separate word list with defaults | Steps point to earlier steps; a recipe can sit inside another recipe; "done when" next to time | Early work, tried by hand on one breakfast |
| [Bikakis and others](https://arxiv.org/abs/2306.09042), 2023 | Family trees for ingredients *and* actions. Defines when a combination makes sense and how a swap works | **Rules at the highest level that is true**: "fish", not 33 separate fish | Theory on paper |
| [FoodOn](https://github.com/FoodOntology/foodon), since 2018 | A very large scientific family tree of food and food processes | Fixed ids and family trees. We can link to their ids later | Made for research and food tracing. Too heavy to be our core |
| [FoodKG](https://dspace.rpi.edu/items/2322e8ed-4227-4667-9113-69ec0748fb9f), 2019 | Recipes, nutrition and FoodOn joined in one network | Joining sources stands or falls with **matching names** | Knows what is in a dish, much less why it works |
| [Taaable](https://hal.archives-ouvertes.fr/hal-00912767), since 2008 | Takes a real recipe and adapts it, using family trees of food | **Start from a real recipe and change it on purpose** | I read only the summary |
| [Corel](https://fse.studenttheses.ub.rug.nl/25731/1/bsc.pdf), Groningen, 2021 | A small recipe language that calculates nutrition and warns about mistakes | A checker that explains itself. Also a warning: matching on letters turned *ham* into *jam* | Methods stay plain text |
| [Recipe Grid](https://mossblaser.github.io/recipe_grid/), 2020 | Recipes as readable text; a Python library makes a step network and checks it | Proof that **readable text and strict structure go together** | No knowledge about ingredients |
| [Cooklang](https://github.com/cooklang/spec) | Recipes as text with small marks. The rules come with a set of about 99 test examples | **Test examples are part of the definition** | Marks words, does not know what a step produces |
| [Tandoor](https://github.com/TandoorRecipes/recipes) | Recipe app with a food tree, properties, unit conversion per food, and the original text kept | Values inherited from the family; keep the original words | A swap is only a link: no amount, effect or source. A step is text |
| [Chef Watson](https://spectrum.ieee.org/computing/software/creating-recipes-with-artificial-intelligence), IBM | Scored combinations on surprise, pleasantness and shared flavour compounds | Ideas can be scored, people still have to taste | The reasoning was not open. I read articles, not the technical papers |

Three lessons come back everywhere:

1. **Going from recipe text to exact steps is the hard part.** One early project got about 300 recipes done, MUHAI 30. We should
   not promise 3,699 fully structured recipes.
2. **Family trees save the most work.** One rule on "fish" covers every fish.
3. **Big and vague loses from small and exact.** The very large models are hard to use; the small ones can really run.

## 2. What I would change in the first idea

The example was: *onion: type vegetable, max temperature x, synergy with x, y, z.*

**One class `Ingredient`, and onion is an entry in a data file.** With 726 ingredients as 726 pieces of code, every correction is
programming work, and the AI or a person cannot easily check it.

**Maximum temperature depends on the situation.** An onion that should turn soft, brown or crisp needs three different heats. So it
belongs to *ingredient + method + goal*. For safety it is a *minimum*, and it belongs to the family: fish, at least 60 °C inside.

**Synergy is a link between two things, with evidence.** "Salmon goes with dill" can come from counting recipes, from a book or
from your own cooking. Those are different kinds of proof and stay apart. One mixed score would be a black box.

**Not everything needs filling in.** An empty field is honest. A guessed field looks the same as a real one, and that is exactly
how a nice-looking mess starts.

## 3. The six building blocks

| Block | Answers | Example |
|---|---|---|
| **Ingredient** | What is it, and what family is it in? | salmon → oily fish → fish |
| **Method** | What can you do to food, and what does that need? | fry: needs a pan and heat, usually fat |
| **Fact** | What is true about it, according to whom? | fish: at least 60 °C inside, source: Voedingscentrum |
| **Rule** | When this, then that | *if* you want browning, *then* dry it first |
| **Link** | How do two things relate? | goes with, can replace, made from |
| **Recipe** | What do you do, in which order? | steps that use ingredients or the result of earlier steps |

### What a step knows

| Part | Why | Example |
|---|---|---|
| **Amount** | The original words always stay. Grams are an estimate and say so | "half an onion", about 60 g, *estimate* |
| **State** | Raw, dried, tinned, frozen, cooked; whole or sliced. It decides which facts count, and a method can change it | Dried kidney beans must be boiled, tinned ones are already cooked |
| **Goal** | What you want to reach. It decides which rules count | soft, brown, crisp |
| **Done when** | What you see, feel or measure | "flakes easily", 60 °C inside |

An ingredient does not have a state by itself: *this* onion in *this* step does. A fact may say for which state it counts
(`when: {state: dried}`). If a step does not say the state, a fact that needs one gives *unknown*, not "fine".

What you have at home, what you cooked and what you like stay outside the engine, in the private `kitchen.db`. The engine gets
them as input. That way the knowledge can be rebuilt without touching anything of yours.

### How they fit together

```
 family tree        Ingredient ──< Link >── Ingredient
     │                  │
     └── Fact ──────────┤          Method ── Fact
                        │             │
                        └── Step ─────┘
                              │
                           Recipe ── checked by ── Rule ── gives ── Finding + reasons
```

### Rules for facts

- Every fact has a source and a grade (A to D, as in [the research](01-what-makes-a-great-cook.md)).
- A fact counts for the whole family below it. A more exact fact wins: "tuna" goes before "fish".
- **Safety is the exception: the strictest one wins.** Something milder only counts if the source itself makes the exception (rosé steak), and then it is marked. An allergen can never disappear because of a more exact entry.
- Missing means *unknown*. The engine never fills it in.

## 4. What it looks like

Knowledge is plain text that you can read and correct:

```yaml
ingredients:
  fish:       {name: {en: fish, nl: vis}}
  oily-fish:  {name: {en: oily fish, nl: vette vis}, kind_of: fish}
  salmon:     {name: {en: salmon, nl: zalm}, kind_of: oily-fish}
  lemon:      {name: {en: lemon, nl: citroen}}

facts:
  - {about: fish, what: safe_core_temp_c, value: 60, source: safety/rules.yaml, grade: A}

recipe:
  id: pan-fried-salmon
  steps:
    - id: dry
      method: pat-dry
      uses: [{item: salmon, state: raw, amount: 2 fillets, grams: 300, grams_are: estimate}]
    - id: fry
      method: fry
      goal: brown
      uses: [{item: dry}]
      core_temp_c: 55
      done_when: flakes easily
    - id: serve
      method: combine
      uses: [{item: fry}, {item: lemon, state: raw, amount: half a lemon}]
```

The code is small and says what it does:

```python
from dataclasses import dataclass

@dataclass(frozen=True)
class Fact:
    about: str
    what: str
    value: float
    source: str
    grade: str

@dataclass(frozen=True)
class Finding:
    ok: bool
    text: str
    because: list[str]

def family(ingredient, ingredients):
    """salmon -> [salmon, oily-fish, fish]"""
    line = [ingredient]
    while parent := ingredients[line[-1]].get("kind_of"):
        line.append(parent)
    return line

def raw_ingredients(step, steps, ingredients):
    """Follow a step back to the ingredients that went into it."""
    for used in step["uses"]:
        item = used["item"]
        if item in ingredients:
            yield item
        else:
            yield from raw_ingredients(steps[item], steps, ingredients)

def check_core_temperature(step, steps, ingredients, facts):
    """Safety: of all facts in the family, the strictest one counts."""
    for name in raw_ingredients(step, steps, ingredients):
        line = family(name, ingredients)
        found = [f for f in facts if f.what == "safe_core_temp_c" and f.about in line]
        if not found:
            continue
        fact = max(found, key=lambda f: f.value)
        yield Finding(
            ok=step["core_temp_c"] >= fact.value,
            text=f"{name}: {step['core_temp_c']} °C planned, at least {fact.value} °C needed",
            because=[" is a kind of ".join(line), f"{fact.about}: {fact.value} °C", f"source: {fact.source}, grade {fact.grade}"],
        )
```

And the answer explains itself:

```
NOT OK  salmon: 55 °C planned, at least 60 °C needed
        because: salmon is a kind of oily-fish is a kind of fish
        because: fish: 60 °C
        because: source: safety/rules.yaml, grade A
```

This example was run and gives exactly this answer. It is a sketch: the real version also reports "unknown" when no fact is found.
Many people like salmon below 60 °C. The engine then says what the safety source says, and you choose. It does not hide it.

## 5. What tastes good together

People have studied this a lot. The short version: **what cooks really do predicts more than chemistry does.**

### What research found

| Idea | What came out |
|---|---|
| Foods that share aroma molecules go together | Famous, but weak. It fits Western recipes and [not East Asian ones](https://arxiv.org/abs/1111.6074); in [22 regions](https://arxiv.org/abs/1803.04343) ingredient popularity explained much of the pattern. A [2020 review](https://pubmed.ncbi.nlm.nih.gov/32466920/) rejects it as a general rule |
| Combinations from real recipes | Better. With 6,653 ingredient names cleaned to 1,032, [taste, texture and culture could be read](https://arxiv.org/abs/2604.22776) from the recipe data |
| Predicting ratings | [Possible, partly](https://arxiv.org/abs/1111.3919): of two similar recipes, the higher rated one was picked 79% of the time, against 71% for the simple baseline |
| Adding up the taste of the ingredients | [Too low for 77% of the values](https://arxiv.org/abs/2604.20206): browning, reducing and cooking create taste. So **method and state count too** |
| Cuisines have a fingerprint | [Yes](https://arxiv.org/abs/2408.15162): a computer recognises a cuisine from its combinations |

### Do combinations return across cuisines? We tested it

16 cuisines in our own open recipes with at least 25 recipes each. Counted: pairs used together more often than chance *within* a cuisine.

- **60 pairs return in four or more cuisines.** With the ingredients dealt out at random it is 0 to 4.
- Garlic + onion in 12 of 16. Garlic + ginger in 7: American, Nigerian, Japanese, Ethiopian, Indian, Indonesian, Thai.
- Most pairs (1,751) stand out in only one cuisine. Those carry its character, but many of them are chance: random dealing also gives about 1,100.

So there is a **shared base** and a **local signature**. Limits: small numbers per cuisine, recipes from one English website, and part of
the effect is simply savoury against sweet. It shows what cooks combine, not that it tastes good.
Script: [check_pairs_across_cuisines.py](../tools/check_pairs_across_cuisines.py).

### Datasets we can use

| Data | What | Use? |
|---|---|---|
| [Dutch taste database](https://doi.org/10.17026/dans-xst-ughm), Wageningen | 627 foods scored 0 to 100 by a trained panel: sweet, sour, salt, bitter, umami, fat. Linked to NEVO | **Yes, best find.** Open, CC BY-SA 4.0. **In the repo**, 134 ingredients linked |
| FlavorGraph | Pairs from about a million recipes | Already in |
| Our open recipes | Pairs per cuisine | Already in |
| [Food.com set](https://cseweb.ucsd.edu/~jmcauley/datasets.html) | 231,637 recipes, 1.1 million reviews | Perhaps for ratings. Licence not found |
| [RecipeDB](https://pmc.ncbi.nlm.nih.gov/articles/PMC7687679) | 118,000 recipes, 26 regions | Best for cuisines. Data licence not found |
| FlavorDB | Aroma molecules | No: weak predictor, non-commercial licence |

This corrects [the plan](03-plan-kitchen-app.md), which said that open taste profiles do not exist.

### How it fits in the engine

No new block is needed.

- **Taste profile = Facts** on an ingredient, per state, with the panel as source. They cannot be averaged into the taste of a dish: tested, see [07](07-sandbox.md).
- **Goes with = Link**, one per kind of proof: *shared base*, *signature of a cuisine*, *in a book*, *you liked it*.
- **Balance = Rules**: "rich and salty, nothing sour: try lemon". This is advice, never "wrong".
- **Your rating** goes on top. It is the only proof for *your* taste.

There is no total "tastiness score". The engine shows the separate reasons, and the AI may use them to come up with ideas.

## 6. How many methods do we need?

I searched our own recipes for action words. **32 actions** appear in 98% of the 25,586 steps in the open recipes and in 90% of the
1,111 lines in the private set, where many lines without an action are just headings.

This was a simple word search, so it is an estimate. "Has an action word" is not the same as "fully understood". It does show that a
short list is realistic. MUHAI came to 38.

Also useful: of the steps with heat, only about **11% give a temperature and 30% a time, while 33% say "until ..."**. So "done when it
is golden and soft" must be a full part of a step, not a side note.

## 7. How we keep it from becoming a mess

1. **One direction.** Knowledge → engine → tools → app and AI. The engine never imports the app, the database or the AI.
2. **One place for each fact.** Text files are the truth. The database is built from them and can be thrown away.
3. **No source, no entry.** The build stops. AI drafts are allowed, but marked *draft*, and never count for safety or allergens.
4. **Every rule has a good and a bad example** that run as tests.
5. **No cooking rules hidden in AI instructions.** If it matters, it is a rule card in the engine.
6. **A field exists only if a question needs it.** See the ten questions below.
7. **One page explains every word** used in the model, and code uses the same words.
8. **Large imports stay apart.** Nutrition and the 25,332 pairings are made by script, per source, never edited by hand.

```
knowledge/   ingredients, methods, facts, rules, links     text files, the truth
engine/      model, load, family, checks, search, explain   plain Python, no AI, no web
tests/       good and bad examples, the ten questions
```

### Ten questions it must answer

These are the real test. Each answer must show its reasons.

1. Is salmon a fish, and what follows from that?
2. What can I make with what is in the house?
3. What am I missing for this dish, and is it essential?
4. What can replace crème fraîche here, and what changes?
5. Is this recipe safe for someone with a milk allergy: yes, no or unknown?
6. Why do I dry the fish first?
7. Is this step hot enough, and who says so?
8. What goes with salmon, and what is the proof?
9. What can I prepare at the same time?
10. What exactly did the AI change compared with the real recipe?

## 8. Three levels for recipes

| Level | What we know | For which recipes |
|---|---|---|
| 1. Text | Original words and source | All, now |
| 2. Linked | Ingredients recognised | Open ones, now: about 88% of the lines sure |
| 3. Structured | Steps, methods, heat, done-when | Only recipes you cook or that the AI builds on |

For level 3 the AI makes a draft from the text, the code checks it, and you see what is unsure. The original text always stays.

## 9. Order of work

| Step | What | Done when |
|---|---|---|
| A | Word list and model on paper: this file, adjusted with you | You say yes |
| B | **Salmon evening: done.** 3 recipes as exact steps, 7 cooking rules, the safety rules in [safety/](../safety/README.md) | Questions 1, 3, 5, 6, 7, 8 and 9 answered with reasons, in `tests/test_evening.py` |
| C | **Something very different:** a stew or bread | It fits without rebuilding the model. If not, we repair the model now, while it is small |
| D | Move over all 726 ingredients, plus links and swaps | The other questions work |
| E | Tools for the AI, then the app | As in the [build plan](05-build-plan.md) |

Step C matters most. A model that only knows salmon proves little.

## 10. Open choices

| Choice | My advice |
|---|---|
| Text files or straight into a database? | Text files: readable, and every change is visible in git |
| Own model or adopt FoodOn? | Own small model, with room for a FoodOn id |
| All ingredients first, or one evening first? | One evening first |
| Which second dish for step C? | Bread: no pan, long waiting times, weights matter. The most different from salmon |

## 11. Tools, effort, filters and the map

Built on 27 December 2026, points 8, 9 and 10 of [the feedback](feedback/2026-12-27-1226.md). All by script, no AI.

### Tools

`engine/tools.py` reads the equipment list and the steps with the words in [tools.yaml](../knowledge/tools.yaml), and keeps the sentence as proof (table `recipe_tool`).

| Answer | Example |
|---|---|
| needed | "Preheat the oven to 180 °C" |
| one of | "in a blender or food processor"; also "purée the soup", which names no machine |
| optional | "if desired, use a stick blender", "a wok or frying pan" |
| none | The steps name no special tool. That is something else than not known: 7 recipes have no steps we can read |

2,332 recipes name a tool. **How often is it right?** Checked by reading whole recipes, random ones, each time new ones. A recipe is only right when every tool is right and none is missing.

| Round | Right | What was wrong |
|---|---|---|
| 1 | 44 of 50 | Two ways in one recipe, a tool only named in the title, "deep pan of oil" |
| 2 | 40 of 50 | "Grind" and "pound" without a machine, "alternatively" in the middle of a sentence, "cast-iron skillet" |
| 3 | 43 of 50 | "A wok or pan" and later "the wok" |
| 4 | **49 of 50** | "You may want to do this with a mixer" |

After each round the causes were repaired, so only round 4 says something about the reader of now. The one mistake of round 4 is repaired too, and that repair was not measured again. With 50 recipes the real number can lie between about 89% and 100%, and the four rounds together suggest: do not count on 98%.
The AI did the checking, no person. Do it yourself: `.venv/bin/python tools/sample_tools.py 7 50` (7 is any number you like).

Known limits: "grill" can mean a grill pan or the grill in an oven; the word alone does not tell. "Bake" counts as an oven. Lists inside a step are not read.

### Effort

`engine/effort.py` gives 0, 1 or 2 points for each of three things. 0 or 1 is easy, 2 or 3 some work, 4 or more a project.

| | 1 point from | 2 points from |
|---|---|---|
| Steps (or half the sentences, when the steps are long) | 7 | 12 |
| Techniques | 6 | 8 |
| Time | more than 1 hour | more than 2½ hours |

2,787 are easy, 1,083 some work, 390 a project, 7 not known. The borders are our choice, not science. For most recipes the time is not known; then the longest single step counts, and the reason says "time not known".

### Filters

`app/logic/filters.py`. Each filter says yes, no or unknown for a dish, with the reason. Only yes is shown. For each filter you get how many dishes it hides by itself, "no" apart from "unknown".
The search leaves out 624 of the 4,267 recipes before any filter, because we understand too little of them. That was so already.

One model: a filter is a field in `Wish` and a method with `@filter` above it, that gives yes, no or unknown with a reason. Counting, hiding and explaining are the same for all, and a test fails when one of the two is missing.

| Filter | Yes means | Not known |
|---|---|---|
| cuisine | the recipe names one of them, or one in that region or continent | it names no cuisine |
| allergies | we found nothing. That is no proof and never "free from", and the reason says so. Food from a factory gives "check the label: bacon" | one line that we do not fully understand |
| without | no line names it, or something made from it | one line that we do not understand at all |
| per_serving | energy, protein, carbohydrate, fat and fibre are within your numbers | we cannot count the dish, or a missing food could change the answer |
| per_100 | the same, in 100 g of the dish | the same, or we do not know what the dish weighs |
| of_day | one serving has at least 15, 50 or 100% of what you need in a day, or more than 100% | the same |

`Wish.maybe` names the filters of which you also want to see the unknown dishes; never allergies. `count` gives only the numbers, for many wishes at once: the search and each filter remember their last answers, so a slider costs one filter and not all of them.

**Quick picks** keep only the filters you ticked, or else what differs from Me; the other filters stay as they are on the screen. Allergies and tools always come from Me, so an old quick pick cannot hide a new allergy. A choice that no longer exists is left out and named.

### Nutrition in one serving

`engine/portion.py` counts it, `python3 -m pipeline build` does that once for every recipe and keeps it in `recipe_serving` and `recipe_nutrition`. The goal of a day is EFSA's, from `knowledge/weekly-goals.yaml`, by your sex and age; what we do not know of you gives the highest amount.

- **The whole dish:** a recipe that does not say for how many people it is gets the numbers of the whole dish, in `Counted.whole`. `Counted.amounts` stays empty, so nothing can show them as one serving or next to a day. `pieces` and `piece` say "12 muffins" when `data/fill/servings.csv` knows it. We never guess for how many people.
- **When there are no numbers:** a heavy food has no weight, fewer than half of the foods that matter have one (salt, nutmeg and water do not matter), what we can weigh is under 50 kcal, or it is more than 20,000 kcal in one dish. The reason is kept.
- **Beside the dish:** rice "to serve", something optional, flour for the board. Without an amount they do not stop the numbers, but they are named as missing. A line without a weight can be 25 g when it is a spoon or a garnish, and 150 g when it is not ("3 avocados").
- **Per 100 g, the standard:** `filters.per_100(recipe)`. "For 4 people" is often wrong, 100 g is not. It is 100 g of all ingredients together, as they go in, with the water that pasta or rice takes up and without what meat loses in the pan where a table says it.
    - Water that cooks away is not taken off, because no recipe says how much. So 100 g on your plate can have a little more, and of a sauce that is boiled down much more.
    - Not in it: oil to fry in, and what is "to serve" or optional without an amount.
    - No numbers per 100 g when water or stock has no amount, when we do not know how dry rice or beans are cooked, when a marinade, a brine or what stays in the sieve is thrown away, or when more than 20% of the weight can be missing.
    - `Weighed.unweighed` is what can be missing at most, in grams: a can without a size 500, "3 of something" 150 each, a spoon 25. With a food missing the real number can be more or less, so the filter uses the least it can be: a sure yes for "at least", never a sure yes for "at most".
- **A doubtful portion:** `Counted.doubt`. One serving over 1,000 kcal (half of the 2,000 for a day on the EU food label) or over 1 kg. The numbers stay, with that sentence. The filters `per_serving` and `of_day` then say unknown, so no dish is chosen or left out by a wrong portion.
- **Who gives how much:** `filters.breakdown(recipe, nutrient)`. The parts add up to the total; a test does that for every recipe.
- **When a number is not complete:** the foods without a number are named, and the real amount is "at least" this. So 20 g of protein with the egg missing is a sure yes for "at least 20", and unknown for "at most 30".
- **Cooking:** `engine/heat.py` reads per food how it is cooked, from the steps, by fixed rules: "fry the onion, add the carrots, simmer" = both simmered. The amount of the raw food is then multiplied by the share that is left, from `data/fill/cooking.csv`.
    - Water thrown away is not the same as a soup. "Thrown away" only when the recipe says so, or for pasta boiled by itself.
    - Cooked twice counts once: the way with the water thrown away, else the last way.
    - Never twice: a number that was measured in cooked or tinned food stays as it is. So does food that goes in cooked.
    - No way found, no number in the table: counted raw, and `Gives.why` says so. Protein, fat, carbohydrate, fibre and vitamin D are never changed, because the tables say nothing about them.
    - Wine and beer keep all their alcohol here: that is too high, and not solved yet.
    - It is rough. Claude read about 140 foods in 40 recipes next to their steps: about 1 in 8 was wrong before the last repairs, and about 1 in 4 not found. Nobody else checked it.
- **A doubtful line with a big weight:** "1 package (482 g) beef tips with gravy" is not some gravy. The line is always named, and when it is a quarter of the dish or more (and no vegetable or fruit) there are no numbers.
- **One normal portion:** `filters.normal_portion(recipe)`, such as "a bowl of soup", 350 g, for a dish that does not say for how many people it is. It uses the same weight as the numbers per 100 g, so also the water has one. Else it is None: half a weight gives a wrong bowl.
- **What it leaves out:** the bones and shells. Mussels in the shell count for 32%, the British "edible proportion"; "100 g mussels" does not say if the shells are on, so it is not known.

### For the recipe page

- **Bars:** `goals.shares`, one serving next to a day and a week of seven days.
- **Make it yourself:** `engine/homemade.py`. 163 ingredients have 261 recipes; about 1,780 recipes use one of those. 184 have the same name, 77 nearly. By name alone, so a few pairs that are something else are listed by hand in that file. There is no recipe for butter.
- **Pans and trays that matter:** the words are in `engine/vessels.yaml`, read in the same way as the tools. 1,390 recipes name one.

### Search in the ingredients

`app/logic/foods.py`: "the most iron per 100 g". The filters are at least and at most of any nutrient, group, season, at home, diet, allergies, and numbers known or not. They answer yes, no or not known, as with the dishes, and what is not known is counted.

- **Raw or cooked:** the numbers are of the food as you buy it, or only of cooked food with `state='cooked'`. Every hit says its state and the name of the food in the table.
- **Per 100 g or per normal portion:** the portions come from `knowledge/portions.yaml`. No portion known = not known, never a guess.
- **Dried herbs** are at the top for iron, with the sentence "you eat little of it: a teaspoon, dried is 1 g".
- **Borrowed numbers** do not count here: a red onion with the numbers of an onion has none of its own.
- **Season:** we know it for 25 ingredients only. The others are "not known", not "out of season".

### Map

`engine/cuisines.py`, `world_map`. Countries and regions follow the [list of the United Nations](https://unstats.un.org/unsd/methodology/m49/overview/), in [cuisine-places.yaml](../knowledge/cuisine-places.yaml). 2,108 recipes name no cuisine and are not on it.

## How far I read the sources

Read in the source itself, in part: MUHAI, action graph, Bikakis, Corel, Cooklang, the front page of Recipe Grid and the Tandoor code. Only
summaries or articles: FoodOn, FoodKG, Taaable, Chef Watson. For section 5: parts of the papers on ratings, taste sums, ingredient names, 22 regions and
fingerprints; only the summary of the 2020 review and RecipeDB; the catalogue page of the Dutch taste database. "I found nobody" means: not in these searches. It is no proof that it does not
exist. Earlier findings about similar apps are in [04](04-what-others-built.md).
