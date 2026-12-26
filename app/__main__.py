"""python -m app: your kitchen on http://127.0.0.1:8017. Only this computer can open it."""
import uvicorn
from .web import create
if __name__ == '__main__': uvicorn.run(create(), host='127.0.0.1', port=8017, log_level='warning')
