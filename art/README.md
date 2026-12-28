# Pictures

Two kinds: the [ingredients](#pictures-of-the-ingredients), and the [dishes](#pictures-of-the-dishes).

## Pictures of the ingredients

Every ingredient gets a picture in one look: Dutch master ([decision 106](../docs/decisions.md)). **All of them are made by AI**, on our own computer, from our own descriptions. The app says so.

| Style | Name in the app | Model |
|---|---|---|
| `dutch` | Dutch master | Z-Image Turbo (Tongyi-MAI), Apache 2.0 |

| File | What |
|---|---|
| [what-to-draw.txt](what-to-draw.txt) | What is in the picture of each ingredient, in words |
| [styles.yaml](styles.yaml) | The text around it, the model, the seed and the size of each style |
| [pictures.py](pictures.py) | Makes them, and shrinks them to 400 pixels for `app/static/art/` |
| [food-pictures.md](food-pictures.md) | The first test, kept for the record |

## Making them again

```bash
export SOUS_CHEF_PAINTER=<command>              # a program that takes: make LIST FOLDER --model M --seed N --size S --around TEXT
.venv/bin/python art/pictures.py make ~/Pictures/sous-chef 200
.venv/bin/pip install Pillow                    # only for the next step
.venv/bin/python art/pictures.py shrink ~/Pictures/sous-chef
```

It skips what is there already, so you can stop and go on. Look at every picture before you shrink it. One is not good: change its description, run
`art/pictures.py reject ~/Pictures/sous-chef dutch/fennel` and make it again.

**No pictures of wild plants**, nor of sorrel and bilberry, which are mistaken for poisonous plants. The model painted a wrong plant and called
it wild garlic. `pictures.py` never makes or shrinks these, and a test checks the app.

A picture that does not exist yet is no problem: the app shows its first letter.

The drawings and old prints we made first are out of the app. They are still in git, up to version 0.5.0: `git show v0.5.0:app/static/art/flat/egg.webp`.

## Still to make

These have no good picture yet, the most used first. The ones that were wrong first need a better description in `what-to-draw.txt`:
ground-crayfish, mace, scotch-bonnet, celeriac, raw-meat, fennel, pointed-cabbage, injera, shrimp-cracker, pearl-onion, provolone, tripe, baby-potato, dried-shiitake, iceberg-lettuce, monkfish, pork-trotter, roe-deer, tortellini, canned-tuna, dried-porcini, great-northern-bean, hare, hyssop, salmon-roe, alligator, barnacle, black-garlic, bottarga, boysenberry, breadfruit, cachaca, chestnut-puree, cloudberry, crosne, drumstick-pod, finger-lime, garlic-scape, gianduja, halloumi, hanger-steak, heart-of-palm, hedgehog-mushroom, huitlacoche, kangaroo, lemon-sole, long-pepper, longan, medlar, oaxaca-cheese, oca, pale-ale, saffron-milk-cap, sapodilla, smoked-cheese, soba, tatsoi, turkey-leg, vietnamese-coriander, wild-boar.

The big originals (about 1.5 MB each) are not in git.

## Pictures of the dishes

The app shows a dish by its painting when a person approved one, and else by its ingredients. `art/dish_pictures.py app FOLDER` puts the approved ones, 720 pixels, in `app/static/art/dishes/`. The big ones and all other tries are not in git, they are in FOLDER. Three scripts:

| Script | What |
|---|---|
| [dish_photos.py](dish_photos.py) | Collects a few real photos for each recipe, from its own page, Wikipedia and Wikimedia Commons, with the maker and the licence. No AI |
| [dish_pictures.py](dish_pictures.py) | The loop with two models on our own computer: one that sees and one that paints |
| [review.py](review.py) | A page to look at the paintings yourself, one by one. What you say goes to the painter |

The rules of the loop:

1. **Our recipe says which foods are in it, the photo only how they are served.** A photo of another dish is refused. Pizza dough gives no pizza.
2. The painting is made from words, never from somebody's photo. The photos are only to look at and stay out of git and out of the app.
3. The model says what it sees, first without a hint. The script decides if that is good.
4. The painting is held next to the photo: the same shape, served in the same way? At the end a sanity check: points for how much the food is alike, and the colour of the main food, asked for each picture alone.
5. Every dish is served in one thing from a fixed list: [servings.yaml](servings.yaml), from a pewter plate to a bamboo steamer.
6. Three rounds. What fails gets a better description, and after that a new one, from another photo when there is one. Then no picture. No photo: no picture either.
7. Nothing is thrown away: `approved/` has the chosen paintings, `failed/` the best try of each failed dish and `failed.json` says why.

All dishes go through one step before the next begins, so the two models change about six times in a run and not for every dish. It saves after each dish: stop it, and the same command goes on.

```bash
export SOUS_CHEF_SEER=<address>        # the model that sees, OpenAI form, ends in /v1/chat/completions
export SOUS_CHEF_SEER_KEY=<name>       # the NAME of its key in the keychain of this Mac, never the key
export SOUS_CHEF_PAINTER=<command>     # the same as for the ingredients
.venv/bin/python art/dish_photos.py ~/Pictures/dishes own 100          # 100 recipes with a photo on their own page
.venv/bin/python art/dish_pictures.py all ~/Pictures/dishes      # then open ~/Pictures/dishes/index.html
```

### Look at them yourself

```bash
.venv/bin/python art/review.py ~/Pictures/dishes      # the same three exports; then open http://localhost:8790
```

One painting at a time, next to the photo and the ingredients of our recipe. Approve it, choose another try, or write what must be different, in English or Dutch. Each click is saved at
once. "Paint my feedback" sends all your words together: the model that sees writes each description again with your words first, before the photo and
the recipe, and the painter makes two new ones. They come back in the list. **A person decides here, not the check.** A dish without a good photo can be
painted too when you say how it looks. Only this computer can open the page.
