# sous-chef

A cooking assistant on a local language model (about 6B to 35B). **Status: research and design only, nothing built.**

The idea: do not try to turn the model into a chef. Build a kitchen around it, with a chef's working method, a small
library of checked rules, code that guards amounts and safety, and a person who tastes.

| Document | What |
|---|---|
| [What makes a great cook](docs/01-what-makes-a-great-cook.md) | Research report: how chefs think, how flavours combine, a graded rulebook, myths |
| [Building it into a local model](docs/02-building-it-into-a-local-model.md) | Twelve approaches compared, the recommended design, models, data, test plan |
| [Sources](docs/sources.md) | Every source, and how thoroughly it was read |
| [Thinking log](docs/thinking-log.md) | What changed my mind, rejected options, doubts, open questions |

Next step: phase 0, a fixed set of 40 cooking tasks to measure how good the plain model already is.

Not food safety advice. The core temperatures still need checking at an official source.
