# The app

Written for version 0.15.0, 31 December 2026. Started like this, only your own computer can open it. For a home server see [below](#on-a-home-server).

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pipeline build        # only the first time, and after a change in the data
.venv/bin/python -m app                          # then open http://127.0.0.1:8017
```

Only looking around? `.venv/bin/python tools/try.py` starts it with a pretend kitchen and keeps nothing.

| Page | What it does |
|---|---|
| Start | Sign in with a password or Face ID, or look around as a guest. Only there when an owner exists, see [accounts](#accounts) |
| Kitchen | What you have, in its place: fridge, freezer, pantry. Enough, medium, low or gone, shown as three bars. What must be used first on top. Sort and filter with "Show, sort". Every change can be undone. One small push a day, with the reason |
| Cook | Type "ik wil mijn zalm opmaken" or a dish. Least missing first, and first what must be used. Quick picks on the page itself, such as "Ready in 30 min". Three proposals for tonight. Plain code, no AI |
| Filter on Cook | Four parts: basics (time, diet, effort, kind of dish, tools), nutrition per 100 g, cuisine, and what to leave out. Behind most choices stands how many dishes surely fit. What we do not know is not counted, but you can ask to see it |
| Recipe | The original text, with Celsius and centimetres behind Fahrenheit and inches. What you still need first, more or fewer people, safety, "I cooked this", save. Nutrition per 100 g: which ingredient gives what, and from which table |
| Cooking | "Start cooking" shows one step at a time, with the food for that step, a timer, and the safe temperature. It remembers where you were |
| Shop | What you plan to cook, and the shopping list, in the order of a shop, with the amount for each dish. What you bought goes into the kitchen |
| Exact steps | A few recipes as exact steps. For bread: the dough in baker's percentages, and a time plan back from "ready at" |
| Learn | All ingredients with what goes with them, how to choose and keep them, what can replace them, nutrition, taste, weights and footprint. The filter sorts them, for example on the most iron. Also spice mixes, cuisines, methods, wild plants and articles |
| Sources | Where everything comes from, with the licence. Each ingredient page ends with every claim on it, with the record it came from |
| Week | What you ate next to the [Dutch food advice](../knowledge/guidelines.yaml), and nutrients next to [EFSA's amounts for a day](../knowledge/reference-intakes.yaml), or the [EU label amounts](../knowledge/daily-intake.yaml) where EFSA has none |
| Me | For how many you cook, what you must not have, your diet, tools and account, and stricter safety when somebody is pregnant, very young, old or ill. The owner makes the invites here |
| Pictures to judge | Only for the owner, from Me, and only when there is a round. One new picture at a time: keep it, or paint it again with what must change. Undo, all pictures together, and the rest of a group in one go |

## How it is built

Who works on which part: [docs/areas/](areas/README.md). Try it with a pretend kitchen: `.venv/bin/python tools/try.py`.

| File | Job |
|---|---|
| `app/web.py` | Puts the app together and keeps other websites out |
| `app/pages/` | One file per part of the app: `kitchen`, `cook` and `recipe`, `shopping`, `learn`, `week`, `sources`, `settings`, `accounts`. `filter` and `foods` are the filters of Cook and Learn |
| `app/context.py` | What every page needs: the knowledge, your kitchen, and the way to show a page |
| `app/templates/` | The pages. `parts.html` has what they share: a picture, a dish on a card. No thinking here |
| `app/static/app.css` | The one stylesheet. Part 1 has every colour, size, corner and speed; a change there changes the whole site |
| `/elements`, `app/templates/elements.html` | Every element of the app on one page, with the real look. A test fails when one is missing |
| `app/judge.py`, `app/pages/judge.py` | The pictures to judge. Each round is a folder `private/judge/<round>/` that somebody puts there: `round.json` and the pictures. The app only writes `verdicts.json` in it, so it must be allowed to write in that folder |
| `app/pictures.py`, `app/static/art/` | The pictures, see [art/](../art/README.md). No picture: the first letter |
| `app/logic/` | What the app knows and calculates for you, without any HTML. The files below |
| `app/logic/kitchen.py` | Personal data in `private/` (never in git): `kitchen.db`, or one file per person when there are accounts. The stock is a list of events; the newest one counts |
| `engine/words.py` | Reads what somebody types: "3 uien", "500 g gehakt", a typo |
| `engine/scale.py` | A line of a recipe for more or fewer people |
| `app/logic/find.py` | Searches the catalogue with the stock. Cheddar counts as cheese, cheese does not count as cheddar |
| `app/logic/filters.py`, `app/logic/foods.py` | What fits a filter: dishes on Cook, ingredients in Learn. Also the number behind every choice |
| `app/logic/tonight.py` | The proposals for tonight, and why |
| `app/logic/helper.py` | The AI on a short lead, see below |
| `app/logic/nudges.py`, `app/logic/goals.py` | The daily push, the week next to the advice |
| `engine/dossier.py` | Everything about one ingredient, each part with its source |
| `engine/recipe_text.py` | Reads one recipe: for how many, which meal, its steps and the times in them |
| `engine/amounts.py`, `engine/units.py`, `engine/baking.py` | "2 onions" to grams, 350 °F to 175 °C, dough percentages and the time plan |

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
| `SOUS_CHEF_PUBLIC` | The address for the links of invites, such as `https://kitchen.example.org`. Without it: the address you are on |
| `SOUS_CHEF_PASSKEY_DOMAIN` | The shared parent of all its names, such as `example.org`. Then one passkey works on all of them. Set it before the first passkey: after a change the old ones do not work |
| `SOUS_CHEF_ADDRESS_HEADER` | The header with the address of the visitor, for the limits, such as `Cf-Connecting-IP`. Only when every visitor comes through a server that writes this header itself: else anybody can invent an address. Without it all visitors behind a proxy count as one |
| `SOUS_CHEF_BIND` | The address it listens on. `127.0.0.1` normally, `0.0.0.0` in the image |

It needs no internet. `/healthz` answers `ok` and tells nothing else.

## Accounts

There is one owner. Everybody else comes in with an invite link of the owner, or looks around as a guest. Before the first owner nobody can sign in:

```bash
python -m app.owner NAME                 # once, on the server. It asks for a password, and copies private/kitchen.db to this account
python -m app.owner --password NAME      # another password for somebody who forgot it
```

| File | Job |
|---|---|
| `app/door.py` | Every question comes past here: who is it, may they open this, is it not too much. What a guest may open is one list. A page that is not on it is closed |
| `app/logic/accounts.py` | Accounts, devices, invites, limits. In `private/accounts.db`, with only a hash of each password, device and invite |
| `app/logic/kitchens.py` | One file for each person, `private/kitchens/<id>.db`. `c.kitchen` in a page is always the one of who is asking; when nobody is asking it is an error |
| `app/logic/passkeys.py`, `app/static/passkeys.js` | Signing in with Face ID or a fingerprint |
| `app/pages/accounts.py`, `app/owner.py` | The buttons for all this, and the command above |

The old `private/kitchen.db` is only read, and stays where it is. A guest has one empty kitchen that the database itself keeps locked.
Try it with made-up people: `.venv/bin/python tools/try.py --accounts`. The tests are in `tests/test_engine_accounts.py`.

## Limits

- Not every recipe line has a weight we can prove. The rest counts as unknown, never as zero, so nutrition is on the low side. The page shows how much was counted.
- In the week, food counts with its weight in the recipe. Dried beans weigh more on your plate than in the pack, so there it is "at least".
- Most recipes do not say how many people they serve. You fill that in when you log it. Nutrition is therefore per 100 g, an estimate: a dish loses or takes up water while it cooks.
- The counts in the filter are the dishes that surely fit. A recipe without a time or without numbers is not in them.
- The time plan of a bread knows no time for steps where the recipe gives none, such as shaping. The page names them.
- Everybody has an own kitchen, but it is not encrypted: who owns the server can open the files. A forgotten password can only be changed on the server.
- `private/` on your own computer has no backup.
