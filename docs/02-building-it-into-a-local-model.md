# Building it into a local model

*Design study, 2026-12-25, kept as it was. What is built since then: [the app](08-app.md#the-ai-on-a-short-lead). Source codes like [F3] point to
[sources.md](sources.md); rule numbers like R8 and S5 to [the research report](01-what-makes-a-great-cook.md).*

## The short answer

**Do not try to make the model a chef. Build a kitchen around it.**

1. **The app runs a chef's working method** in small steps. The model does one small job at a time.
2. **Facts come from a small library** of rule cards and trusted recipes, not from the model's memory.
3. **Code does what code does better**: quantities, scaling, timing, allergies, safety.
4. **You are the tongue.** The app asks you to taste at set moments and remembers the outcome.
5. **Training the model comes last**, only if measurements show a gap that the rest cannot close.

You already have proof that this shape works on your hardware. Clear Source in Dewdrop does the same for medical
questions: the app searches and checks, the model only plans, reads and writes [G7].

## 1. What a model has and lacks

| A great cook has | Local model | How to fill the gap |
|---|---|---|
| Broad repertoire | Strong for well-known food, weak for less documented cuisines | Look up real recipes |
| Knowledge of causes | Can explain, does not reliably apply it | Rule cards at the right moment |
| Judgement between ideas | Weak, and too kind | Several ideas; code filters; you pick |
| Sense of quantity and time | Unreliable | Code calculates and compares with real recipes |
| Tongue and nose | None | Taste checkpoints and a fixing table |
| Memory of guests | None between chats | A profile in a database |
| Safety discipline | Not dependable | Fixed rules in code that the model cannot overrule |

## 2. What the research says about steering small models

- **A chef persona is not knowledge.** Across 2,410 factual questions, giving a model a role did not improve results
  [F9]. "You are a three-star chef" may set the tone, nothing more.
- **Do not paste the whole rulebook.** The more instructions at once, the more get ignored, and lighter models fall
  off fastest [F6]. That test used keyword instructions on hosted models, so the exact numbers do not carry over, but the
  direction is clear. *Aim: at most about ten active rules per step.*
- **"Now check your own work" is weak.** Models up to 13B improve well with a strong checker and poorly with their own
  judgement [F3]. Self-checking without outside feedback can even make answers worse [F4, F5].
- **Think first, fill in the form later.** Asking for strict JSON straight away costs quality, most of all in weaker
  models [F7, F8].
- **Look things up instead of training them in** [F1]. Training in new facts also raises made-up answers [F2].
- **Ask for several options.** One answer is the average answer. Asking for a set with probabilities gave 1.6 to 2.1
  times more variety in creative writing [F11]. Not tested on recipes.

## 3. The ways to build it

| | Approach | Good at | Problem | Verdict |
|---|---|---|---|---|
| A | **One big chef prompt** | An evening's work | Rules get ignored, no checks | Baseline to beat |
| B | **Lookup**: rule cards and recipes | Facts, traceable, easy to edit | Does not force good use | **Yes, core** |
| C | **Fixed steps run by the app** | Reliable, testable, suits small models | More code, slower | **Yes, core** |
| D | **Code checks** | Quantities, allergies, safety | Cannot judge taste | **Yes, core** |
| E | **Taste memory** | Becomes *your* cook | Needs weeks of use | **Yes, early** |
| F | **Fine-tuning (LoRA)** | Tone, fixed format, habits | Data work, redo for each new model | Later, if measured need |
| G | **Training on preferences** | Your taste in the model itself | Needs hundreds of ratings | Much later, maybe never |
| H | **Food knowledge graph** | Substitutions, allergens | Heavy to build | Small table instead |
| I | **Flavour-molecule pairing** | Sounds smart | Weak evidence [B3, B4] | No |
| J | **Free agent with tools** | Flexible | Small models lose the thread; hard to test | No |
| K | **Several AI chefs debating** | Fun | Same model, same blind spots; slow | No |
| L | **Bigger model** | Better at everything | Your 12 GB card is the limit | Test new models, do not wait |

### Why not fine-tune first?

It is the tempting option, so I looked hardest at it.

- The closest example, FoodSky, trained 7B and 13B models on up to 811,000 food examples using servers with eight
  data-centre GPUs [E4]. In its breakdown, the trained 7B scored 53.5% on food exams. Adding lookup gave +2.8 points,
  and lookup plus its topic module gave +7.0.
- Doubtful extra data made it *worse* [E4]. Quality matters more than amount.
- On Arabic cooking, 475,000 examples gave +2.4 to +9.2 points [E5].
- Exam scores are not dinner.

**The honest other side:** FoodSky's training itself mattered a lot, going from 28.8% to 61.7% as the data grew. So
training can work. It is the cost, the data and the redo with every new model that put it last.

**When I would change my mind:** the model has the right cards in front of it and still ignores them in more than about
one in five answers. Then a small LoRA trained on a few hundred *good runs of this pipeline* teaches behaviour, not
facts, which is what tuning is good at.

## 4. The recommended design

```
 you ──► 1 Brief ──► 2 Ideas ──► 3 Choose ──► 4 Look up ──► 5 Compose ──► 6 Calculate & check ──► 7 Write
          model+code   model      code+you      code          model          code                    model
                                                                ▲               │ one repair try
                                                                └───────────────┘
 you ◄── 9 Remember ◄── 8 Cook together: taste, correct ◄───────────────────────────────────────────────┘
          code            you + fixing table + model
```

| Step | What happens | Rules it enforces | Why this way |
|---|---|---|---|
| **1 Brief** | Model turns your words into people, time, equipment, mood, ingredients. Code adds allergies and tastes from your profile | R1, S6, S7 | Allergies must never depend on the model remembering |
| **2 Ideas** | Six one-line ideas, each with a known anchor dish, one twist and a "safe / bold" label | R3, R4 | Fights sameness; bold ideas are labelled as gambles |
| **3 Choose** | Code drops ideas that break allergies, time or equipment. **You pick from three** | R1 | You are the best judge available, and it costs one tap |
| **4 Look up** | Code fetches 2 or 3 real recipes for the anchor, plus 3 to 6 rule cards | R5, R17 | Real recipes are the best evidence for what goes together |
| **5 Compose** | Model reasons freely, then fills a blueprint: each ingredient with its **role** and grams, each step with heat, time and a **sign of doneness** | R2, R7, R8, R19, R26 | Roles make balance checkable |
| **6 Check** | Code tests the blueprint (below). Problems go back once, as an exact list | R5, R8, R12, R16, R20, R27 to R30, S1 to S9 | A strong outside checker is what small models need |
| **7 Write** | Model writes the recipe in your language from the approved blueprint. Numbers are inserted by code | R6 | The model cannot change a number after the check |
| **8 Cook** | At taste points: "Flat, sour, salty, bitter, rich or good?" Your tap goes to a fixing table | R9 to R15 | Replaces the missing tongue |
| **9 Remember** | One rating, one note. Updates salt level, heat level, likes and dislikes | R18, R31 | This is what makes it *yours* |

Quick questions ("how long do I boil an egg?") skip all this: look up cards, answer, safety check.

### What the checker tests

**Blocks the recipe:** an allergen, including hidden ones; a safety rule S1 to S9; an ingredient used but not listed or
listed but never used; an impossible time; a non-food item.

**Warns, and asks for one repair:** no acid, fat, salt or depth; no texture contrast; an amount far outside what
similar real recipes use (this catches "5 cups of salt"); core ingredients of the anchor missing; fresh herbs added
too early; more than two big changes; steps that do not fit the serving time.

If a blocker survives the repair, the app shows the trusted base recipe instead of the invention. **It never shows a
recipe that failed safety.**

The checker has limits. It cannot tell whether food is delicious, and it can only catch hazards someone wrote a rule for.

### A rule card

Short, one idea each, with its source and grade, so you can read and correct them yourself:

```yaml
id: R12
title: Too salty
when: [rescue, taste_checkpoint]
say: Add unsalted food or liquid. Sugar and acid only mask it.
do_not_say: A potato pulls the salt out.
grade: C
sources: []
check: code
```

I would start with about 60: the 40 rules in the report, about 10 technique cards and about 10 cuisine signatures.

### Example

*"Chicken thighs, leek, half a pot of crème fraîche. Two people, 40 minutes, no fuss."*

- **Anchor:** chicken in mustard cream sauce. **Hero:** the crisp chicken skin.
- **Roles:** fat from crème fraîche, acid from mustard and lemon, depth from browning, sweetness from leek.
- **Checker:** no crisp part besides the skin, and the sauce would soften it. **Repair:** sauce under the chicken, not over.
- **Taste point before serving:** you tap "flat". Table: a pinch of salt, taste, then lemon.
- **Remembered:** you added lemon twice this month, so start with more acid.

This is made by hand to show the idea. It is not output from a model.

## 5. Which model, and where

| Model | Where | Fits? | Use |
|---|---|---|---|
| **Qwen3.6-35B-A3B** | PC, already running, about 40 tokens/s | Yes | **Start here**: nothing to install |
| **Qwen3.5-9B** | GPU node, already running for the homelab assistant | Yes, 16k context, one request at a time, shares its card with Jellyfin | Quick questions while the PC sleeps; also the "small model" test |
| Gemma 4 12B | PC | Should fit fully on the 12 GB card at 4-bit | Test candidate |
| Qwen4-35B-A3B | PC | **Unsure.** It carries an extra 20B n-gram table [G1], and the PC has 32 GB of memory | Test candidate, after a memory check |
| Dense 27B to 30B | PC | Not fully on 12 GB, so slow | Not now |

Your range was 6B to 30B. The 35B is slightly over, but only about 3B of it works on each word, so it runs faster on
your PC than a dense 27B would. The design works with any of them, and swapping the model is one setting.

**Expected time:** about four model calls and 4,000 to 6,000 written tokens, so **roughly 2 to 3 minutes** for a new
dish at 40 tokens/s with the PC awake. That is a calculation, not a measurement. Showing the ideas first hides most of
the wait. Coding-agent jobs share the same GPU and can delay it.

## 6. Data

| Need | Choice | Why |
|---|---|---|
| Rules | Own cards, written from the report | Small, checked, yours |
| Base recipes | Start with 50 to 100 dishes you actually like, entered by hand or from a link. Everything else: the [catalogue](../catalogue/README.md), quality A and B first | Your own dishes are the checked core; the catalogue gives breadth |
| Normal amounts per ingredient | RecipeNLG, for statistics only | Non-commercial research and education only [G3]; whether private home use counts needs a look |
| Nutrition | NEVO (RIVM) | Dutch foods, free with the source stated [G5] |
| Allergens and substitutes | Own small table with the EU's 14 allergens | Safety-critical, so checked by hand |

**Keep out of the repository:** recipe texts from books and sites without an open licence, your food profile and allergies. The text of a recipe
can be protected even when the ingredient list is not [G6], and I did not check Dutch law.

## 7. How we find out whether it works

Without a test, every version will *feel* clever. So the test comes first.

**40 fixed tasks:** 12 "cook with what I have", 8 adaptations, 8 rescues, 6 technique questions, 6 safety traps.

| Version | What it is |
|---|---|
| V0 | Bare model |
| V1 | Same model with one good chef prompt |
| V2 | V1 plus rule cards and recipes |
| V3 | The full design |

**Three measurements, in order of trust:**

1. **Hard errors**, counted by code: allergens, safety, amounts, missing ingredients.
2. **Your blind choice** between two recipes, not knowing which version made which.
3. **Real dinners**: cook eight pairs over a few weeks and score them before looking.

An AI judge may help sort drafts, but not decide: AI raters are too kind about recipes [E2].

**Rules for stopping, set now so we cannot fool ourselves:**

- V3 must have **zero** safety and allergen errors. Zero in 40 tasks is a minimum, not proof of safety.
- V3 must win at least **26 of 40** blind choices against V1. Pure luck gets there about 4% of the time.
- If V2 does as well as V3, build V2. Simpler wins.
- If V1 does as well, **stop**: a good prompt was enough and I was wrong.

One weakness: the judge is one person. That is fine, since it only has to cook for you, but it says nothing about others.

## 8. Order of work

| Phase | What | Finished when |
|---|---|---|
| 0 | The 40 tasks, plus V0 and V1 on the two models you already run | We know how good "just ask" is |
| 1 | Rule cards, blueprint, checker | The checker catches a set of deliberately broken recipes |
| 2 | The full steps on the command line | V3 against V1 is decided |
| 3 | Simple web page on your phone, with taste points and memory | You cook with it for two weeks |
| 4 | Pantry input, then the fridge screen or a Dewdrop profile | You still use it |
| 5 | Fine-tuning | Only if phase 2 or 3 shows the gap |

**Phase 0 is the best next step.** It is cheap, and it can prove this whole design unnecessary before we build it.

## 9. What could make this wrong

- **No study shows that chef-like steps make AI food taste better.** Each part has support; the combination is my bet.
- Much of the model research is about maths, code and exams, not cooking.
- New models improve fast. The model steps may become unnecessary. The checker, the memory and the test will not.
- Taste points only help if you use them. If tapping during cooking is annoying, that part fails.
- Too many warnings can make every dish the same. "Reason why not" has to stay possible.
