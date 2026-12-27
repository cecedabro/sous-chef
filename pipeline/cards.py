"""Every dataset has a card: data/sources/<id>/source.yaml. It says who made it, the licence, the limits, where to get it, and the checksum of each file."""
import hashlib
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT/'data/sources'
LINKS = ROOT/'data/links'
REQUIRED = ('id', 'name', 'makers', 'url', 'licence', 'retrieved', 'kind', 'gives', 'limits', 'files')
KINDS = ('measured', 'calculated', 'counted', 'written')


def checksum(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def folder_checksum(path):
    """One checksum of all texts in a folder and its folders, with their names. Not the Dutch recipes: we make those ourselves with every build."""
    out = hashlib.sha256()
    for f in sorted(p for p in Path(path).rglob('*') if p.suffix in ('.md', '.jsonl') and 'nl' not in p.relative_to(path).parts):
        out.update(f'{f.relative_to(path).as_posix()} {checksum(f)}\n'.encode())
    return out.hexdigest()


def problems(folder, card):
    """Everything that is wrong with one card. Empty = fine."""
    out = [f'"{k}" is missing' for k in REQUIRED if card.get(k) in (None, '')]
    if card.get('id') != folder.name:
        out.append('the id must be the folder name')
    if card.get('kind') not in KINDS:
        out.append(f'kind must be one of {", ".join(KINDS)}')
    files = card.get('files') or {}
    for name, wanted in files.items():
        if not (folder/name).exists():
            out.append(f'{name} is missing')
        elif checksum(folder/name) != wanted:
            out.append(f'{name} was changed')
    for path, wanted in (card.get('folders') or {}).items():
        if (now := folder_checksum(ROOT/path)) != wanted:
            out.append(f'{path} was changed. On purpose? Then put {now} on the card')
    on_disk = {p.name for p in folder.iterdir()} - {'source.yaml', '.DS_Store'}
    out += [f'{name} is not on the card' for name in sorted(on_disk - set(files))]
    return out


def load():
    """All cards. Stops when one is not in order: a dataset we cannot account for may not be used."""
    cards, wrong = {}, []
    for f in sorted(SOURCES.glob('*/source.yaml')):
        card = yaml.safe_load(f.read_text(encoding='utf-8'))
        wrong += [f'{f.parent.name}: {p}' for p in problems(f.parent, card)]
        cards[f.parent.name] = card
    if wrong:
        raise SystemExit('\n'.join(wrong))
    return cards
