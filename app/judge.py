"""The pictures that the owner judges: private/judge/<round>/. Somebody puts round.json and the pictures there; this writes only verdicts.json next to them.

Everything is read again for each question, because a new round may arrive while the app runs.
"""
import datetime as dt
import json
import os
import re
import threading
from pathlib import Path
from types import SimpleNamespace

NAME = re.compile('[a-z0-9-]{1,100}')                              # of a round and of a picture
FILE = re.compile(r'[a-z0-9-]{1,100}\.webp')
KEEP, AGAIN, MOST = 'keep', 'again', 500                           # MOST: letters of what must change


class Wrong(ValueError):
    """A round we cannot read, or a verdict we cannot keep. The words are for the page"""


def words(some, key, must=False):
    found = some.get(key)
    if found is None and not must:
        return ''
    if not isinstance(found, str) or must and not found.strip():
        raise Wrong(f'"{key}" is not a text')
    return found.strip()


def listed(some, key):
    if not isinstance(some, dict) or not isinstance(some.get(key), list):
        raise Wrong(f'"{key}" is not a list')
    return some[key]


class Round:
    """One round as it is now. groups: only the pictures that are really there; items: the same by id, in order"""
    def __init__(self, folder):
        self.name, self.folder = folder.name, folder
        some = load(folder/'round.json')
        here = {f.name for f in os.scandir(folder) if f.is_file(follow_symlinks=False)}
        self.title, self.note, self.kind = words(some, 'title', True), words(some, 'note'), some.get('kind')
        if self.kind not in ('ingredient', 'recipe'):
            raise Wrong('"kind" is not ingredient or recipe')
        self.verdicts, self.groups, self.items, seen = verdicts(folder), [], {}, set()
        for n, g in enumerate(listed(some, 'groups')):
            group = SimpleNamespace(n=n, items=[], title=words(g, 'title') if isinstance(g, dict) else '', note=words(g, 'note') if isinstance(g, dict) else '')
            for x in listed(g, 'items'):
                if not isinstance(x, dict) or not NAME.fullmatch(id := words(x, 'id', True)) or not FILE.fullmatch(file := words(x, 'picture', True)):
                    raise Wrong('a picture has an id or a file name that we do not take')
                if id in seen:
                    raise Wrong(f'"{id}" is in it twice')
                seen.add(id)
                if file in here:
                    self.items[id] = item = SimpleNamespace(id=id, name=words(x, 'name', True), idea=words(x, 'idea')[:MOST], file=folder/file, recipe=words(x, 'recipe'), group=group, verdict=self.verdicts.get(id, {}).get('verdict', ''), text=self.verdicts.get(id, {}).get('text', ''))
                    group.items.append(item)
            if group.items:
                self.groups.append(group)
        self.absent = len(seen) - len(self.items)
        self.left = sum(not x.verdict for x in self.items.values())

    def next(self, after=''):
        """The first one without a verdict that comes after this one, then from the start. None: all are judged"""
        some = list(self.items)
        at = some.index(after) + 1 if after in self.items else 0
        return next((self.items[i] for i in some[at:] + some[:at] if not self.items[i].verdict), None)


def load(file):
    """A JSON file with names and values in it"""
    try:
        some = json.loads(file.read_text(encoding='utf-8'))
    except (OSError, ValueError, RecursionError):
        raise Wrong(f'{file.name} cannot be read') from None
    if not isinstance(some, dict):
        raise Wrong(f'{file.name} is not what we expect')
    return some


def verdicts(folder):
    """What was judged. A broken file is an error and never "nothing judged yet": the next tap would then write over it"""
    file = folder/'verdicts.json'
    some = load(file) if os.path.lexists(file) else {}
    if not all(isinstance(x, dict) and x.get('verdict') in (KEEP, AGAIN) and isinstance(x.get('text', ''), str) for x in some.values()):
        raise Wrong('verdicts.json is not what we expect')
    return some


class Judge:
    def __init__(self, private=None):
        """private: the folder with everything personal. None: there is nothing to judge"""
        self.folder, self.lock = Path(private)/'judge' if private else None, threading.Lock()
        self.steps, self.count = {}, 0                              # round -> what was done since the app started, to undo it: (number, words, {id: what it was})

    def names(self):
        try:
            return sorted(f.name for f in os.scandir(self.folder) if NAME.fullmatch(f.name) and f.is_dir(follow_symlinks=False) and os.path.lexists(Path(f.path)/'round.json')) if self.folder else []
        except OSError:
            return []

    def round(self, name):
        """-> the round, or None when there is none with this name. Wrong when it cannot be read"""
        if name not in self.names():
            return None
        try:
            return Round(self.folder/name)
        except OSError:
            raise Wrong('the folder cannot be read') from None

    def rounds(self):
        """-> (the rounds, the ones that cannot be read with the reason). One broken round never stops the others"""
        good, bad = [], []
        for name in self.names():
            try:
                if (found := self.round(name)) and found.items:
                    good.append(found)
            except Wrong as no:
                bad.append((name, str(no)))
        return good, bad

    def left(self):
        """How many wait for a verdict, for Me. None: there are no rounds, so no link either"""
        good, bad = self.rounds()
        return sum(x.left for x in good) if good or bad else None

    def last(self, name):
        """-> (number, words) of what can be undone, or None"""
        steps = self.steps.get(name)
        return steps[-1][:2] if steps else None

    def say(self, name, ids, verdict, text='', only_new=False):
        """Keep a verdict, change it, or take it back with ''. only_new: leave alone what has a verdict already. -> how many changed"""
        text = text.replace('\r\n', '\n').strip() if verdict == AGAIN else ''
        if verdict not in (KEEP, AGAIN, '') or len(text) > MOST:
            raise Wrong(f'That is too long. At most {MOST} letters' if len(text) > MOST else 'The app does not know that answer')
        with self.lock:
            found = self.round(name)
            ids = [i for i in dict.fromkeys(ids) if found and i in found.items and not (only_new and found.items[i].verdict)]
            if not ids:
                return 0
            now, was = dt.datetime.now().astimezone().isoformat(timespec='seconds'), {i: found.verdicts.get(i) for i in ids}
            self.write(found, {i: {'id': i, 'verdict': verdict, 'text': text, 'when': now} if verdict else None for i in ids})
            self.count += 1
            what = found.items[ids[0]].name if len(ids) == 1 else f'{len(ids)} pictures'
            self.steps[name] = [*self.steps.get(name, []), (self.count, f"{what}: {({KEEP: 'kept', AGAIN: 'paint again', '': 'taken back'})[verdict]}", was)][-50:]
            return len(ids)

    def undo(self, name, number):
        """Only the last thing that was done, so an old page never undoes something else. -> the picture it was about, or None"""
        with self.lock:
            found, steps = self.round(name), self.steps.get(name)
            if not found or not steps or steps[-1][0] != number:
                return None
            self.write(found, steps[-1][2])
            return next(iter(steps.pop()[2]))

    def write(self, found, changes):
        """A half file first and then in the place of the old one, so there is always a whole one"""
        some = {i: x for i, x in {**found.verdicts, **changes}.items() if x}
        half = found.folder/'verdicts.json.half'
        try:
            with open(half, 'w', encoding='utf-8') as f:
                json.dump(some, f, ensure_ascii=False, indent=1)
                f.flush()
                os.fsync(f.fileno())
            os.replace(half, found.folder/'verdicts.json')
        except (OSError, UnicodeError):
            raise Wrong('This could not be saved') from None
