# The app

First version, 2026-12-26. Started like this, only your own computer can open it. For a home server see [below](#on-a-home-server).

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python tools/build_knowledge.py        # only the first time, and after a change in the data
.venv/bin/python -m app                          # then open http://127.0.0.1:8017
```

| Page | What it does |
|---|---|
| Kitchen | What you have, low or gone, on drawn shelves. A date only if you type it. Every change can be undone. One small push a day, with the reason |
| Cook | Type "ik wil mijn zalm opmaken" or a dish. Recipes with least missing first, and first what must be used. Plain code, no AI |
| Recipe | The original text, what you have and miss, safety, nutrition with how much of it was counted, timers, "I cooked this" |
| Exact steps | Five recipes as exact steps. For bread: the dough in baker's percentages, and a time plan back from "ready at" |
| Learn | The encyclopedia: ingredients, spice mixes, wild plants, cuisines, methods. Every link opens inside the app |
| Week | Nutrients from the meals you logged, against the [EU label amounts](../knowledge/daily-intake.yaml) |
| Me | What you must not have, and stricter safety when somebody is pregnant, very young, old or ill |

## How it is built

| File | Job |
|---|---|
| `app/kitchen.py` | Personal data in `private/kitchen.db` (never in git). A list of events; the newest one counts |
| `app/find.py` | Searches the catalogue with the stock. Cheddar counts as cheese, cheese does not count as cheddar |
| `app/helper.py` | The AI on a short lead, see below |
| `app/nudges.py`, `app/goals.py` | The daily push, the week in nutrients |
| `app/web.py`, `app/templates/` | The pages. No thinking here |
| `engine/amounts.py`, `engine/baking.py` | "2 onions" to grams, dough percentages and the time plan |

## The AI on a short lead

It has six tools: look in the kitchen, find recipes, open a recipe, read about an ingredient, get an odd idea, propose a dish.
It has no tool that saves, deletes, goes on the internet or changes the kitchen. Then code checks what it says:

- A proposed dish may only use ingredients and methods we know, and goes through the safety and cooking rules. If something is wrong, the AI gets it back to repair.
- A temperature or time that no tool gave is taken out, and the page says so.
- An ingredient we list with your allergen is refused. That list is a draft, so read the label.
- Recipe cards come from the database, not from the words of the AI.

To connect it, make `private/ai.yaml` with `url: http://.../v1` (OpenAI style, with tools) and `key_file:` a file next to it.
Without it, everything else works. **It was tested with a pretend AI only; no real model has answered yet.**

## On a home server

The `Dockerfile` makes an image with the knowledge inside and nothing personal. A tag `vX.Y.Z` on main lets GitHub test it and publish `ghcr.io/cecedabro/sous-chef:X.Y.Z`.
`sh tools/smoke_image.sh <image>` starts an image with the same strict limits as a server and checks it.

| Setting | What it does |
|---|---|
| `SOUS_CHEF_HOSTS` | The names it answers to, with spaces between them. Any other name is refused |
| `SOUS_CHEF_PRIVATE` | The folder with your kitchen (`kitchen.db`, `ai.yaml`). `/data` in the image: keep it on a disk with a backup |
| `SOUS_CHEF_BIND` | The address it listens on. `127.0.0.1` normally, `0.0.0.0` in the image |

It needs no internet. `/healthz` answers `ok` and tells nothing else.

## Limits

- 44% of the recognised recipe lines has a weight we can prove. The rest counts as unknown, never as zero, so nutrition is on the low side. The page shows how much was counted.
- Most recipes do not say how many people they serve. You fill that in when you log it.
- The time plan of a bread knows no time for steps where the recipe gives none, such as shaping. The page names them.
- No login. Everybody who can reach it can read and change it, so never put it on the internet like this.
- `private/` on your own computer has no backup.
