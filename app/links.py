"""The text files of this repo link to each other. This turns those links into links between the pages of the app."""
import re
from pathlib import Path

PAGES = ((r'encyclopedia/(ingredients|mixes|cuisines|methods)/(.+)\.md', r'/learn/\1/\2'),
         (r'catalogue/recipes/(.+)\.md', r'/recipe/\1'),
         (r'catalogue/((?:own|public-domain|boston)/.+)\.md', r'/recipe/\1'),
         (r'data/sources/(.+)/source\.yaml', r'/sources#\1'))


def links(html, folder=Path('encyclopedia/x')):
    """html: a page made from markdown. folder: where the file is, for links such as ../mixes/berbere.md"""
    def one(m):
        url = m[1]
        if re.match(r'https?://', url):
            return f'href="{url}" target="_blank" rel="noreferrer noopener"'
        if url.startswith('#') or re.match(r'\w+:', url):
            return m[0]
        parts = []
        for part in (*folder.parts, *url.split('#')[0].split('/')):
            if part == '..':
                parts = parts[:-1]
            elif part not in ('.', ''):
                parts.append(part)
        path = '/'.join(parts)
        for pattern, page in PAGES:
            if re.fullmatch(pattern, path):
                return f'href="{re.sub(pattern, page, path)}"'
        return f'href="/read/{path}"'
    return re.sub(r'href="([^"]*)"', one, html)
