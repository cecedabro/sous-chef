#!/usr/bin/env python3
"""The app with a pretend kitchen, to look at your work: .venv/bin/python tools/try.py [--accounts] [port]. It keeps nothing and never opens the real kitchen.

--accounts: with a start page, an owner, a member, an invite and guests, all made up."""
import datetime, sys, tempfile, threading
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import uvicorn

from app import owner
from app.logic.accounts import Person
from app.logic.kitchen import Kitchen
from app.pages.kitchen import place_of
from app.web import create

FOOD = {'salmon': 1, 'milk': 3, 'spinach': 2, 'leek': 5, 'carrot': 9, 'egg': 12, 'cheddar': 20, 'butter': None, 'lemon': None, 'potato': None, 'onion': None, 'garlic': None, 'tomato': 4, 'pea': None, 'rice': None,
        'spaghetti': None, 'flour': None, 'olive-oil': None, 'chickpea': None, 'canned-tomato': None, 'cumin': None, 'paprika': None, 'turmeric': None, 'cinnamon': None, 'black-pepper': None}

if __name__ == '__main__':
    args = [x for x in sys.argv[1:] if x != '--accounts']
    port = int((args or ['8020'])[0])
    if args == sys.argv[1:]:
        kitchen = Kitchen(':memory:')
        app = create(kitchen)
        print(f'A pretend kitchen on http://localhost:{port} (all elements: /elements)', flush=True)
    else:
        folder, password = Path(tempfile.mkdtemp(prefix='sous-chef-try-')), 'pretend kitchen'
        owner.make('olga', password, folder)
        app = create(private=folder)
        people = app.state.context.accounts
        me = Person(people.id_of('olga'), 'olga', 'owner')
        token, _ = people.invite(me, 5, 7, 'friends')
        people.join(token, 'anna', password)
        kitchen = app.state.context.kitchens.of(me)
        print(f'Pretend people on http://localhost:{port}\n  owner: olga, member: anna, password of both: {password}\n  invite: http://localhost:{port}/join#{token}\n  files: {folder}', flush=True)
    for i, days in FOOD.items():
        if i in app.state.k.names:
            kitchen.put(i, place='freezer' if i == 'pea' else place_of(app.state.k, i), date=(kitchen.today() + datetime.timedelta(days)).isoformat() if days else None)
    threading.Thread(target=app.state.tonight.warm, daemon=True).start()          # as in app/__main__.py
    uvicorn.run(app, host='127.0.0.1', port=port, log_level='warning')
