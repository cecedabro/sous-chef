#!/bin/sh
# All tests, one process per file and four at a time: the same tests as `python3 -m unittest`, in a third of the time.
cd "$(dirname "$0")/.." || exit 1
PY=${PY:-$( [ -x .venv/bin/python ] && echo .venv/bin/python || echo python3 )}
ls tests/test_*.py | sed 's|/|.|;s|\.py$||' | xargs -P 4 -I{} sh -c "\"$PY\" -m unittest {} > /tmp/sous-chef-{}.log 2>&1 && tail -3 /tmp/sous-chef-{}.log | head -1 || { cat /tmp/sous-chef-{}.log; exit 1; }"
