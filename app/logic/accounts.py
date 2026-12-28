"""Who may come in: accounts, devices that stay signed in, invites and passkeys. All in private/accounts.db, next to the kitchens and never in git.

There is one owner, made on the server with `python -m app.owner`. Everybody else comes in with an invite of the owner.
Of a password, an invite and a signed-in device we keep only a hash, so somebody who reads this file cannot come in with it.
"""
import collections
import datetime as dt
import hashlib
import re
import secrets
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import argon2

from .kitchen import PRIVATE, Store

STAYS = 180                                             # days a device stays signed in after its last visit
SHORTEST, LONGEST = 10, 200                             # letters of a password
NAME = re.compile(r'[^\W_](?:[\w.-]{0,28}[^\W_])')        # 2 to 30 letters and digits, and . - _ inside
MOST_PEOPLE, MOST_DAYS = 20, 30                         # of one invite
SCHEMA = '''
CREATE TABLE IF NOT EXISTS account (id TEXT PRIMARY KEY, name TEXT NOT NULL, same TEXT NOT NULL UNIQUE, kind TEXT NOT NULL CHECK (kind IN ('owner','member')), password TEXT NOT NULL,
  since TEXT NOT NULL, seen TEXT NOT NULL, invite INTEGER);
CREATE UNIQUE INDEX IF NOT EXISTS one_owner ON account (kind) WHERE kind = 'owner';
CREATE TABLE IF NOT EXISTS device (hash TEXT PRIMARY KEY, account TEXT NOT NULL REFERENCES account(id) ON DELETE CASCADE, since TEXT NOT NULL, seen TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS invite (id INTEGER PRIMARY KEY, hash TEXT NOT NULL UNIQUE, note TEXT NOT NULL, people INTEGER NOT NULL, used INTEGER NOT NULL DEFAULT 0, since TEXT NOT NULL, until TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS passkey (id INTEGER PRIMARY KEY, account TEXT NOT NULL REFERENCES account(id) ON DELETE CASCADE, credential BLOB NOT NULL UNIQUE, public_key BLOB NOT NULL,
  counter INTEGER NOT NULL, name TEXT NOT NULL, made TEXT NOT NULL, used TEXT);'''


RULES = {'name': 'A name has 2 to 30 letters or digits. In between also a dot, - or _.',
         'password': f'A password has at least {SHORTEST} letters. A short sentence is good.'}


class Refused(Exception):
    """No, with a sentence for the page"""
    def __init__(self, say, status=400): super().__init__(say); self.say, self.status = say, status


WRONG = 'That name and password do not belong together.'
BUSY = 'Too many people are signing in at this moment. Try again in a minute.'
WAIT = 'Too many tries. Wait 15 minutes and try again.'
NO_INVITE = 'This invite does not work (any more). Ask for a new link.'


@dataclass(frozen=True)
class Person:
    """Who is asking"""
    id: str
    name: str
    kind: str                                           # 'owner', 'member' or 'guest'
    @property
    def owner(self): return self.kind == 'owner'
    @property
    def guest(self): return self.kind == 'guest'


GUEST = Person('', '', 'guest')


@dataclass(frozen=True)
class Passkey:
    id: int
    name: str
    made: dt.date
    used: dt.date | None


@dataclass(frozen=True)
class Invite:
    id: int
    note: str
    people: int
    used: int
    until: dt.date
    joined: tuple                                       # the names of who came in with it


@dataclass(frozen=True)
class Look:
    """An invite, for who holds the link and did not use it yet"""
    says: str                                           # 'good', 'full', 'too old', or 'unknown': never made, or taken back by the owner
    group: bool = False
    left: int = 0                                       # places
    until: dt.date | None = None                        # the last day
    note: str = ''


@dataclass(frozen=True)
class Member:
    id: str
    name: str
    since: dt.date
    seen: dt.date


@dataclass(frozen=True)
class Account:
    """What stands on the page Me"""
    name: str
    kind: str
    since: dt.date
    devices: int
    passkeys: tuple
    invites: tuple                                      # these two are only filled for the owner
    members: tuple


