#!/usr/bin/env python3
"""Whose files did this branch change? python3 tools/whose.py [compare with, normally origin/main]. The list: docs/areas/owners.txt"""
import collections, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def owners():
    lines = (ROOT/'docs/areas/owners.txt').read_text(encoding='utf-8').splitlines()
    return {path: who for who, path in (line.split() for line in lines if line and not line.startswith('#'))}


def owner(file, some):
    fits = [path for path in some if file == path or path.endswith('/') and file.startswith(path)]
    return some[max(fits, key=len)] if fits else None


def git(*what):
    return subprocess.run(['git', *what], cwd=ROOT, check=True, capture_output=True, text=True).stdout.splitlines()


if __name__ == '__main__':
    base, some, found = (sys.argv[1:] or ['origin/main'])[0], owners(), collections.defaultdict(list)
    for file in sorted({*git('diff', '--name-only', f'{base}...HEAD'), *git('diff', '--name-only', 'HEAD'), *git('ls-files', '--others', '--exclude-standard')}):
        found[owner(file, some) or 'nobody'].append(file)
    for who, files in found.items():
        print(f'{who}: {len(files)}', *files[:12], *(['...'] if len(files) > 12 else []), sep='\n  ')
