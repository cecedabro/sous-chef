#!/bin/sh
# Makes a fresh copy (a git worktree) ready to work in: the Python packages and the database. Safe to run again.
cd "$(dirname "$0")/.." || exit 1
main=$(cd "$(git rev-parse --git-common-dir)/.." && pwd)
if [ ! -e .venv ]; then
  if [ -x "$main/.venv/bin/python" ]; then ln -s "$main/.venv" .venv; else python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt; fi
fi
.venv/bin/python -m pipeline build | tail -1
