"""Puts the app together. Start: .venv/bin/python -m app

Each part of the app has its own file in app/pages/. What they share is in app/context.py.
"""
import os
import re
import sqlite3

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware

from .context import HERE, Context
from .door import Door
from .pages import accounts, cook, elements, foods, judge, kitchen as kitchen_page, learn, recipe, settings, shopping, sources, week

HOSTS = {'127.0.0.1', 'localhost'} | set(os.environ.get('SOUS_CHEF_HOSTS', '').split())          # the names this app answers to
MOST = 100_000                                                             # bytes of one form; nothing here is ever that long
HEADERS = {
    'Content-Security-Policy': "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; frame-ancestors 'none'; form-action 'self'; base-uri 'none'",
    'X-Content-Type-Options': 'nosniff',
    'Referrer-Policy': 'same-origin',
}


def known_host(request):
    """Exactly one of our names, and maybe a port. Nothing else: from a Host such as "localhost/cook?" the framework would make another address than the one that opens"""
    said = request.headers.getlist('host')
    name = len(said) == 1 and re.fullmatch(r'([a-z0-9.-]+)(?::[0-9]{1,5})?', said[0].lower())
    return bool(name) and name[1] in HOSTS


class Smaller(GZipMiddleware):
    """Pages and the stylesheet go over the line about ten times smaller. Pictures are small already"""
    async def __call__(self, scope, receive, send):
        await (self.app if scope.get('path', '').startswith(('/static/art/', '/judge/picture/')) else super().__call__)(scope, receive, send)


def create(kitchen=None, send=None, private=None):
    """All three are for the tests: one kitchen without accounts, a pretend AI, and another folder than private/"""
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    c = Context(kitchen, send, private)
    door = Door(c)
    app.state.kitchen, app.state.finder, app.state.k, app.state.tonight, app.state.context, app.state.door = c.kitchen if kitchen is None else kitchen, c.finder, c.k, c.tonight, c, door
    app.mount('/static', StaticFiles(directory=HERE/'static'), name='static')

    @app.middleware('http')
    async def only_here(request: Request, call_next):
        """No other website may read or change your kitchen through your browser"""
        if request.scope['path'] == '/healthz':                                 # for the server; says nothing about you
            return PlainTextResponse('ok')
        if not known_host(request):
            return PlainTextResponse('Not under this name.', 403)
        path = request.scope['path']                                       # what the routes use. Never request.url: that is made with the Host that somebody sent
        if request.method != 'GET' and request.headers.get('origin') not in [f'{x}://{request.headers["host"]}' for x in ('http', 'https')]:
            return PlainTextResponse('This did not come from the app itself.', 403)
        if request.method != 'GET':
            size = request.headers.get('content-length', '')
            if not size.isdecimal() or int(size) > MOST:                   # the server itself holds a body to the length it says
                return PlainTextResponse('Too much at once.', 413)
        response = await door.answer(request, call_next)
        response.headers.update(HEADERS)
        static = path.startswith('/static/') and response.status_code < 400
        if static and path.startswith('/static/art/'):
            response.headers['Cache-Control'] = 'max-age=604800'           # a week: pictures hardly change
        elif static and request.scope['query_string'] == b'v=' + c.version.encode():
            response.headers['Cache-Control'] = 'max-age=31536000, immutable'                 # a change gives it a new address
        else:
            response.headers['Cache-Control'] = 'no-cache' if static else 'private, no-cache'      # always ask: your kitchen may have changed. private: no server in between may keep it
        return response

    app.add_middleware(Smaller, minimum_size=1000, compresslevel=5)

    for page in (kitchen_page, recipe, cook, shopping, foods, learn, week, sources, settings, judge, elements, accounts):
        page.add(app, c)

    @app.exception_handler(RequestValidationError)                         # ?page=abc
    @app.exception_handler(OverflowError)                                  # a number of thirty digits
    @app.exception_handler(404)
    def lost(request: Request, _):
        if request.scope['path'].startswith('/static/'):                   # a file, for which nobody asks who you are
            return PlainTextResponse('Not here.', 404)
        return c.show(request, 'lost', 404)

    @app.exception_handler(sqlite3.OperationalError)
    def not_kept(request: Request, error):
        """A guest who comes past the list in door.py is stopped by the database itself"""
        if not c.me.guest:
            raise error
        return door.closed(request)

    @app.exception_handler(400)
    def not_like_that(request: Request, error):
        """With the sentence that says what is wrong, when there is one"""
        return c.show(request, 'lost', 400, wrong=error.detail if error.detail != 'Bad Request' else 'The app does not understand that')
    return app
