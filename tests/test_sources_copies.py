"""Every source behind the goals and the safety rules has our own copy, and each copy is still the same file."""
import hashlib
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
HOME = Path.home()/'sous-chef-sources'                  # the copies that may not be in this public repo; only on one Mac
read = lambda path: yaml.safe_load((ROOT/path).read_text(encoding='utf-8'))
CARDS = {f.parent.name: yaml.safe_load(f.read_text(encoding='utf-8')) for f in sorted((ROOT/'data/sources').glob('*/source.yaml'))}
OURS = {n: c for n, c in CARDS.items() if 'documents' in c}
sha = lambda f: hashlib.sha256(f.read_bytes()).hexdigest()


class Copies(unittest.TestCase):
    def test_every_source_has_a_copy(self):
        needed = {'daily-intake', 'reference-intakes', *read('safety/sources.yaml'), *read('knowledge/weekly-goals.yaml')['sources'], *read('knowledge/guidelines.yaml')['sources'],
                  *read('knowledge/allergen-checks.yaml')['sources'], *read('knowledge/portions.yaml')['sources'],
                  *read('knowledge/cooking.yaml')['sources'],
                  *(s for f in (ROOT/'knowledge/recipes').glob('*.yaml') for s in read(f'knowledge/recipes/{f.name}').get('sources', ()))} - {'norwegian-food-table', 'swedish-food-table'}      # a table is its own copy
        proved = [p for c in OURS.values() for d in c['documents'] for p in d['proves']]
        self.assertEqual(sorted(proved), sorted(needed), 'a source without a copy, a copy of nothing, or one twice')

    def test_the_card_is_complete(self):
        for name, c in OURS.items():
            sums = c['files'] if c['copy'] == 'in git' else c['files_not_in_git']
            self.assertIn(c['copy'], ('in git', 'not in git'), name)
            self.assertTrue(c['licence'] and c['licence_url'].startswith('https://'), name)
            self.assertEqual({d['file'] for d in c['documents']}, set(sums), name)
            self.assertTrue(all(len(s) == 64 for s in sums.values()), name)

    def test_in_git_is_unchanged(self):
        for name, c in CARDS.items():
            for file, said in (c.get('files') or {}).items():
                self.assertEqual(sha(ROOT/'data/sources'/name/file), said, f'{name}/{file} was changed')

    def test_not_in_git_stays_out_and_is_unchanged(self):
        for name, c in OURS.items():
            if c['copy'] == 'not in git':
                self.assertEqual([p.name for p in (ROOT/'data/sources'/name).iterdir() if p.name != '.DS_Store'], ['source.yaml'], f'{name}: the maker does not allow this in a public repo')
                for file, said in c['files_not_in_git'].items():
                    if (HOME/name).exists():
                        self.assertEqual(sha(HOME/name/file), said, f'{HOME/name/file} was changed')


if __name__ == '__main__':
    unittest.main()
