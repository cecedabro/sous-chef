# The first job of each chat

**Finished, kept for the record.** What is next stands in the guide of each part.

Start a chat in this repo, in its own worktree cut from `main`, and say: *"You are the UX and UI chat. Do your first job in docs/areas/first-jobs.md."* The same for "engine and data model" and "sources and lineage".

## For all three

- Read first: `AGENTS.md`, [README.md](README.md), the guide of your part, and [the feedback of 12:26](../feedback/2026-12-27-1226.md). Then `sh tools/setup.sh`.
- Change only the files of your part ([owners.txt](owners.txt)). Stage them by name, never `git add -A`.
- This repo is public: no personal data, email or secrets. Never open the real kitchen in `private/` or the data on the live server, and leave the server alone.
- Write to Cédric in short, plain English, with a clear recommendation.
- Done = `sh tools/check.sh` says ALL GOOD, the branch is pushed, and there is a pull request with what changed, how you checked it, what you need from another chat and what is uncertain. Do not merge, tag or deploy.
- Then stop. Tokens are limited.

## UX and UI: the kitchen

A new design direction for **one** screen, the kitchen (points 5, 6 and 7).

1. Look critically at the kitchen page of now and at mock-up round 6, at iPhone width. What makes them weak?
2. Ask Cédric one short question: what felt wrong in round 6? The look, the layout, or that it did not feel like a real kitchen? Give your own opinion with it.
3. After his answer: a few clearly different mock-ups in the Dutch master look, with the real pictures. It must look like a real fridge, freezer, pantry and maybe a spice rack, with the food in them. What he has comes first, ideas to try at the bottom. A filter for expiry date, amount and which place to show. One small clickable HTML file per round.
4. Wait for his yes before you change a page. Then the next screen, in the order of your guide.

While you wait you may repair points 12 and 13: the timer that covers the Ingredients button and cuts off its own text, and tables that break words in the middle on a phone.

## Engine and data model: tools, effort, filters

Points 8, 9 and 10, in small finished steps.

1. **Tools per recipe**, read by a script from the English and Dutch texts, each with the sentence that proves it. Tell "needed" apart from "optional" and "or use a...". Check at least 40 random recipes by hand, and write down how often it was right.
2. **Effort**: easy, some work or a project, counted from steps, techniques and time, with the reason. No time known stays "not known".
3. **Filters that work together**: cuisine, what is at home (all, buy a few, buy more), time, effort, diet, and the tools you have. Also how many dishes a filter hides because we do not know something.
4. **Settings** for the tools you have and your standard diet, in the kitchen database that exists: add, never drop.
5. **Numbers for the map**: dishes per cuisine, with its country or region. No map drawing, no download of map files.

Weekly goals (2 and 11) wait for the sources chat. In your hand-over, give UX the name, input and an example answer of each new function.

## Sources and lineage: the rules for the weekly goals

Point 2, so that engine can calculate.

1. **Energy** by the method of EFSA, from weight, height, age, sex and activity: the formula, its limits, what the activity levels mean in daily life, and what to do when somebody does not want to give a sex.
2. **Protein** per kilo of body weight, for adults and older people.
3. **Protein when you train a lot**: a position paper or systematic review, how strong the proof is, and whether it is an official number.
4. **Fibre, fats, vitamins and minerals** by age and sex where EFSA does so, with upper limits where they exist.
5. Which nutrients make sense as a weekly goal, which do not, and why. For whom the numbers are not meant: pregnant, children, ill.

As data in `knowledge/`: for every number the source, the page or table, the link and the date you read it, and one worked example that engine can use as a test. Read each number in the source itself; cannot open it = "not known".

Only if there is room after that: check the allergens of the 100 most used ingredients against official or label data.

Accepting conditions, making accounts and paying is for Cédric only. Look at the licence and ask him before a downloaded file goes in the repo. Requests to websites carry no personal details.
