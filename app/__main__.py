"""python -m app: your kitchen on http://127.0.0.1:8017. Only this computer can open it, unless SOUS_CHEF_BIND says otherwise (see docs/08-app.md)."""
import os, uvicorn
from .web import create
if __name__ == '__main__': uvicorn.run(create(), host=os.environ.get('SOUS_CHEF_BIND', '127.0.0.1'), port=int(os.environ.get('SOUS_CHEF_PORT', 8017)), log_level='warning')
