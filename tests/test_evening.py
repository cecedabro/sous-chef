"""The salmon evening: safety, a good and a bad example for every cooking rule, and the questions of docs/06-engine.md."""
import unittest
from engine import cooking, questions, recipe
from engine.knowledge import Knowledge
from engine.methods import Methods
from engine.safety import Safety

K, M = Knowledge(), Methods()
S = Safety(K)
SALMON = {'item': 'salmon', 'state': 'raw'}

def make(*steps, title='Test'):
    """Short notation: ('fry', ['salmon'], {goal...}). The steps are called s1, s2 ..."""
    data = [{'id': f's{n}', 'method': m, 'uses': [u if isinstance(u, dict) else {'item': u} for u in uses], **(more[0] if more else {})} for n, (m, uses, *more) in enumerate(steps, 1)]
    return recipe.Recipe({'title': title, 'steps': data}, K.names, M)
def safety(*steps, **kw): return [f.status for f in S.check(make(*steps), **kw)]
def broken(rule, *steps): return bool(list(getattr(cooking, rule)(K, make(*steps))))

class Sources(unittest.TestCase):
    def test_every_safety_rule_has_an_official_source(self):
        for kind, rules in S.rules.items():
            for r in rules:
                if kind in ('follow_the_label', 'no_rule_yet'): self.assertIn(r, K.names); continue
                self.assertTrue(r['sources'], r)
                for x in r['sources']: self.assertIn(S.sources[x]['kind'], ('law', 'official advice'))
                for i in r.get('applies_to', []): self.assertTrue(i in K.names or i[6:] in K.group.values(), i)
    def test_only_dutch_and_european_sources(self): self.assertLessEqual({s['who'] for s in S.sources.values() if not s.get('why_not_european')}, {'Voedingscentrum', 'RIVM', 'NVWA', 'NVIC', 'Staatsbosbeheer', 'European Union', 'EFSA', 'BfR', 'AGES'})
    def test_every_rule_has_code_and_known_words(self):
        for name in cooking.RULES: self.assertTrue(callable(getattr(cooking, name)))
        for items in cooking.LISTS.values(): self.assertLessEqual(items, set(K.names))

class SafetyRules(unittest.TestCase):
    def test_hot_enough(self): self.assertEqual(safety(('fry', [SALMON], {'core_c': 60})), ['ok'])
    def test_too_cold(self): self.assertEqual(safety(('fry', [SALMON], {'core_c': 55})), ['problem'])
    def test_not_said_is_unknown(self): self.assertEqual(safety(('fry', [SALMON])), ['unknown'])
    def test_water_too_cold(self): self.assertEqual(safety(('simmer', [SALMON], {'heat_c': 50})), ['problem'])
    def test_raw_fish(self):
        f = S.check(make(('cut', [SALMON])))[0]
        self.assertEqual(f.status, 'problem'); self.assertIn('-20 °C', ' '.join(f.because))
    def test_heated_in_a_later_step(self): self.assertEqual(safety(('coat', [SALMON, 'flour']), ('fry', ['s1'], {'core_c': 62})), ['ok'])
    def test_heat_before_does_not_count(self): self.assertEqual(safety(('fry', ['onion']), ('mix', ['s1', SALMON])), ['problem'])
    def test_strictest_wins_and_mince_is_never_rose(self):
        self.assertEqual(S.core_temperature('ground-beef')[0], 75); self.assertEqual(S.core_temperature('chicken-breast')[0], 75)
    def test_steak_exception_not_for_vulnerable(self):
        self.assertEqual(S.core_temperature('beef-steak')[0], 55); self.assertEqual(S.core_temperature('beef-steak', vulnerable=True)[0], 75)
    def test_ready_made_is_no_false_alarm(self): self.assertEqual(safety(('mix', ['canned-tuna'])), ['unknown'])
    def test_risk_without_a_rule_is_said(self): self.assertEqual((safety(('mix', ['raw-milk'])), safety(('mix', ['sea-urchin']))), (['unknown'], ['unknown']))
    def test_every_meat_fish_and_egg_gets_an_answer(self):
        for i in K.names:
            if K.group[i] in ('meat', 'fish') or 'egg' in K.family(i)[1:]: self.assertTrue(safety(('mix', [i])), i)
    def test_beans(self):
        dried = {'item': 'kidney-bean', 'state': 'dried'}
        self.assertEqual(safety(('boil', [dried], {'minutes': 30})), ['ok'])
        self.assertEqual(safety(('boil', [dried], {'minutes': 10})), ['problem'])
        self.assertEqual(safety(('simmer', [dried], {'minutes': 300})), ['problem'])
        self.assertEqual(safety(('simmer', [{'item': 'kidney-bean', 'state': 'tinned'}])), [])
        self.assertEqual(safety(('simmer', ['kidney-bean'])), ['unknown'])
    def test_mussel(self): self.assertEqual((safety(('steam', ['mussel'])), safety(('mix', ['mussel']))), (['unknown'], ['problem']))
    def test_allergy_is_never_declared_safe(self):
        r = make(('fry', [SALMON, 'butter']))
        self.assertEqual(S.allergy(r, 'milk').status, 'problem'); self.assertEqual(S.allergy(r, 'peanut').status, 'unknown')