class Limit:
    """At most so many times in so many seconds, for each key. In the memory only: an address of a visitor is never written down"""
    KEYS = 10_000

    def __init__(self, most, seconds, clock=time.monotonic):
        self.most, self.seconds, self.clock, self.lock, self.times = most, seconds, clock, threading.Lock(), collections.OrderedDict()

    def _recent(self, key):
        now, some = self.clock(), self.times.get(key, ())
        return [t for t in some if now - t < self.seconds]

    def full(self, key):
        with self.lock:
            return len(self._recent(key)) >= self.most

    def add(self, key):
        """-> was there still room?"""
        with self.lock:
            some = self._recent(key)
            room = len(some) < self.most
            if room:
                some.append(self.clock())
            self.times[key] = some
            self.times.move_to_end(key)
            while len(self.times) > self.KEYS:
                self.times.popitem(last=False)
            return room

    def forget(self, key):
        with self.lock:
            self.times.pop(key, None)


class Passwords:
    """argon2id. One check takes 64 MB for a moment, so there is one at a time, and only a few may wait"""
    WAITING = 5

    def __init__(self):
        self.argon = argon2.PasswordHasher(time_cost=2, memory_cost=65536, parallelism=1, hash_len=32, salt_len=16)
        self.one, self.places = threading.Lock(), threading.BoundedSemaphore(self.WAITING)
        self.nobody = None                              # for a name that does not exist: then the answer takes just as long

    def _alone(self, work):
        if not self.places.acquire(blocking=False):
            raise Refused(BUSY, 503)
        try:
            with self.one:
                return work()
        finally:
            self.places.release()

    def hash(self, password):
        return self._alone(lambda: self.argon.hash(password))

    def right(self, password, kept):
        def check():
            if kept is None and self.nobody is None:
                self.nobody = self.argon.hash(secrets.token_urlsafe())
            try:
                return self.argon.verify(kept or self.nobody, password) and kept is not None
            except argon2.exceptions.VerificationError:
                return False
        return self._alone(check)


def hashed(token):
    """Fine without argon2: nobody can guess a token of 32 random bytes"""
    return hashlib.sha256(token.encode()).hexdigest()


def same(name):
    """Anna and anna are one name"""
    return name.strip().casefold()


def good_name(name):
    name = name.strip()
    if not NAME.fullmatch(name):
        raise Refused(RULES['name'])
    return name


def good_password(password):
    if not SHORTEST <= len(password) <= LONGEST:
        raise Refused(RULES['password'])
    return password


