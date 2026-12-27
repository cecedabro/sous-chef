# Pictures of the ingredients

Every ingredient gets a picture in three styles. **All of them are made by AI**, on our own computer, from our own descriptions. The app says so.

| Style | Name in the app | Model |
|---|---|---|
| `flat` | Drawing, the default | FLUX.2 Klein (Black Forest Labs), Apache 2.0 |
| `dutch` | Dutch master | Z-Image Turbo (Tongyi-MAI), Apache 2.0 |
| `print` | Old print | FLUX.2 Klein (Black Forest Labs), Apache 2.0 |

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

It skips what is there already, so you can stop and go on. One picture is not good: change its description, delete the big and the small file, and run it again.
A picture that does not exist yet is no problem: the app shows a small drawing instead (`app/static/drawings.js`).

The big originals (about 1.5 MB each) are not in git.
