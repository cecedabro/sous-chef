# What makes a great cook

*Research report, 2026-12-25. Source codes like [A1] point to [sources.md](sources.md).
Part 2, [building it into a local model](02-building-it-into-a-local-model.md), uses the rule numbers from this file.*

## The short answer

A great cook is not someone who knows the most recipes. A great cook does five things well:

1. **Understands causes**: knows why a step works, so can change it safely.
2. **Builds on a known base**: starts from a proven dish or formula and changes a few things on purpose.
3. **Balances by role**: every ingredient has a job (salt, fat, acid, savoury depth, crunch, freshness).
4. **Tastes and corrects** all the way through.
5. **Cooks for someone**: this person, this evening, this kitchen.

A language model already has a lot of recipe knowledge. It is weak at 1 and 3, sloppy with quantities, and cannot
do 4 at all. It only does 5 if the software remembers you. So the way to a good AI cook is not mainly "more recipes".
It is **a chef's working method around the model, facts it can look up, checks it cannot skip, and you as the tongue**.

## How sure am I?

Cooking advice mixes science, craft and folklore, so every rule has a grade:

| Grade | Meaning |
|---|---|
| **A** | Tested in experiments, more than one source, or an official safety rule |
| **B** | Some evidence: one study, a small test, or a pattern in data |
| **C** | Craft consensus: widely taught, but I found no test. Includes my own general cooking knowledge, not looked up |
| **D** | Disputed, or only true sometimes |

The research on chefs is thin: small groups, mostly interviews, mostly fine dining. I found no controlled study of how
expert and home cooks think differently. The picture below is the best fit I could make, not settled science.

---

## 1. What successful dishes have in common

The most useful study I found is Dutch [A1]. Eighteen well-known chefs described 63 of their most successful dishes.
Six features appeared in at least 80% of them:

1. The name and look match what you then taste.
2. An appetising smell that fits the food.
3. Good balance of flavours for that kind of dish.
4. Savoury depth (umami).
5. A mix of hard and soft textures.
6. High flavour richness.

Then a Michelin-star chef made three dishes with all six, plus two variants of each with something left out. Guests
preferred the full version each time: 8.2 against 7.4 and 6.4 (prawn), 8.0 against 7.3 and 7.0 (turbot), 8.2 against
6.6 and 6.3 (beef).

The beef test is instructive. Same main ingredients, but the fillet was poached instead of fried. It lost the
crust, the roasted smell and the bite, and the score dropped by almost two points. **Technique, not the ingredient
list, made the difference.**

**Be critical of it:** only 26 tasters, all experienced restaurant guests, one chef, and more than one thing changed
between versions. The authors themselves say "richness" may be a fine-dining bias. A good tomato salad does not need
to be complex.

A Japanese study [A2] of 54 new dishes found ten factors, and several match: balance, good pairing of main and side
ingredients, texture. But its chefs put **the main ingredient's own flavour** first, and listed "not too rich" as a
success factor. That directly contradicts factor 6 above.

> **My reading:** balance, texture contrast, smell and matching expectations hold across both. Richness is a matter
> of style. So "how rich, how light" should be a setting for the assistant, not a rule.

## 2. How chefs think

**Fast loop between idea and judgement.** Interviews with top chefs describe intuition as a quick back-and-forth
between having an idea and judging it, before anything is cooked [A3]. One chef's famous dish started with
crayfish that happened to be stored next to sweetbreads. The accident gave the idea; experience recognised that it was good.

**Then real testing.** Michelin chefs' development is described in seven steps: idea, screening, trial and error,
concept, final test, training, launch [A4]. Most ideas die early.

**A personal standard.** The Roca brothers judge ideas against their own written set of values: wine, smell, balance,
tradition [A3]. Good chefs do not ask "is this good?" but "is this good *for us*?".

**Much of it is not in words.** Know-how is learned by doing, watching and tasting [A5]. This is the hard limit for a
text model: the part of cooking that was never written down is missing from its training.

### The thinking process, as steps

This is my synthesis of the sources and common kitchen practice (grade C as a whole):

