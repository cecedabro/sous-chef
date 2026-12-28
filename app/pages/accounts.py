"""Coming in and going out: the start page, invites, passkeys, and leaving. Who may open what is in app/door.py."""
from fastapi import Form, Request
from fastapi.responses import JSONResponse, Response

from ..door import address, for_guests, host
from ..logic import passkeys
from ..logic.accounts import RULES, Refused
from ..logic.passkeys import Questions


def add(app, c):
    accounts, door, questions = c.accounts, app.state.door, Questions()
    if not accounts:                                                       # the tests with one kitchen
        return

    def inside(request, token, to='/'):
        return door.let_in(request, c.go(to), token)

    def mine_again(refused):
        """Back to Me with what went wrong. Nothing secret is in these sentences"""
        return c.go('/me', refused.say)

    # ---- in and out
    def start(request, back, error='', name='', status=200, why=''):
        """error and name never come from the address: a link could then put words in our mouth"""
        return c.show(request, 'start', status, ready=accounts.ready, after=back[:500], guest_to=for_guests(back[:500]), why=why if why in ('save', 'open') else '', error=error, name=name)

    @app.get('/start')
    def start_page(request: Request, back: str = '/', why: str = ''):
        return start(request, back, why=why)

    @app.post('/sign-in')
    def sign_in(request: Request, name: str = Form(''), password: str = Form(''), back: str = Form('/')):
        try:
            return inside(request, accounts.sign_in(name[:100], password, address(request)), back)
        except Refused as no:
            return start(request, back, no.say, name[:100], no.status)

    @app.post('/sign-out')
    def sign_out(request: Request, everywhere: str = Form('')):
        accounts.sign_out(door.token(request), bool(everywhere))
        return door.let_out(request, c.go('/start', 'You are signed out' + (' on all your devices' if everywhere else '')))

    def join(request, token='', name='', error='', status=200):
        return c.show(request, 'join', status, token=token, name=name, error=error, rules=RULES)

    @app.get('/join')
    def join_page(request: Request):
        """The code of the invite is behind the # of the link, which a browser never sends. So it is in no log"""
        return join(request)

    @app.post('/join/look')
    def look(request: Request, token: str = Form('')):
        """For a script on the join page: only a browser knows the code"""
        try:
            return accounts.look(token[:200], address(request))
        except Refused as no:
            return told(no)

    @app.post('/join')
    def joined(request: Request, token: str = Form(''), name: str = Form(''), password: str = Form('')):
        try:
            return inside(request, accounts.join(token[:200], name[:100], password, address(request)), '/welcome')
        except Refused as no:
            return join(request, token[:200], name[:100], no.say, no.status)

    @app.get('/welcome')
    def welcome(request: Request):
        """Once, after joining: a passkey, or not now"""
        return c.show(request, 'welcome') if passkeys.domain_of(host(request)) else c.go('/')

    # ---- your account
    @app.post('/account/password')
    def password(request: Request, old: str = Form(''), new: str = Form('')):
        try:
            accounts.change_password(c.me, old, new, door.token(request))
        except Refused as no:
            return mine_again(no)
        return c.go('/me', 'Your password is changed. Your other devices are signed out')

    @app.post('/account/delete')
    def leave(request: Request, password: str = Form('')):
        me = c.me
        try:
            accounts.leave(me, password)
        except Refused as no:
            return mine_again(no)
        c.kitchens.drop(me.id)
        return door.let_out(request, c.go('/start', 'Your account and your kitchen are deleted'))

    # ---- the owner: invites and members
    @app.post('/invites')
    def invite(request: Request, people: int = Form(1), days: int = Form(7), note: str = Form('')):
        try:
            token, made = accounts.invite(c.me, people, days, note)
        except Refused as no:
            return mine_again(no)
        site = door.public or f"{'http' if host(request) in ('localhost', '127.0.0.1') else 'https'}://{request.headers['host']}"
        return c.show(request, 'invite', link=f'{site}/join#{token}', invite=made)

    @app.post('/invites/drop')
    def drop_invite(invite: int = Form(...)):
        accounts.drop_invite(c.me, invite)
        return c.go('/me', 'That link does not work any more')

    @app.post('/members/drop')
    def drop_member(member: str = Form(...), name: str = Form('')):
        try:
            accounts.drop_member(c.me, member, name)
        except Refused as no:
            return mine_again(no)
        c.kitchens.drop(member)
        return c.go('/me', f'{name} and their kitchen are deleted')

    # ---- passkeys. The browser part is app/static/passkeys.js
    def where(request):
        """-> (the domain of the passkey, the exact address it must come from)"""
        name = host(request)
        if not (domain := passkeys.domain_of(name)):
            raise Refused('This address cannot use passkeys. Your password works.')
        return domain, f"{'http' if name == 'localhost' else 'https'}://{request.headers['host']}"

    def asked(request, question, kind, account=''):
        text, challenge = question
        response = Response(text, media_type='application/json')
        response.set_cookie(door.cookie(request) + '-passkey', questions.ask(kind, account, challenge), max_age=Questions.SECONDS, path='/', httponly=True, samesite='strict', secure=host(request) != 'localhost')
        return response

    def answered(request, kind, account=''):
        if not (challenge := questions.take(request.cookies.get(door.cookie(request) + '-passkey'), kind, account)):
            raise Refused(passkeys.NOT_YOU)
        return challenge

    def told(no): return JSONResponse({'ok': False, 'error': no.say}, no.status)

    @app.post('/passkeys/new')
    def new_passkey(request: Request):
        try:
            return asked(request, passkeys.to_add(where(request)[0], c.me, accounts.credentials(c.me)), 'add', c.me.id)
        except Refused as no:
            return told(no)

    @app.post('/passkeys/add')
    async def add_passkey(request: Request):
        try:
            credential, name = passkeys.read(await request.body())
            accounts.add_passkey(c.me, *passkeys.added(*where(request), credential, answered(request, 'add', c.me.id)), name)
        except Refused as no:
            return told(no)
        return {'ok': True}

    @app.post('/passkeys/ask')
    def ask_passkey(request: Request):
        try:
            return asked(request, passkeys.to_sign_in(where(request)[0]), 'sign in')
        except Refused as no:
            return told(no)

    @app.post('/passkeys/sign-in')
    async def with_passkey(request: Request):
        try:
            if door.keys.full(address(request)):
                raise Refused('Too many tries. Wait 15 minutes and try again.', 429)
            try:
                credential, _ = passkeys.read(await request.body())
                account = passkeys.signed_in(accounts, *where(request), credential, answered(request, 'sign in'))
            except Refused:
                door.keys.add(address(request))
                raise
        except Refused as no:
            return told(no)
        return door.let_in(request, JSONResponse({'ok': True}), accounts.remember(account))

    @app.post('/passkeys/drop')
    def drop_passkey(passkey: int = Form(...)):
        accounts.drop_passkey(c.me, passkey)
        return c.go('/me', 'That passkey does not work here any more. Take it out of your phone or password manager too')