class Accounts:
    def __init__(self, folder=None):
        path = ':memory:' if folder == ':memory:' else Path(folder or PRIVATE)/'accounts.db'
        if path != ':memory:':
            path.parent.mkdir(exist_ok=True)
            path.touch(mode=0o600)
        self.db = Store(path)
        self.db.execute('PRAGMA foreign_keys = ON')
        self.db.db.executescript(SCHEMA)
        self.passwords = Passwords()
        self.wrong = {'here': Limit(5, 900), 'address': Limit(20, 900), 'name': Limit(50, 900)}      # wrong passwords in a quarter of an hour: this name from this address, this address, this name
        self.looking = Limit(30, 900)                   # looks at an invite, from one address
        self.joining = Limit(10, 3600)                  # tries with an invite, from one address

    def today(self): return dt.date.today()

    # ---- coming in
    @property
    def ready(self):
        """Is there an owner?"""
        return bool(self.db.execute("SELECT 1 FROM account WHERE kind = 'owner'"))

    def make_owner(self, id, name, password):
        """Only for the command on the server"""
        if self.ready:
            raise Refused('There is an owner already.')
        self._add(id, good_name(name), 'owner', self.passwords.hash(good_password(password)))

    def _add(self, id, name, kind, password, invite=None):
        day = self.today().isoformat()
        try:
            with self.db as db:
                if kind == 'member':
                    took = db.execute('UPDATE invite SET used = used + 1 WHERE id = ? AND used < people AND until >= ?', (invite, day))
                    if not took.rowcount:
                        raise Refused(NO_INVITE)
                db.execute('INSERT INTO account VALUES (?,?,?,?,?,?,?,?)', (id, name, same(name), kind, password, day, day, invite))
        except sqlite3.IntegrityError:
            raise Refused('That name is taken. Choose another one.', 409)

    def sign_in(self, name, password, address=''):
        """-> a token for this device"""
        name = same(name)
        keys = {'here': (name, address), 'address': address, 'name': name}
        if any(self.wrong[x].full(key) for x, key in keys.items()):
            raise Refused(WAIT, 429)
        found = self.db.execute('SELECT id, password FROM account WHERE same = ?', (name,)).fetchone()
        if not self.passwords.right(password[:LONGEST + 1], found and found[1]):
            for x, key in keys.items():
                self.wrong[x].add(key)
            raise Refused(WRONG, 401)
        self.wrong['here'].forget(keys['here'])
        return self.remember(found[0])

    def remember(self, account):
        """A new device -> its token. The device keeps the token, we keep the hash."""
        token, day = secrets.token_urlsafe(32), self.today()
        with self.db as db:
            db.execute('DELETE FROM device WHERE seen < ?', ((day - dt.timedelta(days=STAYS)).isoformat(),))
            db.execute('INSERT INTO device VALUES (?,?,?,?)', (hashed(token), account, day.isoformat(), day.isoformat()))
            db.execute('UPDATE account SET seen = ? WHERE id = ?', (day.isoformat(), account))
        return token

    def who(self, token):
        """-> (Person, is this its first visit today?). GUEST when the device is not signed in (any more)"""
        found = self.db.execute('SELECT id, name, kind, device.seen FROM device JOIN account ON account.id = account WHERE hash = ?', (hashed(token),)).fetchone() if token else None
        day = self.today()
        if not found or dt.date.fromisoformat(found[3]) < day - dt.timedelta(days=STAYS):
            return GUEST, False
        first = found[3] != day.isoformat()
        if first:
            with self.db as db:
                db.execute('UPDATE device SET seen = ? WHERE hash = ?', (day.isoformat(), hashed(token)))
                db.execute('UPDATE account SET seen = ? WHERE id = ?', (day.isoformat(), found[0]))
        return Person(*found[:3]), first

    def sign_out(self, token, everywhere=False):
        with self.db as db:
            if everywhere:
                db.execute('DELETE FROM device WHERE account = (SELECT account FROM device WHERE hash = ?)', (hashed(token),))
            db.execute('DELETE FROM device WHERE hash = ?', (hashed(token),))

    # ---- invites
    def invite(self, me, people, days, note=''):
        """-> (the token for the link, Invite). The token is shown once"""
        self._only_owner(me)
        if not (1 <= people <= MOST_PEOPLE and 1 <= days <= MOST_DAYS):
            raise Refused(f'An invite is for 1 to {MOST_PEOPLE} people and 1 to {MOST_DAYS} days.')
        token, day = secrets.token_urlsafe(32), self.today()
        with self.db as db:
            n = db.execute('INSERT INTO invite (hash, note, people, since, until) VALUES (?,?,?,?,?)', (hashed(token), ' '.join(note.split())[:80], people, day.isoformat(), (day + dt.timedelta(days=days)).isoformat())).lastrowid
        return token, next(x for x in self.invites() if x.id == n)

    def invites(self):
        joined = collections.defaultdict(list)
        for n, name in self.db.execute('SELECT invite, name FROM account WHERE invite IS NOT NULL ORDER BY same'):
            joined[n].append(name)
        return tuple(Invite(n, note, people, used, dt.date.fromisoformat(until), tuple(joined[n])) for n, note, people, used, until in self.db.execute('SELECT id, note, people, used, until FROM invite ORDER BY id DESC'))

    def look(self, token, address=''):
        """-> Look. It uses nothing"""
        if not self.looking.add(address):
            raise Refused(WAIT, 429)
        found = self.db.execute('SELECT people, used, until, note FROM invite WHERE hash = ?', (hashed(token),)).fetchone()
        if not found:
            return Look('unknown')
        people, used, until, note = found
        return Look('too old' if until < self.today().isoformat() else 'full' if used >= people else 'good', people > 1, people - used, dt.date.fromisoformat(until), note)

    def drop_invite(self, me, n):
        """The link stops working. Who came in with it, stays"""
        self._only_owner(me)
        with self.db as db:
            db.execute('DELETE FROM invite WHERE id = ?', (n,))

    def join(self, token, name, password, address=''):
        """A new member -> a token for this device"""
        if not self.joining.add(address):
            raise Refused(WAIT, 429)
        found = self.db.execute('SELECT id FROM invite WHERE hash = ? AND used < people AND until >= ?', (hashed(token), self.today().isoformat())).fetchone()
        if not found:
            raise Refused(NO_INVITE)
        name, id = good_name(name), secrets.token_hex(16)
        self._add(id, name, 'member', self.passwords.hash(good_password(password)), found[0])
        return self.remember(id)

    # ---- your account
    def account(self, me):
        if me.guest or not (found := self.db.execute('SELECT name, kind, since FROM account WHERE id = ?', (me.id,)).fetchone()):
            return None
        date = dt.date.fromisoformat
        keys = tuple(Passkey(n, name, date(made), date(used) if used else None) for n, name, made, used in self.db.execute('SELECT id, name, made, used FROM passkey WHERE account = ? ORDER BY id', (me.id,)))
        members = tuple(Member(id, name, date(since), date(seen)) for id, name, since, seen in self.db.execute("SELECT id, name, since, seen FROM account WHERE kind = 'member' ORDER BY same")) if me.owner else ()
        return Account(found[0], found[1], date(found[2]), self.db.execute('SELECT count(*) FROM device WHERE account = ?', (me.id,)).fetchone()[0], keys, self.invites() if me.owner else (), members)

    def check(self, me, password):
        """Is it really you? Before something that cannot be taken back"""
        if self.wrong['here'].full(me.id):
            raise Refused(WAIT, 429)
        found = self.db.execute('SELECT password FROM account WHERE id = ?', (me.id,)).fetchone()
        if not self.passwords.right(password[:LONGEST + 1], found and found[0]):
            self.wrong['here'].add(me.id)
            raise Refused('That is not your password.', 401)

    def change_password(self, me, old, new, keep):
        """keep: the token of this device. All others are signed out"""
        self.check(me, old)
        self.set_password(me.id, new, keep)

    def set_password(self, id, new, keep=''):
        kept = self.passwords.hash(good_password(new))
        with self.db as db:
            db.execute('UPDATE account SET password = ? WHERE id = ?', (kept, id))
            db.execute('DELETE FROM device WHERE account = ? AND hash != ?', (id, hashed(keep)))

    def id_of(self, name):
        found = self.db.execute('SELECT id FROM account WHERE same = ?', (same(name),)).fetchone()
        return found and found[0]

    def leave(self, me, password):
        """Your account and everything that hangs on it. The kitchen file is for Kitchens.drop"""
        if me.owner:
            raise Refused('The owner cannot leave: then nobody could invite people any more.')
        self.check(me, password)
        self._delete(me.id)

    def drop_member(self, me, id, name):
        """name: typed again by the owner, so a slip of the finger deletes nobody"""
        self._only_owner(me)
        found = self.db.execute("SELECT same FROM account WHERE id = ? AND kind = 'member'", (id,)).fetchone()
        if not found or found[0] != same(name):
            raise Refused('That is not the name of this member. Nobody was deleted.')
        self._delete(id)

    def _delete(self, id):
        with self.db as db:
            db.execute("DELETE FROM account WHERE id = ? AND kind = 'member'", (id,))

    def _only_owner(self, me):
        if not me.owner:
            raise Refused('Only the owner can do that.', 403)

    # ---- passkeys: what we keep of them. The checking is in passkeys.py
    def add_passkey(self, me, credential, public_key, counter, name):
        if self.db.execute('SELECT count(*) FROM passkey WHERE account = ?', (me.id,)).fetchone()[0] >= 20:
            raise Refused('You have 20 passkeys. Take one away first.')
        try:
            with self.db as db:
                db.execute('INSERT INTO passkey (account, credential, public_key, counter, name, made) VALUES (?,?,?,?,?,?)', (me.id, credential, public_key, counter, ' '.join(name.split())[:40] or 'Passkey', self.today().isoformat()))
        except sqlite3.IntegrityError:
            raise Refused('We know this passkey already.')

    def credentials(self, me): return [bytes(x) for x, in self.db.execute('SELECT credential FROM passkey WHERE account = ?', (me.id,))]

    def passkey(self, credential):
        """-> (id, account, public key, counter) or None"""
        return self.db.execute('SELECT id, account, public_key, counter FROM passkey WHERE credential = ?', (credential,)).fetchone()

    def used_passkey(self, n, counter):
        with self.db as db:
            db.execute('UPDATE passkey SET counter = ?, used = ? WHERE id = ?', (counter, self.today().isoformat(), n))

    def drop_passkey(self, me, n):
        with self.db as db:
            db.execute('DELETE FROM passkey WHERE id = ? AND account = ?', (n, me.id))
