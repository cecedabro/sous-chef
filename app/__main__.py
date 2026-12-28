"""python -m app: your kitchen on http://127.0.0.1:8017. Only this computer can open it, unless SOUS_CHEF_BIND says otherwise (see docs/08-app.md)."""
import os, threading, uvicorn
from .pages.filter import MINUTES
from .web import create
if __name__ == '__main__':
    app = create()
    threading.Thread(target=lambda: (app.state.tonight.warm(), app.state.context.filters.warm(MINUTES)), daemon=True).start()          # reads the dinners once, and what each choice of the filter says of them, in the background, so the first page is quick too
    uvicorn.run(app, host=os.environ.get('SOUS_CHEF_BIND', '127.0.0.1'), port=int(os.environ.get('SOUS_CHEF_PORT', 8017)), log_level='warning')