| Step | The question a good cook asks | Typical beginner mistake |
|---|---|---|
| 1. Read the situation | Who eats, how hungry, how much time, what must be used up? | Picks a recipe first |
| 2. Choose a hero | What is the best ingredient I have, and what does it need? | Five heroes on one plate |
| 3. Choose an anchor | Which known dish or formula is this closest to? | Invents from nothing |
| 4. Choose the technique | What does this cut or vegetable need: fast and hot, or slow and wet? | Same heat for everything |
| 5. Fill the roles | Where do salt, fat, acid, depth, crunch and freshness come from? | Adds more spices instead |
| 6. Edit | What can I remove? | Keeps adding |
| 7. Plan backwards | What must be ready last, and what can wait? | Everything done at different times |
| 8. Cook by signs | What should I see, hear, smell and feel now? | Follows the clock only |
| 9. Taste and correct | What is missing: salt, acid, fat, sweetness, time? | Tastes once, at the end |
| 10. Remember | What would I change next time? | Starts from zero again |

## 3. How flavours combine

### What holds up

- **Tastes change each other** [B5, A6]. Mixing them usually lowers each one, which is why balance works at all.
  How it works out depends on the strength, not only on which tastes you mix.
- **Salt does more than make things salty.** It suppresses bitterness, and that lets other flavours through [B6].
- **A little salt can lift sweetness; a lot suppresses it** [A6].
- **Cuisines have signatures.** Tomato, garlic and olive oil reads as Italian; soy sauce, rice wine and ginger as
  Chinese [A6, B8]. A familiar signature also makes an unfamiliar food easier to accept [A6].
- **Variety within unity.** People enjoy as much variety as possible while the whole still feels like one thing [A6].
  And pleasure in one taste or texture fades as you eat it [A6], so contrast keeps the last bite interesting.
- **Flavour comes in layers.** Citrus and fresh herbs hit first and fade fast, so they go in last; deeper notes form
  the base [A6].

### What does not hold up

**"Foods that share flavour molecules go well together."** Popular, scientific-sounding and unreliable. Western
recipes do tend to share compounds, but East Asian recipes avoid it [B1] and Indian cuisines do the opposite [B2]. A
later study found it mostly reflects trivial pairs of near-identical ingredients, and that *what people actually cook
together* predicts much better [B3]. A review of food and drink pairing concludes the theory does not reliably
predict good combinations [B4].

> **For our design:** do not build the assistant on a flavour-molecule database. Use real recipes as the evidence for
> what goes together.

**"Umami boosts all other flavours."** Too simple. In a controlled test with trained tasters, umami did not raise
sweet, salty, sour or bitter; those tastes suppressed *umami* [B7]. Klosse's review says MSG raises saltiness [A1]. The
test used plain solutions at equal strength, not food, so both can be partly right. Use umami for depth, and do not
promise it will fix a flat dish.

### Five ways to pair

From the pairing review [B4], put in kitchen terms:

| Way | Idea | Example (mine) |
|---|---|---|
| Similar | Same family, safe | Mushroom with thyme and brown butter |
| Contrast | Opposites that keep each other in check | Fatty pork with sharp pickles |
| Harmony | Different, but blending into one | Tomato, basil, olive oil |
| Emergence | Together something new, hard to predict | Sweet and fishy notes in a good fish sauce caramel |
| Modulation | One tames or lifts the other | Salt on grapefruit |

Similar and contrast can be reasoned about. Emergence has to be tasted, so an AI should label such ideas as a gamble.

## 4. How recipes are built and changed

**A recipe is a formula plus choices.** Ruhlman's ratios [C2] and Bittman's base-plus-variations grids [C3] are the
same insight: learn the structure, then vary. The ratios are starting points and even experts disagree (one reviewer
uses 1:1 for roux where Ruhlman uses 3:2).

| Formula | Starting ratio (by weight unless noted) | Source |
|---|---|---|
| Bread | 5 flour : 3 water | [C2] |
| Fresh pasta | 3 flour : 2 egg | [C2] |
| Vinaigrette | 3 oil : 1 vinegar (by volume), often sharper to taste | [C2] |
| Custard | 2 liquid : 1 egg | [C2] |
| Roux | 3:2 or 1:1 between flour and fat, disputed | [C2]; check which way round before using it |

