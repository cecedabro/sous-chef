"""Several chats work on this repo at the same time. Every file has one owner: docs/areas/owners.txt"""
import unittest

from tools.whose import ROOT, git, owner, owners


class Owners(unittest.TestCase):
    @unittest.skipUnless((ROOT/'.git').exists(), 'only in a git checkout')
    def test_every_file_has_one(self):
        some = owners()
        self.assertFalse([f for f in git('ls-files') if not owner(f, some)][:10], 'Add it to docs/areas/owners.txt')

    def test_the_longest_line_counts(self):
        some = owners()
        for file, who in (('app/templates/me.html', 'ux'), ('app/logic/goals.py', 'engine'), ('app/static/art/dutch/egg.webp', 'main'), ('data/schema.sql', 'engine'), ('data/ingredients.txt', 'sources')):
            self.assertEqual(owner(file, some), who, file)
