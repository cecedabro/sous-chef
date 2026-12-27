"""knowledge/weekly-goals.yaml: every number has its source, and the examples come out of the rules. Short sums here on purpose: they check the data, the app has its own."""
import unittest
from pathlib import Path

import yaml

KNOWLEDGE = Path(__file__).resolve().parent.parent/'knowledge'
G = yaml.safe_load((KNOWLEDGE/'weekly-goals.yaml').read_text(encoding='utf-8'))
SEXES = ('men', 'women')
half_up = lambda x: int(x + .5)


def band(rows, age):
    got = [r for r in rows if r['from'] <= age <= (r.get('to') or 999)]
    assert len(got) == 1, f'{len(got)} rows for age {age}'
    return got[0]


def sexes(who):
    return [who['sex']] if who['sex'] else SEXES


def resting(who):
    row = band(G['energy']['resting'], who['age'])
    return [row[s]['kg'] * who['kg'] + row[s]['m'] * who['m'] + row[s]['plus'] for s in sexes(who)]


def energy(who):
    """-> (goal, lowest, highest)"""
    pal = next(a['value'] for a in G['energy']['activity'] if a['id'] == who['activity'])
    each, to = resting(who), G['energy']['round_to']
    return [half_up(x * pal / to) * to for x in (sum(each) / len(each), min(each), max(each))]


def protein_kg(who):
    return min(who['kg'], G['protein']['weight_to_use']['bmi_max'] * who['m'] ** 2)


def from_rows(rows, who):
    return max(band(rows, who['age'])[s] for s in sexes(who))


def from_energy(rule, kcal, nutrient):
    """per_mj or share: one number or a range"""
    many = lambda v, f: [f(x) for x in v] if isinstance(v, list) else f(v)
    if 'per_mj' in rule:
        return many(rule['per_mj'], lambda x: x * kcal / G['energy']['kcal_per_mj'])
    return many(rule['share'], lambda x: kcal * x / 100 / G['kcal_per_g']['fat'])


class Examples(unittest.TestCase):
    def day(self, who, dutch=False):
        kcal, low, high = energy(who)
        sport = who.get('training') and G['protein']['training'][who['training']]
        kg, out = protein_kg(who), {'resting': sum(resting(who)) / len(resting(who)), 'energy': kcal, 'energy_range': [low, high], 'mj': kcal / G['energy']['kcal_per_mj']}
        out |= {'protein': (sport or G['protein'])['per_kg'] * kg, 'protein_kg': kg}
        if sport and 'to' in sport:
            out['protein_range'] = [sport['from'] * kg, sport['to'] * kg]
        for n, rule in G['nutrients'].items():
            use = rule['dutch'] if (dutch or rule.get('use') == 'dutch') and rule['dutch'] != 'same' else rule['efsa']
            rows = use if isinstance(use, list) else use.get('rows')
            out[n] = from_rows(rows, who) if rows else use['amount'] if 'amount' in use else from_energy(use, kcal, n)
        return out

    def close(self, said, got, name):
        for a, b in zip(said, got) if isinstance(said, list) else [(said, got)]:
            self.assertAlmostEqual(a, b, delta=.005001 if isinstance(a, float) else .5001, msg=name)

    def test_they_come_out_of_the_rules(self):
        for e in G['examples']:
            for part, dutch in (('day', False), ('dutch', True)):
                got = self.day(e['input'], dutch)
                for n, said in e.get(part, {}).items():
                    self.close(said, got[n], f"{e['input']} {n}")
            for n, said in e.get('week', {}).items():
                self.close(said, 7 * self.day(e['input'])[n], f"{e['input']} {n} a week")

    def test_the_council_calculated_the_same(self):
        for e in G['examples']:
            who = {k: v for k, v in e['input'].items() if k != 'training'}
            for n, said in e.get('published', {}).items():
                self.close(said, self.day(who)[n], n)

    def test_the_whole_table_of_the_council(self):
        """Health Council 2022/19e, tables 3 and 4: resting energy. Weight and height: background document, table D1. Within 1 kcal by their own rounding."""
        said = {'men': [(18, 75.6, 185.0, 1781), (30, 73.1, 182.3, 1683), (40, 73.8, 183.2, 1695), (50, 75.4, 181.1, 1702), (60, 72.7, 177.8, 1535), (70, 73.6, 175.1, 1530)],
                'women': [(18, 64.6, 171.0, 1441), (30, 63.1, 169.3, 1354), (40, 62.8, 169.0, 1350), (50, 63.8, 166.5, 1346), (60, 62.9, 165.4, 1243), (70, 63.2, 162.2, 1232)]}
        for sex, rows in said.items():
            for age, kg, cm, kcal in rows:
                self.assertAlmostEqual(resting(dict(sex=sex, age=age, kg=kg, m=cm / 100))[0], kcal, delta=1, msg=f'{sex} {age}')

    def test_outside_a_healthy_weight(self):
        low, high = G['healthy_weight']['bmi']
        for e in G['examples']:
            bmi = e['input']['kg'] / e['input']['m'] ** 2
            self.assertEqual(not low <= bmi < high, e.get('outside', False), e['input'])


