"""Pictures to judge, for the owner only (app/door.py). The files and the rules are in app/judge.py."""
from email.utils import formatdate

from fastapi import Form, HTTPException, Request
from fastapi.responses import FileResponse, Response

from ..judge import MOST, Wrong


def add(app, c):
    judge = c.judge

    def found(name):
        try:
            some = judge.round(name)
        except Wrong as no:
            raise HTTPException(400, f'This round cannot be opened: {no}')
        if not some:
            raise HTTPException(404)
        return some

    def done(work):
        """What was wrong becomes a page that says so"""
        try:
            return work()
        except Wrong as no:
            raise HTTPException(400, str(no))

    def gone(name):
        return c.go(f'/judge/{name}', 'That picture is not in this round now. Nothing was changed')

    @app.get('/judge')
    def rounds(request: Request):
        good, bad = judge.rounds()
        return c.show(request, 'judge', rounds=good, bad=bad)

    @app.get('/judge/{name}')
    def one(request: Request, name: str, item: str = '', after: str = '', change: str = ''):
        """One picture: the one that was asked for, or the next without a verdict"""
        some = found(name)
        if item and item not in some.items:
            return gone(name)
        now = some.items[item] if item else some.next(after)
        coming = some.next(now.id) if now else None
        return c.show(request, 'judge-one', round=some, now=now, coming=coming if coming is not now else None, change=bool(change and now), last=judge.last(name), most=MOST,
                      recipe=now.recipe if now and now.recipe in c.finder.info else '', rest=sum(not x.verdict for x in now.group.items) if now else 0)

    @app.get('/judge/{name}/all')
    def overview(request: Request, name: str):
        return c.show(request, 'judge-all', round=found(name))

    @app.get('/judge/{name}/rest')
    def ask(request: Request, name: str, group: int):
        """The question before the rest of a group is kept, with all of them in sight"""
        some = found(name)
        rest = [x for g in some.groups if g.n == group for x in g.items if not x.verdict]
        return c.show(request, 'judge-rest', round=some, rest=rest) if rest else c.go(f'/judge/{name}', 'Nothing is left in that group')

    @app.get('/judge/picture/{name}/{item}')
    def picture(request: Request, name: str, item: str):
        """By its id: the name of the file comes from round.json and never from the address"""
        some = found(name)
        if item not in some.items:
            raise HTTPException(404)
        try:
            stat = some.items[item].file.stat()
        except OSError:
            raise HTTPException(404)
        tag = f'"{stat.st_mtime_ns:x}-{stat.st_size:x}"'                    # web.py says "private, no-cache": the browser asks each time, and gets the picture only once
        if tag in request.headers.get('if-none-match', ''):
            return Response(status_code=304, headers={'ETag': tag})
        return FileResponse(some.items[item].file, media_type='image/webp', headers={'ETag': tag, 'Last-Modified': formatdate(stat.st_mtime, usegmt=True)})

    @app.post('/judge/{name}')
    def say(name: str, item: str = Form(''), verdict: str = Form(''), text: str = Form('')):
        """keep, again with what must change, or nothing to take it back"""
        some = found(name)
        if item not in some.items or not done(lambda: judge.say(name, [item], verdict, text)):
            return gone(name)
        changed = some.items[item].verdict or not verdict                   # then he came for this one, and wants to see it
        return c.go(f'/judge/{name}?' + ('item=' if changed else 'after=') + item)

    @app.post('/judge/{name}/rest')
    def keep_rest(name: str, item: list[str] = Form([])):
        """Only the ones he saw in the question, and never one that has a verdict"""
        some = found(name)
        n = done(lambda: judge.say(name, item, 'keep', only_new=True))
        return c.go(f'/judge/{name}' + (f'?after={item[-1]}' if n and item[-1] in some.items else ''), '' if n else 'Nothing was left to keep')

    @app.post('/judge/{name}/undo')
    def undo(name: str, step: int = Form(...)):
        found(name)
        item = done(lambda: judge.undo(name, step))
        return c.go(f'/judge/{name}?item={item}') if item else c.go(f'/judge/{name}', 'That cannot be undone any more. Look in all pictures')
