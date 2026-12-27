#!/bin/sh
# Everything before a hand-over: the generated files, then all tests at the same time. The last line says if it is good.
cd "$(dirname "$0")/.." || exit 1
PY=.venv/bin/python
$PY -m pipeline report >/dev/null && $PY tools/build_encyclopedia.py >/dev/null && sh tools/test.sh || { echo "NOT GOOD: see above"; exit 1; }
echo "ALL GOOD. Whose files did you change?"; $PY tools/whose.py