class CookingRules(unittest.TestCase):
    def pair(self, rule, bad, good): self.assertTrue(broken(rule, *bad), 'bad example not found'); self.assertFalse(broken(rule, *good), 'good example refused')
    def test_dry_before_browning(self): self.pair('dry_before_browning', [('fry', [SALMON], {'goal': 'brown'})], [('dry', [SALMON]), ('fry', ['s1'], {'goal': 'brown'})])
    def test_flour_counts_as_dry(self): self.assertFalse(broken('dry_before_browning', ('coat', [SALMON, 'flour']), ('fry', ['s1'], {'goal': 'brown'})))
    def test_browning_needs_dry_heat(self): self.pair('browning_needs_dry_heat', [('boil', ['onion'], {'goal': 'brown'})], [('fry', ['onion'], {'goal': 'brown'})])
    def test_fragile_flavours_last(self): self.pair('fragile_flavours_last', [('simmer', [SALMON, 'dill'], {'minutes': 20})], [('simmer', [SALMON], {'minutes': 20}), ('mix', ['s1', 'dill'])])
    def test_crisp_stays_dry(self): self.pair('crisp_stays_dry', [('fry', [SALMON], {'goal': 'crisp'}), ('simmer', ['s1'])], [('simmer', [SALMON]), ('fry', ['s1'], {'goal': 'crisp'})])
    def test_tough_cuts_need_time(self): self.pair('tough_cuts_need_time', [('fry', ['oxtail'], {'minutes': 10})], [('fry', ['oxtail'], {'minutes': 10}), ('simmer', ['s1'], {'minutes': 180})])
    def test_say_when_done(self): self.pair('say_when_done', [('fry', ['onion'], {'minutes': 5})], [('fry', ['onion'], {'minutes': 5, 'done_when': 'golden'})])
    def test_salt_fat_acid(self): self.pair('salt_fat_acid', [('fry', [SALMON, 'salt', 'olive-oil'])], [('fry', [SALMON, 'salt', 'olive-oil']), ('mix', ['s1', 'lemon-juice'])])

class Recipes(unittest.TestCase):
    def test_all_exact_recipes_load(self):
        for f in recipe.FOLDER.glob('*.yaml'):
            r = recipe.load(f.stem, K.names, M)
            self.assertIn(r.source, K.titles); self.assertLessEqual(set(r.ingredients), set(K.names)); self.assertTrue(set(r.ingredients) & K.recipes[r.source])
            for x in S.check(r) + cooking.check(K, r): self.assertTrue(x.because)
    def test_mistakes_stop(self):
        for bad in ([('fry', ['zorgleberry'])], [('teleport', ['salmon'])], [('mix', ['s2']), ('fry', ['salmon'])]):
            with self.assertRaises(ValueError): make(*bad)

class Questions(unittest.TestCase):
    def setUp(self): self.r = recipe.load('grilled-salmon-lemon-butter', K.names, M)
    def test_1_family(self):
        got = questions.what_is(K, S, 'salmon'); self.assertIn('salmon → fish', got[0].text); self.assertTrue(any('60 °C' in f.text for f in got))
    def test_3_missing(self):
        got = {f.text.split(':')[0]: f.status for f in questions.missing(K, self.r, ['salt', 'butter', 'olive-oil'])}
        self.assertEqual(got, {'salmon': 'problem', 'lemon juice': 'problem', 'black pepper': 'advice'})
    def test_3_family_counts_one_way(self):
        r = make(('mix', ['cheese'])); self.assertEqual(questions.missing(K, r, ['cheddar']), [])
        r = make(('mix', ['cheddar'])); self.assertEqual(len(questions.missing(K, r, ['cheese'])), 1)
    def test_5_allergy(self): self.assertEqual(S.allergy(self.r, 'milk').status, 'problem')
    def test_6_why_dry(self): self.assertIn('boil away', cooking.check(K, make(('fry', [SALMON], {'goal': 'brown', 'done_when': 'brown'}), ('mix', ['s1', 'salt', 'lemon-juice', 'olive-oil'])))[0].because[0])
    def test_8_goes_with(self):
        got = questions.goes_with(K, 'salmon'); self.assertIn('lemon', [f.text for f in got]); self.assertTrue(all(f.because for f in got))
    def test_9_same_time(self): self.assertIn('lemon-butter', ' '.join(f.text for f in questions.at_the_same_time(self.r) if '"grilled"' in f.text))

if __name__ == '__main__': unittest.main()
