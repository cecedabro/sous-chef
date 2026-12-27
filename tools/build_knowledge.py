#!/usr/bin/env python3
"""The old name for `python3 -m pipeline build`. Kept because the image, the tests and the documents use it."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from pipeline.__main__ import show            # noqa: E402
from pipeline.build import build              # noqa: E402

show(build())