class DishFilter(unittest.TestCase):
    F = G['dish_filter']

    def test_examples(self):
        for e in self.F['examples']:
            goals = {n: from_rows(G['nutrients'][n]['efsa'], e) for n in self.F['nutrients']}
            for n, said in e['goals'].items():
                self.assertEqual(said, goals[n], f"{e['sex']} {n}")
            for n, said in e['percent'].items():
                self.assertEqual(said, half_up(100 * e['serving'][n] / goals[n]), n)

    def test_limits_are_the_ones_above(self):
        """Compared with a limit exactly when `upper` has an amount for normal food"""
        upper = {n: G['nutrients'][n].get('upper') or {} for n in self.F['nutrients']}
        self.assertEqual(set(self.F['over_limit']['compare']), {n for n, u in upper.items() if u.get('amount') and u['compare']})
        self.assertEqual(set(self.F['no_limit']), set(self.F['nutrients']) - set(self.F['over_limit']['compare']))
        self.assertEqual([n for n, u in upper.items() if 'of' in u], ['vitamin-a'])

    def test_a_weak_number_says_so(self):
        for n in self.F['nutrients']:
            self.assertTrue(G['nutrients'][n]['week'] != 'extra' or self.F['notes'].get(n), n)


class Lineage(unittest.TestCase):
    def named(self, x):
        if isinstance(x, dict):
            if isinstance(x.get('source'), str):
                yield x
            for v in x.values():
                yield from self.named(v)
        elif isinstance(x, list):
            for v in x:
                yield from self.named(v)

    def test_every_source_exists_and_has_a_place(self):
        used = list(self.named({k: v for k, v in G.items() if k != 'sources'}))
        self.assertGreater(len(used), 30)
        for x in used:
            self.assertIn(x['source'], G['sources'])
            self.assertTrue(x.get('at'), x)
        for name, s in G['sources'].items():
            self.assertTrue(s['url'].startswith('https://') and s['who'] and s['title'] and s['read'], name)

    def test_every_nutrient(self):
        ours = yaml.safe_load((KNOWLEDGE/'nutrients.yaml').read_text(encoding='utf-8'))
        for n, rule in G['nutrients'].items():
            self.assertTrue(n in ours or n == 'epa-and-dha', n)
            self.assertIn(rule['week'], ('goal', 'range', 'limit', 'extra'), n)
            self.assertTrue(rule['at'] and rule['unit'] and rule['dutch'], n)
            self.assertEqual('dutch_at' in rule, rule['dutch'] == 'same', n)
            self.assertTrue(rule['week'] != 'extra' or rule.get('why') or rule.get('weak'), f'{n}: why is it no goal?')
            if n in ours and n != 'epa-and-dha':
                self.assertEqual(rule['unit'], ours[n]['unit'], n)
            for rows in (rule['efsa'], rule['dutch'].get('rows') if isinstance(rule['dutch'], dict) else None):
                for age in range(18, 101) if isinstance(rows, list) else ():
                    band(rows, age)
        self.assertFalse(set(G['nutrients']) & set(G['no_goal']))

    def test_the_same_as_the_list_the_app_uses_now(self):
        """reference-intakes.yaml has the EFSA numbers for adults too. Two files, one truth."""
        for n, (men, women, unit, kind) in yaml.safe_load((KNOWLEDGE/'reference-intakes.yaml').read_text(encoding='utf-8'))['amounts'].items():
            rule = G['nutrients'][n]
            row = band(rule['efsa'], 40)
            self.assertEqual((row['men'], row['women'], rule['unit'], rule['kind']), (men, women, unit, kind), n)

    def test_no_goal_above_its_limit(self):
        for n, rule in G['nutrients'].items():
            top = (rule.get('upper') or {}).get('amount')
            rows = [r for r in (rule['efsa'], rule['dutch'].get('rows') if isinstance(rule['dutch'], dict) else None) if isinstance(r, list)]
            if top and rule['upper']['compare']:
                self.assertLess(max(r[s] for some in rows for r in some for s in SEXES), top, n)

    def test_sport_is_never_shown_as_official(self):
        self.assertIs(G['protein']['training']['official'], False)
        self.assertNotEqual(G['protein']['per_kg'], G['protein']['training']['strength']['per_kg'])


if __name__ == '__main__':
    unittest.main()
