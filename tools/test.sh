#!/bin/sh
# All tests, one process per file and four at a time: the same tests as `python3 -m unittest`, in a third of the time.
cd "$(dirname "$0")/.." || exit 1
PY=${PY:-$( [ -x .venv/bin/python ] && echo .venv/bin/python || echo python3 )}
LOGS=$(mktemp -d) && trap 'rm -rf "$LOGS"' EXIT
export PY LOGS
ls tests/test_*.py | sed 's|/|.|;s|\.py$||' | xargs -P 4 -I{} sh -c '"$PY" -m unittest {} > "$LOGS/{}" 2>&1 && echo "{}: $(grep "^Ran" "$LOGS/{}")" || { cat "$LOGS/{}"; exit 1; }'
