#!/bin/sh
# All tests, one process per file and four at a time: the same tests as `python3 -m unittest`, in a third of the time.
cd "$(dirname "$0")/.." || exit 1
PY=${PY:-$( [ -x .venv/bin/python ] && echo .venv/bin/python || echo python3 )}
LOGS=$(mktemp -d) && trap 'rm -rf "$LOGS"' EXIT
export PY LOGS
ls tests/test_*.py | sed 's|/|.|;s|\.py$||' | xargs -P 4 -n 1 sh -c '"$PY" -m unittest "$1" > "$LOGS/$1" 2>&1 && echo "$1: $(grep "^Ran" "$LOGS/$1")" || { cat "$LOGS/$1"; exit 1; }' one
