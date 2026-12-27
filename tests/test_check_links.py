"""Typos in the files that people edit by hand. Each one must give the file, the line and what was meant."""
import shutil
import tempfile
import unittest
from pathlib import Path

from engine.knowledge import Knowledge
from pipeline import check_links
from pipeline.cards import LINKS
from pipeline.tables import PREFIX, Food

K = Knowledge()
FOODS = {t: [Food(PREFIX[t] + '1', 'one', '', values={})] for t in PREFIX}


class Typos(unittest.TestCase):
    def setUp(self):
        self.folder = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.folder)
        for f in LINKS.glob('*.csv'):                          # only the headings
            (self.folder/f.name).write_text(next(x for x in f.read_text(encoding='utf-8').splitlines() if not x.startswith('#')) + '\n', encoding='utf-8')

    def said(self, name, line, mark=''):
        path = self.folder/name
        path.write_text(mark + path.read_text(encoding='utf-8') + line + '\n', encoding='utf-8')
        return '\n'.join(check_links.check(K.names, FOODS, ['a/x'], ['w/pesto'], self.folder))

    def test_good_is_silent(self): self.assertEqual(self.said('ciqual.csv', 'leek,raw,1,same'), '')
    def test_excel_is_fine(self): self.assertEqual(self.said('ciqual.csv', 'leek,raw,1,same', '\ufeff'), '')
    def test_name(self): self.assertIn('ciqual.csv line 2: unknown ingredient "kohlraby", did you mean "kohlrabi"?', self.said('ciqual.csv', 'kohlraby,raw,1,same'))
    def test_state(self): self.assertIn('"rauw" is not a state', self.said('ciqual.csv', 'leek,rauw,1,same'))
    def test_space(self): self.assertIn('a space too many', self.said('ciqual.csv', 'leek, raw,1,same'))
    def test_match(self): self.assertIn('must be same or close', self.said('ciqual.csv', 'leek,raw,1,sme'))
    def test_code(self): self.assertIn('ciqual has no food "9"', self.said('ciqual.csv', 'leek,raw,9,same'))
    def test_letters_in_front(self): self.assertIn('Write 1, without the letters', self.said('never.csv', 'cofid,uk:1,leek,because'))
    def test_table(self): self.assertIn('did you mean "usda-sr-legacy"', self.said('never.csv', 'usda-sr-legcy,1,leek,because'))
    def test_twice(self): self.assertIn('the same as line 2', self.said('ciqual.csv', 'leek,raw,1,same\nleek,raw,1,same'))
    def test_semicolons(self): self.assertIn('fields, there must be', self.said('ciqual.csv', 'leek;raw;1;same'))

    def test_missing_file(self):
        (self.folder/'never.csv').unlink()
        self.assertIn('never.csv: this file is missing', self.said('ciqual.csv', 'leek,raw,1,same'))

    def test_a_file_that_nothing_reads(self):
        (self.folder/'toy.csv').write_text('x\n', encoding='utf-8')
        self.assertIn('nothing reads this file', self.said('ciqual.csv', 'leek,raw,1,same'))


class IngredientList(unittest.TestCase):
    def read(self, line):
        from unittest import mock
        from engine import matching
        f = Path(tempfile.mkdtemp())/'list.txt'
        self.addCleanup(shutil.rmtree, f.parent)
        f.write_text(f'# vegetable | fresh\n{line}\n', encoding='utf-8')
        with mock.patch.object(matching, 'LIST', f):
            try:
                return matching.load_list()
            except SystemExit as e:
                return str(e)

    def test_a_space_forgotten_does_not_lose_the_allergen(self):
        self.assertEqual(self.read('kohlrabi = koolrabi; kohl rabi; !mustard')[3], [('kohlrabi', 'mustard', 'contains')])

    def test_allergen_in_the_wrong_field(self): self.assertIn('between the names', self.read('kohlrabi = koolrabi ; !gluten'))
    def test_unknown_allergen(self): self.assertIn('not one of the 14', self.read('kohlrabi = koolrabi ; ; !mosterd'))
    def test_no_dutch_name(self): self.assertIn('line 2: write "English name = Dutch name"', self.read('kohlrabi'))


if __name__ == '__main__':
    unittest.main()
