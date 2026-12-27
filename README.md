# sous-chef

A cooking assistant on a local language model (about 6B to 35B). **Status: a first version of the app
works on one computer. The AI part is built, but not connected to a real model yet.**

The idea: do not try to turn the model into a chef. Build a kitchen around it, with a chef's working method, a small
library of checked rules, code that guards amounts and safety, and a person who tastes.

| Document | What |
|---|---|
| [Cooking catalogue](catalogue/README.md) | The knowledge library: 4,267 recipes (568 in Dutch), 5,138 dishes, 135 cuisines, techniques, ingredients and 14 classic cookbooks, two of them medieval |
| [**Encyclopedia**](encyclopedia/README.md) | Spice mixes, combinations, ingredients, wild herbs, cuisines, methods, taste and nutrition, built from the data |
| [Safety sheet](safety/README.md) | Temperatures, beans, raw fish and wild plants, from Dutch and European official sources |
| [What makes a great cook](docs/01-what-makes-a-great-cook.md) | Research report: how chefs think, how flavours combine, a graded rulebook, myths |
| [Building it into a local model](docs/02-building-it-into-a-local-model.md) | Twelve approaches compared, the recommended design, models, data, test plan |
| [The plan: one kitchen app](docs/03-plan-kitchen-app.md) | Features, AI tools, data foundation, nutrition check, order of work |
| [What others built](docs/04-what-others-built.md) | Similar apps and studies, what we learn from them, and the data model |
| [Use case](docs/use-case.md) | **Start here.** What it must do, in the owner's words |
| [Decisions](docs/decisions.md) | What is decided and why, what is open, where we are |
| [Build plan](docs/05-build-plan.md) | One evening worked out from groceries to dinner, the foundation, lineage, order of work |
| [The engine](docs/06-engine.md) | The data model and rules behind everything, and what others built |
| [The sandbox](docs/07-sandbox.md) | Encyclopedia, recipe analysis, crazy ideas and nudges: what is built and what is next |
| [**The app**](docs/08-app.md) | Start it, what it does, how the AI is kept on a short lead, its limits |
| [Data](data/README.md) | The datasets, their limits, **how to update them without AI**, and how to add one |
| [Data report](docs/data-report.md) | What we have, what is missing, what looks odd. [Every table and column](docs/data-dictionary.md) |
| [Pictures](art/README.md) | How the pictures are made, in one look: Dutch master |
| [Who works on what](docs/areas/README.md) | The parts of the app, which files belong to which, and how work is handed over |
| [Mock-up](mockup/README.md) | Clickable drawing of the salmon evening |
| [Ingredient list](data/ingredients.txt) | Every ingredient in English and Dutch, how they relate, draft allergens. Linked to [real sources](data/README.md) |
| [Sources](docs/sources.md) | Every source, and how thoroughly it was read |
| [Thinking log](docs/thinking-log.md) | What changed my mind, rejected options, doubts, open questions |

Now: [the app](docs/08-app.md). Next: connect a real model.

Build and try it. Everything it needs is in this repo, no internet and no AI:

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python3 -m pipeline build                              # build the database, about 15 seconds
tools/test.sh                                          # test it
python3 -m app                                         # the app, on http://127.0.0.1:8017
```

Keep the data fresh and right, also without AI ([how it works](data/README.md)):

```bash
python3 -m pipeline update                             # download newer data, check it, build, write the reports, run the tests
python3 -m pipeline review 20                          # 20 links that the AI chose: are they right? Your answer is kept
```

Ask the engine something:

```bash
python3 -m engine analyse m/mesquite-bbq-salmon        # take a recipe apart
python3 -m engine surprise salmon                      # an unusual idea
python3 -m engine check crispy-salmon                  # is it safe, does it make sense
python3 -m engine about "wild garlic"                  # what it is and what goes with it
```

The allergens in the ingredient list are an unchecked draft. Do not rely on them.

Not food safety advice. Texts in `catalogue/` keep their own open licences, see the [catalogue page](catalogue/README.md#sources-and-licences).