**Three kinds of change, from safe to risky** (grade C):

1. **Swap within a role.** Lemon for vinegar, hazelnut for walnut. Usually fine.
2. **Swap the technique or main ingredient.** Everything downstream changes: time, liquid, salt.
3. **Swap something structural in baking.** Egg, flour, sugar and fat hold the thing up. Never treat as a flavour swap.

**To substitute, ask what job the ingredient does.** Buttermilk is acid, liquid, fat and tang. A good swap covers the
jobs that matter in *this* dish. Even specially trained models matched the exact expected substitute first in only
about 22% of cases [E7], partly because there are many right answers.

**Adapting across cuisines: keep the core.** When people adapt a dish they keep nearly all of its core ingredients and
change things around them. Models do the reverse: they lose the core and drift to onion, garlic, salt, pepper, oil,
sugar and flour [E1]. This is the clearest measured difference between human and AI cooking that I found.

---

## 5. The rulebook

Numbered so the software can refer to them. "Check" says who can verify it: **code**, the **model**, or **you**.

### Planning

| # | Rule | Grade | Check |
|---|---|---|---|
| R1 | Start from the eater, the time and what must be used up, not from a recipe | C | code |
| R2 | One hero per dish; everything else supports it | B [A2] | model |
| R3 | Anchor every new idea to a known dish or formula and name it | C | code |
| R4 | Change at most one or two big things at a time | C | code |
| R5 | When adapting a dish, keep its core ingredients and technique | B [E1] | code |
| R6 | The name must promise what the plate delivers | B [A1] | model |
| R7 | Edit: if an ingredient has no job, remove it | C | code |

### Balance

| # | Rule | Grade | Check |
|---|---|---|---|
| R8 | Give every savoury dish a source of salt, fat, acid and depth, or a reason why not | B [A1, C1] | code |
| R9 | Season in stages and finish by tasting | C | you |
| R10 | Flat? Try salt first in small steps, then acid | C | you |
| R11 | Too bitter: a little salt, or some sweetness or fat | A for salt [B6], C for the rest | you |
| R12 | Too salty: add more unsalted food or liquid. Sugar and acid only mask it; a potato is no magic fix | C | code |
| R13 | Too sour: a little sweetness or fat | C | you |
| R14 | Too hot: dairy, fat, sweetness, or more volume | C | you |
| R15 | Too rich: acid, freshness, bitterness or crunch | C | you |
| R16 | Put fragile flavours in last (citrus, fresh herbs, good oil) | B [A6] | code |
| R17 | Pick one cuisine signature per dish; mix two only on purpose | B [A6, B8] | model |
| R18 | Preferred salt is personal and shifts with habit | B [B9] | you |

On R18: in one study people liked cream soup at about 0.7% salt, and at about 0.3% after months of eating less salt
[B9]. So there is no single right number. Start low, let the cook adjust, and remember the result.

### Texture and heat

| # | Rule | Grade | Check |
|---|---|---|---|
| R19 | Include something crisp or firm next to something soft | B [A1, A6] | code |
| R20 | Add crisp things at the last moment | C | code |
| R21 | Browning needs a hot, **dry** surface; it becomes fast around 140 to 165 °C and still happens slowly below that | B [C7] | model |
| R22 | So: pat dry, hot pan, do not crowd | C | code |
| R23 | Tender cuts: fast, to a core temperature. Tough cuts: long and moist | B [C5, C6] | code |
| R24 | Collagen starts to dissolve around 70 °C and needs hours; hotter is faster | B [C5, C6] | code |
| R25 | A thermometer beats time per kilo | C | code |
| R26 | Give a sign of doneness for every step, not only minutes | C | code |

### Process

| # | Rule | Grade | Check |
|---|---|---|---|
| R27 | Plan backwards from serving time | C | code |
| R28 | Prepare ingredients before the heat goes on, when the cooking is fast | C | code |
| R29 | Weigh for baking; scale by weight | C | code |
| R30 | Seasoning, time and pan size do not scale in a straight line | C | code |
| R31 | Write down what you changed and how it was | C | code |

