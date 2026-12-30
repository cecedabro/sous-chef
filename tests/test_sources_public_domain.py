"""The recipes of the public domain collection: made from our copy, without its photos and names, and without what we may not or should not show."""
import importlib.util
import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location('public_domain', ROOT/'data/fill/public_domain.py')
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)
INDEX = [json.loads(line) for line in (ROOT/'catalogue/public-domain/index.jsonl').read_text(encoding='utf-8').splitlines()]


class PublicDomain(unittest.TestCase):
    def test_no_photo_no_writer_and_the_source_with_its_revision(self):
        for r in INDEX:
            text = (ROOT/'catalogue'/r['file']).read_text(encoding='utf-8')
            self.assertIsNone(re.search(r'!\[|^author:|/pix/', text, re.M), r['file'])
            self.assertRegex(text, r'(?m)^source: "https://github\.com/ronaldl29/public-domain-recipes/blob/[0-9a-f]{40}/content/', r['file'])
            self.assertRegex(text, r'(?m)^revision: "[0-9a-f]{7,}"', r['file'])

    def test_what_is_left_out_stays_out(self):
        names = {Path(r['file']).stem for r in INDEX}
        self.assertFalse(names & set(script.LEFT_OUT))
        out = (ROOT/'catalogue/public-domain/left-out.md').read_text(encoding='utf-8')
        for name in script.LEFT_OUT:
            self.assertIn(f'/content/{name}.md', out)

    def test_no_dish_twice_unless_ours_is_fuller(self):
        have = script.ours_already()
        for r in INDEX:
            title = r['title'].removesuffix(', a fuller recipe')
            if (key := script.name_of(title)) in have:
                self.assertTrue(r['title'].endswith(', a fuller recipe') and r['quality'] < have[key], r['title'])

    def test_the_words_are_those_of_the_writer(self):
        import gzip
        data = json.loads(gzip.decompress(script.COPY.read_bytes()))
        words = lambda t: re.findall(r'[a-z]+', t.lower())
        for r in INDEX:
            theirs = set(words(data['pages'][Path(r['file']).stem][1]))
            ours = set(words((ROOT/'catalogue'/r['file']).read_text(encoding='utf-8').split('---', 2)[2]))
            self.assertLessEqual(ours - theirs - {'procedure', 'a', 'an', 'fuller', 'recipe', 'md', 'ingredients'}, set(words(r['title'])), r['file'])


if __name__ == '__main__':
    unittest.main()
