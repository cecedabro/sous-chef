"""A kitchen for each person: private/kitchens/<account>.db. And `Mine`, which stands for the kitchen of whoever is asking."""
import contextlib
import os
import re
import sqlite3
import threading
from contextvars import ContextVar
from pathlib import Path

from .accounts import GUEST, Person
from .kitchen import PRIVATE, Kitchen

ASKING = ContextVar('asking')                           # (Person, Kitchen) of this one question. Nothing is in it by itself, so a forgotten check is an error and never the kitchen of somebody else


def guest_kitchen():
    """Empty, the same for every guest, and locked by the database itself: whoever tries to save gets an error"""
    kitchen = Kitchen(':memory:')
    kitchen.db.execute('PRAGMA query_only = ON')
    return kitchen


class Kitchens:
    def __init__(self, folder=None):
        self.folder, self.lock, self.open, self.empty = Path(folder or PRIVATE)/'kitchens', threading.Lock(), {}, guest_kitchen()
        self.gone = set()                               # who left while the app runs: a page that was still busy may not make the file again

    def file(self, id):
        if not re.fullmatch('[0-9a-f]{32}', id):
            raise ValueError('that is no account')
        return self.folder/f'{id}.db'

    def of(self, person):
        if person.guest or person.id in self.gone:
            return self.empty
        with self.lock:
            if person.id not in self.open:
                file = self.file(person.id)
                self.folder.mkdir(mode=0o700, exist_ok=True)
                file.touch(mode=0o600)
                self.open[person.id] = Kitchen(file)
            return self.open[person.id]

    def drop(self, id):
        """The kitchen of somebody who left"""
        file = self.file(id)
        with self.lock:
            self.gone.add(id)
            if kitchen := self.open.pop(id, None):
                with kitchen.db.lock:
                    kitchen.db.db.close()
            for some in (file, *(file.with_name(file.name + x) for x in ('-journal', '-wal', '-shm'))):
                some.unlink(missing_ok=True)

    def adopt(self, old, id):
        """Copy a kitchen from before there were accounts to this account. The old file is only read, and it stays. -> how many rows it has"""
        new = self.file(id)
        self.folder.mkdir(mode=0o700, exist_ok=True)
        if new.exists():
            raise ValueError('this account has a kitchen already')
        half = new.with_suffix('.half')
        half.unlink(missing_ok=True)
        half.touch(mode=0o600)
        with contextlib.closing(sqlite3.connect(f'{Path(old).resolve().as_uri()}?mode=ro', uri=True)) as source, contextlib.closing(sqlite3.connect(half)) as target:
            source.backup(target)
            was, now = content(source), content(target)
            if target.execute('PRAGMA integrity_check').fetchone()[0] != 'ok' or was != now:
                half.unlink()
                raise ValueError('the copy is not the same as the old kitchen, so nothing was changed')
        os.replace(half, new)
        return sum(len(rows) for rows in now.values())


def content(db):
    """{table: every row}, to compare two kitchens"""
    tables = [t for t, in db.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
    return {t: sorted(map(repr, db.execute(f'SELECT rowid, * FROM "{t}"'))) for t in tables}


class Mine:
    """Looks like a Kitchen, and is always the one of who is asking. A page can keep it: it holds nothing itself."""
    def __getattr__(self, name): return getattr(ASKING.get()[1], name)
    def __setattr__(self, name, value): raise AttributeError('this is the kitchen of whoever asks; nothing may be kept on it')


def asking() -> Person: return ASKING.get((GUEST, None))[0]


@contextlib.contextmanager
def serving(person, kitchen):
    """Everything inside is for this person"""
    before = ASKING.set((person, kitchen))
    try:
        yield
    finally:
        ASKING.reset(before)
