# Thinking log

What I believed, what changed, and what I am still unsure about. Newest day first.

## 2026-12-25: first research round

### Things that changed my mind

1. **Flavour pairing science.** I expected a flavour-compound database to be a core part. The evidence went the other
   way: it depends on the cuisine, and mostly reflects near-identical ingredients. Dropped.
2. **Choosing beats inventing.** In the salad study, randomly made recipes were already decent once ranked. That moved
   effort from "make the model more creative" to "make several and choose well", with the user choosing.
3. **Umami as a cure-all.** Kitchen writing says it lifts everything. A controlled study found it did not. Kept as one
   source of depth, not as a fix.
4. **Richness.** The Dutch study has it as a success factor; the Japanese one lists "not too rich". So it is a setting.
5. **Clear Source is the same problem.** I started out looking for cooking-AI papers to copy. The best template was
   already in Cédric's own repo.

### Choices, and what I rejected

| Choice | Rejected | Why |
|---|---|---|
| App runs the steps | Model decides freely | Small models lose the thread; fixed steps can be tested |
| User picks the idea | AI judge picks | AI raters are too kind about recipes |
| One repair round | Repeat until perfect | One round already gave most of the gain with a strong checker in the research; loops cost time |
| Own small tables | Large knowledge graph | Allergens have to be checked by hand anyway |
| Test before build | Build, then see | Otherwise every version feels clever |

### Doubts

- The ten-step chef process is my synthesis. No source lists exactly these steps.
- "About ten rules per step", "60 cards" and "one in five" are judgement calls, not findings.
- Many craft rules have grade C because I did not find a test, not because they are wrong.
- Several sources were only read as a search summary or abstract. `sources.md` marks which.
- Core temperatures: first solved with two public US sources. On 26 December 2026 replaced by the table of the Voedingscentrum, which I had
  missed: it is on the pages about braising and grilling, not on a page about safety. See `safety/`.
- The catalogue holds real texts from open sources, not texts written by a model. That avoids invented recipes, but volunteers
  make mistakes too: the build script found dozens of places where °F and °C do not match. Hence the flags and the safety sheet.
- More text is not automatically better for a small model. Look up a few good pages per question, prefer quality A and B, and
  measure it as version V2 in the test plan.

### Open questions for Cédric

- Who does it cook for, and are there allergies or diets? (Answer in the app's private data, not in this repo.)
- Which cuisines and which 50 dishes come first?
- Dutch, English or both?
- Is tapping "flat / sour / salty" while cooking pleasant or annoying?
