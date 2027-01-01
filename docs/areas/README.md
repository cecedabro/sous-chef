# Who works on what

The app is made by a few chats at the same time. Each has its own part, so they do not undo each other's work.

| Chat | Decides | Its folders | Guide |
|---|---|---|---|
| **UX and UI** | How it looks and feels | `app/` without `app/logic/`, `mockup/` | [ux.md](ux.md) |
| **Engine and data model** | How it works and calculates | `engine/`, `pipeline/`, `app/logic/`, `tools/`, `data/schema.sql` | [engine.md](engine.md) |
| **Guidelines, sources and lineage** | What is true, and how we know | `knowledge/`, `safety/`, `data/`, `catalogue/` | [sources.md](sources.md) |
| **Main** | What comes first, what goes live | `art/`, `docs/`, releases, the server | [below](#the-main-chat) |

The full list is [owners.txt](owners.txt). `python3 tools/whose.py` shows whose files you changed.

## How a wish travels

> Sources finds the number and its proof → engine calculates with it → UX shows it → main checks it and puts it live.

Example, "protein for somebody of 75 kg": sources puts the rule with its source in `knowledge/`, engine makes a function in `app/logic/goals.py`, UX puts it on the page.

## Rules for every chat

1. **Your own copy.** Work in your own worktree and branch, never in the main folder. Start with `sh tools/setup.sh`.
2. **Your own files.** Do you need something in the part of another chat? Write it in your hand-over; do not change it yourself. A small thing that cannot wait may, when you name it in the hand-over.
3. **Try it** with `.venv/bin/python tools/try.py 8021`: the app with a pretend kitchen. Ports: UX 8021, engine 8022, sources 8023. Never use the real kitchen.
4. **Check it** with `sh tools/check.sh`: it makes the generated files again and runs all tests.
5. **Hand it over** as a pull request with: what changed, how you checked it, what you need from another chat, what is not certain. Do not merge it and do not put it live.
6. **Decisions** go in the guide of your part, numbered U1, E1 or S1, with *Agreed* only when Cédric said so himself. The main chat moves the big ones to [decisions.md](../decisions.md).
7. **Tests** for your work go in a new file `tests/test_<part>_<subject>.py`, so two chats never write in the same one.
8. **Generated files** (`encyclopedia/`, `safety/README.md`, `data/links/auto/`, `docs/data-*.md`): never solve a merge conflict in them by hand. Take either side and run `sh tools/check.sh`.

## The main chat

- Divides the wishes, answers questions between the chats, and knows the whole.
- Tests the pull requests together, merges them, makes the release and puts it on the server.
- Is the only one that makes pictures: they are made on one computer, one list at a time. UX asks for them in its hand-over, in words.
- Keeps `README.md`, `AGENTS.md`, `docs/decisions.md` and `docs/feedback/`.

**Busy now:** a design round, one page at a time (UX), and better pictures (main). What is left to do stands in the [issues](../issues.md); the lists in the guides are from before and get no new lines; the state of the whole in [decisions](../decisions.md#where-we-are).
**Next, planned and not built:** [wave 4](wave-4.md), a photo of your groceries and a better search.
Finished: [first jobs](first-jobs.md), [wave 2](wave-2.md), [wave 3](wave-3.md). [What the filter needs](filter-data.md) keeps the few points that are still open.