### Safety: hard limits, never up to the model

| # | Rule | Grade | Check |
|---|---|---|---|
| S1 | Fridge at 4 °C; throw away perishable food left out for more than 2 hours | A [D1] | code |
| S2 | Eat leftovers within 2 days, reheated until steaming hot | A [D1] | code |
| S3 | Cook meat, chicken, eggs, fish and shellfish through, as the Voedingscentrum advises. Rare or raw is a separate, deliberate choice, never for vulnerable people | A [D1] | code |
| S4 | Cool rice quickly; slowly cooled or warm-held rice can hold a toxin that reheating does not destroy | A [D2] | code |
| S5 | No garlic or herbs in oil kept at room temperature: botulism risk | A [D4] | code |
| S6 | Allergies are absolute, including hidden sources (soy sauce often contains wheat) | A | code |
| S7 | Pregnancy: no raw meat, raw-milk cheese, smoked fish or raw sprouts unless heated through | A [D1] | code |
| S8 | No improvised canning, curing, fermenting or foraging. Only tested recipes from a trusted source | C | code |
| S9 | Only food goes into food | A [D5] | code |

**Core temperatures are deliberately missing.** Commonly quoted values are 74 °C for poultry, 71 °C for minced meat and
63 °C plus a rest for whole cuts (US), but I could not open the official chart [D3], and found no readable Dutch
figure. Check these at the source before they go into code.

### Myths to keep out of the assistant

| Claim | What the evidence says |
|---|---|
| Searing seals in juices | No. It adds flavour through browning [C4] |
| Alcohol cooks off completely | No. Cooking articles report up to half left after 20 minutes or less, and about 5% even after very long simmering [C4, and similar articles]. Matters for children, pregnancy and people who avoid alcohol |
| Marinades soak deep into meat | Mostly surface only, according to several cooking sites (no study found). Salt is the exception: brining works over hours [C5] |
| Pasta needs a huge pot of water | No. Half the usual amount works if you stir [C4] |
| Foods sharing molecules match | Not a reliable rule, see section 3 |
| More ingredients means more flavour | I found nothing to support it, and R2 and R7 point the other way |

---

## 6. What AI cooks get right and wrong

**Encouraging**

- AI-designed burgers matched or beat a Big Mac in a blind restaurant test with 101 people [E11]. But the design space
  was narrow, chefs cooked them, and a Big Mac is a modest bar.
- Computer-made salads were well received by 62 tasters, but the best scored 3.72 against 4.06 for the *worst* human
  one and 4.56 for the best [E10]. Most useful lesson: random combinations plus a good **ranking** step already gave
  decent results. Choosing matters more than inventing.

**The weak spots**

| Weakness | Evidence |
|---|---|
| Nonsense quantities that read fluently | An older, small model gave amounts like "5 cups of salt", although its text similarity scores were around 0.9 [E8] |
| Good text, weak underlying process | Recipes read well, but the steps hang together poorly when turned into a structure [E14] |
| Everything drifts to the average | Generic ingredients; asking for "creative" barely changes the result [E1] |
| The same few ideas again and again | Seen within one model and across different models [F10] |
| Wrong origins | 15 to 50% errors in naming a dish's country [E1] |
| Too kind as a judge | AI raters and non-expert humans both score generously [E2] |
| Unsafe when pushed | About 25% of deliberately harmful food questions got through on average, across twelve models [D6] |

The last figure is about people *trying* to get bad advice, not normal home use. For home use the realistic danger is
an innocent mistake, such as garlic oil on the counter.

## 7. So what would "the ultimate cook" be?

There is no single best chef, because liking is personal and learned. For one household, the best cook is the one that:

- suggests things you had not thought of, but that fit you;
- is right about quantities, times and safety every time;
- explains why, so you get better too;
- asks you to taste at the right moments and knows what to do with your answer;
- remembers.

Restaurant chefs beat an AI on the tongue and the hands, and will keep doing so. An AI can beat most of them on two
things: endless patience, and a perfect memory of *your* taste. That is where I would aim.

**Next:** [how to build this into a local model](02-building-it-into-a-local-model.md).
