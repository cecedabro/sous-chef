# Pictures of the ingredients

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
