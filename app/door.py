"""At the door: who is asking, what may they open, and is it not too much? Every question to the app comes past here, before any page.

Closed by default. A new page is for members until it is in GUESTS, and a new button never works for a guest.
"""
import ipaddress
import os
import re
import threading
from pathlib import Path
from urllib.parse import quote, urlsplit

from fastapi.responses import PlainTextResponse, RedirectResponse

from .logic.accounts import GUEST, STAYS, Limit, Person
from .logic.kitchens import serving

# What a guest may open. 'x/' = everything below it too
GUESTS = ('/start', '/join', '/cook', '/recipe/', '/learn', '/learn/', '/read/', '/exact/', '/surprise/', '/suggest', '/sources')
GUESTS_SEND = ('/sign-in', '/join', '/join/look', '/passkeys/ask', '/passkeys/sign-in')
OWNER = ('/ask', '/idea/', '/elements', '/invites', '/invites/', '/members/', '/judge', '/judge/')
FOR_A_SCRIPT = ('/cooking/tick', '/ask', '/suggest', '/join/look', '/passkeys/')          # these want an answer, not another page
ROOT = Path(__file__).resolve().parent.parent
OPEN_NOTES = ('docs/01-what-makes-a-great-cook.md', 'docs/06-engine.md')      # of our own notes, what the pages Sources and Taste lead to. The rest of docs/ is for the owner
ADDRESS = os.environ.get('SOUS_CHEF_ADDRESS_HEADER', '')                    # the header with the address of the visitor. Only when every visitor comes through a server that writes it itself
LOCAL = ('localhost', '127.0.0.1')


def on(path, some):
    return any(path == x or x.endswith('/') and path.startswith(x) for x in some)


def note(path):
    """Is this one of our working notes? Of the file that would really open, so ../ does not help"""
    if not path.startswith('/read/') or '\0' in path:
        return False
    try:
        file = (ROOT/path.removeprefix('/read/')).resolve().relative_to(ROOT).as_posix()
    except (ValueError, OSError):
        return False                                    # outside the app: the page itself says no
    return file not in OPEN_NOTES and (file.lower().startswith('docs/') or file.lower().endswith('claude.md'))


def for_guests(url):
    """This page when a guest may open it, else Cook: where "go on as a guest" leads to"""
    path = urlsplit(url).path if re.match(r'/(?![/\\])', url) else ''
    return url if on(path, GUESTS) and path not in ('/start', '/join', '/suggest') else '/cook'


def address(request):
    """Of the visitor, for the limits. An IPv6 network counts as one visitor: it has more addresses than anybody can count"""
    said = request.headers.get(ADDRESS, '').strip() if ADDRESS else ''
    try:
        found = ipaddress.ip_address(said or request.client.host)
    except (ValueError, AttributeError):
        return 'unknown'
    return str(ipaddress.ip_network((found, 64), strict=False)) if found.version == 6 and not found.ipv4_mapped else str(found)


def host(request):
    """The name without the port. web.py let only our own names in"""
    return request.headers['host'].lower().partition(':')[0]


class Door:
    AT_ONCE = 6                                         # pages for guests at the same moment. Members always go first

    def __init__(self, c):
        self.c, self.lock, self.busy = c, threading.Lock(), 0
        self.pages, self.typing = Limit(60, 60), Limit(240, 60)          # of one address in a minute: pages, and words while you type
        self.keys = Limit(20, 900)                      # passkeys that did not work
        self.public = os.environ.get('SOUS_CHEF_PUBLIC', '').rstrip('/')     # such as https://kitchen.example.org: the address for the links of invites. Without it the one you are on

    # ---- the cookie of a device
    def cookie(self, request):
        """Outside your own computer only over https, and then no other site under the same domain can set it"""
        return 'sous-chef' if host(request) in LOCAL else '__Host-sous-chef'

    def token(self, request): return request.cookies.get(self.cookie(request), '')

    def let_in(self, request, response, token):
        response.set_cookie(self.cookie(request), token, max_age=STAYS * 86400, path='/', httponly=True, samesite='lax', secure=host(request) not in LOCAL)
        return response

    def let_out(self, request, response):
        response.delete_cookie(self.cookie(request), path='/', httponly=True, samesite='lax', secure=host(request) not in LOCAL)
        return response

    # ---- every question
    async def answer(self, request, call_next):
        path = request.scope['path']                    # the one that the routes use
        if path.startswith('/static/'):
            return await call_next(request)
        if self.c.only is not None:                     # the tests: one kitchen, no accounts
            with serving(Person('', '', 'owner'), self.c.only):
                return await call_next(request)
        me, first = self.c.accounts.who(self.token(request))
        with serving(me, self.c.kitchens.of(me)):
            if me.guest:
                response = self.stop(request, path) or await self.for_a_guest(request, call_next)
            elif on(path, OWNER) and not me.owner:
                response = PlainTextResponse('Only the owner can do that.', 403)
            elif note(path) and not me.owner:
                response = self.c.show(request, 'lost', 404)
            else:
                response = await call_next(request)
        if first and not any(k == b'set-cookie' for k, _ in response.raw_headers):
            self.let_in(request, response, self.token(request))              # so the browser keeps it as long as we do
        return response

    def stop(self, request, path):
        """-> the answer for a guest who may not have this, or None"""
        if not on(path, GUESTS if request.method in ('GET', 'HEAD') else GUESTS_SEND):
            return self.closed(request)
        if not (self.typing if path == '/suggest' else self.pages).add(address(request)):
            return PlainTextResponse('That is a lot at once. Wait a minute, please.', 429, {'Retry-After': '60'})
        if note(path):
            return self.c.show(request, 'lost', 404)

    async def for_a_guest(self, request, call_next):
        """Searching costs time, and strangers may not take it from the members"""
        with self.lock:
            if self.busy >= self.AT_ONCE:
                return PlainTextResponse('It is busy. Try again in a moment, please.', 503, {'Retry-After': '5'})
            self.busy += 1
        try:
            return await call_next(request)
        finally:
            with self.lock:
                self.busy -= 1

    def closed(self, request):
        """To the start page, and back again after signing in"""
        path, query, why = request.scope['path'], request.scope['query_string'].decode('latin-1'), 'open'
        if on(path, FOR_A_SCRIPT):
            return PlainTextResponse('For this you need an account.', 401)
        if request.method not in ('GET', 'HEAD'):
            came = re.fullmatch(r'https?://([^/?#]+)(/[^?#]*)(?:\?([^#]*))?(?:#.*)?', request.headers.get('referer', ''))
            path, query, why = *((came[2], came[3]) if came and came[1] == request.headers['host'] else ('/', '')), 'save'
        if path in ('/', '/start') and request.method in ('GET', 'HEAD'):
            return RedirectResponse('/start', 303)
        return RedirectResponse(f"/start?back={quote(path + ('?' + query if query else ''), safe='')}&why={why}", 303)
