"""The stock level "medium", and a kitchen file of 0.12.0 that learns it without losing anything"""
import sqlite3
import tempfile
import threading
import unittest
from contextlib import closing
from pathlib import Path
from unittest import mock

from app.logic import kitchen as kk
from app.logic.kitchen import Kitchen
from app.logic.accounts import Person
from app.logic.kitchens import Kitchens

OLD = Path(__file__).parent/'old/kitchen-0.12.0.sql'


class Broken(sqlite3.Connection):
    """Stops at one step of the renewal, as when the power goes"""
    at = ''

    def execute(self, query, *more):
        if self.at and query.startswith(self.at):
            raise sqlite3.OperationalError('broken')
        return super().execute(query, *more)


def read(file):
    """Everything in it: {table: (its columns, its rows)}, and how event is declared"""
    with closing(sqlite3.connect(file)) as db:
        tables = [t for t, in db.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name")]
        said = db.execute("SELECT sql FROM sqlite_master WHERE name = 'event'").fetchone()[0]
        return {t: ([r[1:] for r in db.execute(f'PRAGMA table_info({t})')], db.execute(f'SELECT rowid, * FROM {t} ORDER BY rowid').fetchall()) for t in tables}, said


class OldKitchen(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.file = self.old('kitchen.db')

    def old(self, name, more=''):
        file = Path(self.folder.name)/name
        file.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(file)) as db:
            db.executescript(OLD.read_text(encoding='utf-8') + more)
        return file

    def open(self, file):
        k = Kitchen(file)
        self.addCleanup(k.db.db.close)
        return k

    def test_nothing_is_lost(self):
        before, said = read(self.file)
        self.assertNotIn('medium', said)
        self.assertEqual(len(before['event'][1]), 9)
        k = self.open(self.file)
        after, said = read(self.file)
        self.assertEqual(after, before)
        self.assertIn("'medium'", said)
        self.assertEqual({i: x.level for i, x in k.stock().items()}, {'salmon': 'low', 'rice': 'have', 'pea': 'have'})
        k.put('rice', 'medium')
        self.assertEqual(k.stock()['rice'].level, 'medium')
        self.assertRaises(sqlite3.IntegrityError, k.put, 'rice', 'half')
        k.undo(8)                                                            # the dish that was cooked in the old version
        self.assertEqual({k.stock()[i].level for i in ('salmon', 'lemon')}, {'have', 'low'})

    def test_each_person_when_they_come(self):
        olga, anna = (Person(x * 32, name, 'member') for x, name in (('a', 'Olga'), ('b', 'Anna')))
        files = [self.old(f'kitchens/{p.id}.db') for p in (olga, anna)]
        before, everybody = read(files[0])[0], Kitchens(files[0].parent.parent)
        for p in (olga, anna):
            everybody.of(p).put('leek', 'medium')
            self.addCleanup(everybody.of(p).db.db.close)
            self.assertIn("'medium'", read(files[0])[1])
            self.assertEqual("'medium'" in read(files[1])[1], p is anna)     # hers only when she comes
        for f in files:
            now = read(f)[0]
            self.assertEqual((now['event'][1][:9], now['meal']), (before['event'][1], before['meal']))

    def test_twice_changes_nothing(self):
        self.open(self.file).db.db.close()
        before = self.file.read_bytes()
        self.open(self.file).db.db.close()
        self.assertEqual(self.file.read_bytes(), before)

    def test_a_column_that_we_do_not_know_stays(self):
        file = self.old('more.db', "ALTER TABLE event ADD COLUMN note TEXT DEFAULT 'x'; UPDATE event SET note = 'mine' WHERE id = 3;")
        before, _ = read(file)
        self.open(file)
        self.assertEqual(read(file)[0], before)

    def test_when_it_breaks_nothing_has_changed(self):
        before = read(self.file)
        real = sqlite3.connect
        for at in ('CREATE TABLE event_new', 'INSERT INTO event_new', 'SELECT * FROM event_new', 'DROP TABLE event', 'ALTER TABLE event_new'):
            broken = type('Now', (Broken,), {'at': at})
            with mock.patch.object(kk.sqlite3, 'connect', lambda path, **more: real(path, **more, **({} if path == ':memory:' else {'factory': broken}))):
                self.assertRaises(sqlite3.OperationalError, Kitchen, self.file)
            self.assertEqual(read(self.file), before, at)
        self.open(self.file)                                                 # and after that it just works
        self.assertEqual(read(self.file)[0], before[0])

    def test_a_copy_that_is_not_the_same(self):
        class Forgets(sqlite3.Connection):
            def execute(self, query, *more):
                return super().execute(query + (' WHERE id > 1' if query.startswith('INSERT INTO event_new') else ''), *more)
        before, real = read(self.file), sqlite3.connect
        with mock.patch.object(kk.sqlite3, 'connect', lambda path, **more: real(path, **more, **({} if path == ':memory:' else {'factory': Forgets}))):
            self.assertRaisesRegex(RuntimeError, 'not the same', Kitchen, self.file)
        self.assertEqual(read(self.file), before)

    def test_a_table_that_we_do_not_know(self):
        for rule, stops in (("CHECK (level = 'have' OR level = 'low' OR level = 'gone')", True), ('', False)):
            file = Path(self.folder.name)/f'strange-{stops}.db'
            with closing(sqlite3.connect(file)) as db:
                db.executescript(OLD.read_text(encoding='utf-8').replace("CHECK (level IN ('have','low','gone'))", rule))
            before = read(file)
            if stops:
                self.assertRaisesRegex(RuntimeError, 'not as we know it', Kitchen, file)
            else:
                k = self.open(file)
            self.assertEqual(read(file), before)
        k.put('rice', 'medium')                                              # without a rule nothing has to change
        self.assertEqual(k.stock()['rice'].level, 'medium')

    def test_opened_by_many_at_once(self):
        before, wrong, ready = read(self.file)[0], [], threading.Barrier(6)

        def one():
            ready.wait()
            try:
                Kitchen(self.file).db.db.close()
            except Exception as e:
                wrong.append(e)
        some = [threading.Thread(target=one) for _ in range(6)]
        [t.start() for t in some]
        [t.join() for t in some]
        self.assertEqual((wrong, read(self.file)[0]), ([], before))


class Levels(unittest.TestCase):
    def test_cooking_takes_one_step(self):
        k = Kitchen(':memory:')
        k.put('salmon')
        seen = []
        for _ in range(4):
            batch, _ = k.cooked('x', 'X', [], ['salmon'])
            seen.append(k.stock()['salmon'].level if 'salmon' in k.stock() else 'gone')
        self.assertEqual(seen, ['medium', 'low', 'gone', 'gone'])
        k.undo(batch - 1)
        self.assertEqual(k.stock()['salmon'].level, 'low')

    def test_medium_is_in_stock(self):
        k = Kitchen(':memory:')
        added = k.put('salmon', place='freezer')
        k.put('salmon', 'medium', 'freezer')
        self.assertEqual((list(k.stock()), list(k.frozen_since()), list(k.dates())), (['salmon'],) * 3)
        self.assertTrue(added)


if __name__ == '__main__':
    unittest.main()
