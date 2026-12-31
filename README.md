# Sous-chef

A kitchen app for the phone and the laptop. It knows what you have at home, finds real recipes for it, takes you through the cooking one step at a time, and shows where every fact comes from.

**Status, 31 December 2026: version 0.16.0.** It runs at home on a small home server. It is made for one household and its friends, not as a product. The AI helper is built, but not connected to a real model yet: everything below works with plain code.

![Cook, and the filter, on a phone](mockup/journey/28-the-filter-with-four-parts/phone.png)

## What it does

| | |
|---|---|
| **Kitchen** | What you have, and whether that is enough, medium, low or gone. What must be used first stands on top. You type "3 uien" or "500 g gehakt" and it understands |
| **Cook** | 4,677 recipes, 568 of them in Dutch. Sorted by what you have at home. Filter on time, diet, effort, cuisine, tools, allergies and nutrition per 100 g, with the number of dishes behind most choices |
| **Recipe** | What you still need first, with one button to put it on the shopping list. More or fewer people, Celsius and grams, safety, nutrition and where those numbers come from |
| **Cooking** | One step at a time in big letters, with the food for that step, a timer and the safe temperature. It remembers where you were |
| **Shop** | What you plan to cook, and the list for it in the order of a shop |
| **Learn** | 1,734 ingredients: what goes with them, how to choose and keep them, what is in them. For example: the most iron per 100 g. Also cuisines, methods, spice mixes and wild plants |
| **Week** | What you ate next to the Dutch food advice and the European daily amounts |
| **Accounts** | Everybody has an own kitchen. Friends come in with an invite link or look around as a guest. A password, or Face ID |

![Cooking one step at a time](mockup/journey/26-cook-step-by-step/phone.png)

## What it stands for

- **Nothing made up.** Every fact names its source. What we do not know is called "not known", never guessed silently.
- **Real recipes.** They come from open cookbooks, not from an AI.
- **Safety from official sources only**, Dutch first, then European. No rule means "unknown", not "safe".
- **AI on a short lead.** It may propose, with a few tools; code checks what it says. It cannot save or change anything.
- **The pictures are paintings made by AI** on our own computer, in one look: Dutch master. The app says so. Wild plants never get one.

## Try it

Everything it needs is in this repo: no account, no AI, and after the installation no internet.

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 -m pipeline build                              # build the database, about 15 seconds
python3 tools/try.py                                   # look around with a pretend kitchen
python3 -m app                                         # your own kitchen, on http://127.0.0.1:8017
```

On a server, with accounts: [the app, on a home server](docs/08-app.md#on-a-home-server).

## Where to find what

**The app and the plan**

| Document | What |
|---|---|
| [**The app**](docs/08-app.md) | How to start it, its pages, how it is built, accounts, its limits |
| [Use case](docs/use-case.md) | What it must do, in the owner's words |
| [Decisions](docs/decisions.md) | What is decided and why, what is open, **where we are** |
| [Who works on what](docs/areas/README.md) | The parts of the app, which files belong to which, and how work is handed over |
| [Feedback](docs/feedback) and [design journey](mockup/journey/README.md) | What the owner said, and every round of mock-ups with pictures |
| [Pictures](art/README.md) | How the paintings are made and checked |

**The knowledge**

| Document | What |
|---|---|
| [Cooking catalogue](catalogue/README.md) | The library: recipes, 5,138 dishes, 135 cuisines, techniques, ingredients and 12 classic cookbooks, two of them medieval |
| [Encyclopedia](encyclopedia/README.md) | Spice mixes, combinations, ingredients, wild herbs, cuisines, methods, taste and nutrition, built from the data |
| [Data](data/README.md) | The datasets, their limits, **how to update them without AI**, and how to add one |
| [Data report](docs/data-report.md) | What we have, what is missing, what looks odd. [Every table and column](docs/data-dictionary.md) |
| [Safety sheet](safety/README.md) | Temperatures, beans, raw fish and wild plants |
| [Sources](docs/sources.md) | What we read for the research, and how thoroughly |

**The engine and the research behind it**

| Document | What |
|---|---|
| [The engine](docs/06-engine.md) | The data model and rules behind everything |
| [The sandbox](docs/07-sandbox.md) | Encyclopedia, recipe analysis, unusual ideas and nudges |
| [What makes a great cook](docs/01-what-makes-a-great-cook.md) | Research report: how chefs think, how flavours combine, a graded rulebook, myths |
| Plans from before the app | [Building it into a local model](docs/02-building-it-into-a-local-model.md), [the first plan](docs/03-plan-kitchen-app.md), [what others built](docs/04-what-others-built.md), [build plan](docs/05-build-plan.md), [thinking log](docs/thinking-log.md), [first mock-up](mockup/README.md) |

## Working on it

```bash
sh tools/setup.sh                                      # make a fresh copy ready to work in
sh tools/check.sh                                      # generated files and all tests; must end with ALL GOOD
python3 -m pipeline update                             # download newer data, check it, build, write the reports, run the tests
python3 -m pipeline review 20                          # 20 links that the AI chose: are they right? Your answer is kept
```

Read [AGENTS.md](AGENTS.md) first. The engine also works without the app:

```bash
python3 -m engine analyse m/mesquite-bbq-salmon        # take a recipe apart
python3 -m engine surprise salmon                      # an unusual idea
python3 -m engine check crispy-salmon                  # is it safe, does it make sense
python3 -m engine about "wild garlic"                  # what it is and what goes with it
```

## Good to know

- **Allergens are an unchecked draft.** We compared 300 of the most used foods with official sources, by AI. Always read the label.
- **Nutrition is an estimate** from the ingredients: not measured, not medical advice.
- **This is not food safety advice.** Never eat a wild plant because of this app.
- **Licences:** the texts in `catalogue/` and every dataset keep their own open licence: see the [catalogue](catalogue/README.md#sources-and-licences) and the [data](data/README.md#attribution). For our own code no licence is chosen yet.
