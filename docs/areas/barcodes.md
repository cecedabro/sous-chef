# Barcodes from Open Food Facts: what it takes

Looked up on 31 December 2026. **Nothing is downloaded.** For wave 4, part 2.

| Question | Answer |
|---|---|
| Licence | The database: [ODbL](https://opendatacommons.org/licenses/odbl/1-0/). Each entry: Database Contents License. Photos: CC BY-SA ([terms](https://world.openfoodfacts.org/terms-of-use), [data page](https://world.openfoodfacts.org/data)) |
| What it asks | Name Open Food Facts and the licence, with a link, where its data shows. If we publicly use an adapted database, offer that database under the ODbL too |
| Size of all of it | CSV 1.6 GB packed, Parquet 7.9 GB, JSONL 14.3 GB packed. New every night; small daily changes for 14 days |
| Sold in the Netherlands | 118,422 products |
| Of those with a category | About 46,000 (39%): 118,422 less the 71,951 marked "categories to be completed". The direct count needs an account, which I did not make |
| Dates | A barcode holds no use-by date |

Counts: `https://world.openfoodfacts.org/api/v2/search?countries_tags=en:netherlands` (and with `&states_tags=en:categories-to-be-completed`). Volunteers fill the database, so "sold in the Netherlands" and the category can be wrong or missing.

## Advice

1. Yes, keep our own copy: then nobody outside sees what you buy. Take the CSV (the smallest), once, on the server or the Mac, not in git.
2. Keep only Dutch rows and few columns: barcode, name, brand, category, amount. No photos, no nutrition, **no allergens**: a volunteer's empty field must never read as "not in it".
3. Keep it in a file of its own, apart from `knowledge.db`, so the share-alike rule stays with their data.
4. From product to ingredient: by category first (we already use their [category list](../../data/sources/open-food-facts/)), then by name. No sure match: ask "What is this?". With 39% having a category, expect that often; how often the name is enough is not measured.
5. Renew by hand now and then, not every night.

Needs Cédric's yes: the download of 1.6 GB.
