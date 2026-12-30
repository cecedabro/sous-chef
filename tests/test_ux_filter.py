"""The filter on Cook and the box in the kitchen: what is chosen, its address, and what Me keeps."""
import re
import unittest
from html import unescape

from app.logic.kitchen import Kitchen
from app.web import create
from fastapi.testclient import TestClient


class Filter(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.k = Kitchen(':memory:')
        cls.web = TestClient(create(cls.k), base_url='http://localhost', headers={'origin': 'http://localhost'})

    def setUp(self):
        for i in ('salmon', 'leek', 'potato', 'butter', 'rice', 'egg', 'onion', 'lemon'):
            self.k.put(i)
        for key, value in (('allergies', ['peanut']), ('dislikes', ['olive']), ('diet', ''), ('tools', {}), ('picks', {}), ('kitchen_view', {}), ('per_serving', {})):
            self.k.set(key, value)

    def get(self, **query):
        r = self.web.get('/cook', params=query)
        self.assertEqual(r.status_code, 200)
        return r.text

    @staticmethod
    def here(page):
        return unescape(re.search(r'data-here="([^"]*)"', page)[1])

    @staticmethod
    def total(page):
        """Every dish in sight: those that surely fit, and those we do not know"""
        return sum(Filter.sure(page))

    @staticmethod
    def sure(page):
        """The button: (surely fit, we do not know)"""
        found = re.search(r'Show ([\d,]+) dish(?:es)?(?:<small>and ([\d,]+))?', page)
        return tuple(int((x or '0').replace(',', '')) for x in found.groups())

    def test_the_address_holds_only_what_differs_from_me(self):
        self.assertEqual(self.here(self.get(f=1, allergy='peanut', without='olive', diet='', meal='dinner')), '/cook')
        self.assertEqual(self.here(self.get(f=1, allergy=['peanut', 'milk'], without='olive', minutes='30')), '/cook?minutes=30&also=milk')

    def test_an_old_address_never_hides_a_new_allergy(self):
        old = self.here(self.get(f=1, allergy='peanut', without='olive', minutes='30'))
        self.k.set('allergies', ['peanut', 'milk'])
        self.assertIn('No peanut +2', self.web.get(old).text)

    def test_an_allergy_that_is_off_is_never_silent(self):
        page = self.get(allow='peanut')
        self.assertIn('Peanut not left out now', page)
        self.assertEqual(self.k.get('allergies'), ['peanut'])

    def test_each_filter_leaves_dishes_out(self):
        every = self.total(self.get())
        for one in (dict(minutes=30), dict(home='few'), dict(cuisine='Europe'), dict(effort='easy'), dict(diet='vegetarian'), dict(also='milk'), dict(no='tomato'), dict(lack='oven')):
            self.assertTrue(0 < self.total(self.get(**one)) < every, one)

    def test_a_whole_region_says_more_than_its_cuisines(self):
        self.assertEqual(self.here(self.get(f=1, allergy='peanut', without='olive', cuisine=['greek', 'Europe', 'thai'])), '/cook?cuisine=Europe&cuisine=thai')

    def test_words_become_a_filter(self):
        self.assertEqual(self.here(self.get(q='vegan curry')), '/cook?q=curry&diet=vegan')

    def test_strange_values_do_no_harm(self):
        for one in (dict(minutes='²'), dict(minutes='9' * 30), dict(cuisine='atlantis'), dict(diet='x'), dict(effort='x'), dict(also='x'), dict(no='x'), dict(lack='x'), dict(open='x'), dict(edit='x', open='new'), dict(home='x'), dict(meal='x')):
            self.get(**one)

    def test_a_word_we_do_not_know_is_said(self):
        page = self.get(add='tomaat, glorp')
        self.assertIn('I do not know: glorp', page)
        self.assertEqual(self.here(page), '/cook?no=tomato')

    def test_a_quick_pick_never_holds_allergies(self):
        form = {'f': 1, 'minutes': '30', 'effort': 'easy', 'lack': 'oven', 'pick-name': 'Monday', 'pick-keep': ['minutes', 'allergies', 'tools'], 'pick-art': 'rice', 'pick-do': 'keep'}
        self.web.post('/cook/pick', data=form)
        self.assertEqual(self.k.picks(), {'Monday': {'choices': {'minutes': 30}, 'picture': 'rice'}})
        self.assertIn('Monday', self.get())
        self.assertIn('already', self.web.post('/cook/pick', data=form).text)
        self.web.post('/cook/pick', data={'pick-old': 'Monday', 'pick-name': 'Tuesday', 'pick-keep': 'minutes', 'pick-art': 'egg', 'pick-do': 'keep'})
        self.assertEqual(list(self.k.picks()), ['Tuesday'])
        self.web.post('/cook/pick', data={'pick-old': 'Tuesday', 'pick-do': 'drop'})
        self.assertEqual(self.k.picks(), {})

    def test_my_standard(self):
        self.web.post('/cook/standard', data={'diet': 'vegetarian', 'keep': 'diet'})
        self.assertEqual(self.k.diet(), 'vegetarian')
        self.web.post('/cook/standard', data={'yes': 'olive', 'no': 'tomato', 'keep': 'without'})
        self.assertEqual(self.k.dislikes(), ['tomato'])
        self.web.post('/cook/standard', data={'lack': 'wok', 'keep': 'tools'})
        self.assertIs(self.k.tools()['wok'], False)
        self.assertIs(self.k.tools()['oven'], True)
        self.assertEqual(self.here(self.get()), '/cook')
        self.assertEqual(self.web.post('/cook/standard', data={'keep': 'allergies'}).status_code, 400)

    def test_nutrition_in_the_address(self):
        form = dict(f=1, allergy='peanut', without='olive', maybe='per_serving')
        self.assertEqual(self.here(self.get(**form, protein='20', **{'protein-is': 'least', 'energy-kcal': '700', 'energy-kcal-is': 'most'}, iron='15')), '/cook?energy-kcal=most-700&protein=least-20&iron=15')
        self.assertEqual(self.here(self.get(protein='least-20')), '/cook?protein=least-20')
        for one in (dict(protein='x'), dict(protein='least-²'), dict(protein='least-'), dict(iron='16'), dict(maybe='allergies', also='milk'), dict(maybe='x'), dict(sure='x'), dict(part='x')):
            self.get(**one)

    def test_dishes_without_numbers_stay_until_he_says_no(self):
        with_them, sure = self.get(protein='least-20'), self.get(protein='least-20', sure='per_serving')
        self.assertGreater(self.total(with_them), self.total(sure))
        self.assertGreater(self.total(sure), 0)
        self.assertRegex(with_them, r'name="maybe" value="per_serving" checked')
        self.assertLess(self.total(self.get(iron='15')), self.total(self.get(iron='15', maybe='of_day')))

    def test_what_surely_fits_comes_first(self):
        only = self.get(protein='least-30', also='milk', sure='per_serving')
        page = self.get(protein='least-30', also='milk')
        sure, unknown = self.sure(page)
        self.assertEqual((sure, 0), self.sure(only))
        self.assertTrue(sure and unknown)
        dishes = lambda p: re.findall(r'class="dish" data-key="([^"]+)"', p)
        first, second = page.split(f'<h2>{unknown:,} more that we cannot count</h2>')
        self.assertEqual(dishes(first), dishes(only)[:24])
        self.assertTrue(dishes(second))
        self.assertFalse(set(dishes(second)) & set(dishes(only)))
        self.assertIn(f'<h2>{sure} dish', first)

    def test_the_sure_ones_first_on_every_page_and_with_a_standard(self):
        self.k.set_per_serving({'protein': (20, None)})
        sure, unknown = self.sure(self.get())
        self.assertTrue(sure > 24 and unknown)
        self.assertNotIn('more that we cannot count</h2>', self.get())
        self.assertIn(f'<h2>{unknown:,} more that we cannot count</h2>', self.get(page=sure // 24 + 1))

    def test_no_dish_surely_fits(self):
        page = self.get(protein='least-499')
        self.assertEqual(self.sure(page)[0], 0)
        self.assertIn('No dish that surely fits', page)

    def test_a_quick_pick_names_the_sure_ones_first(self):
        self.k.save_pick('Strong', {'per_serving': {'protein': [30, None]}, 'maybe': ['per_serving']}, 'rice')
        sure, unknown = self.sure(self.get(protein='least-30'))
        self.assertIn(f'<b>Strong</b><small>{sure} dishes, and {unknown:,} we cannot count</small>', self.get())

    def test_also_show_is_never_there_for_an_allergy(self):
        page = self.get(also='milk')
        self.assertNotIn('value="allergies"', page)
        self.assertEqual(self.total(page), self.total(self.get(also='milk', maybe='allergies')))

    def test_my_standard_for_one_serving(self):
        self.web.post('/cook/standard', data={'f': 1, 'protein': '20', 'protein-is': 'least', 'maybe': 'per_serving', 'keep': 'per_serving'})
        self.assertEqual(self.k.per_serving(), {'protein': (20, None)})
        page = self.get()
        self.assertEqual(self.here(page), '/cook')
        self.assertIn('≥ 20 g protein', page)
        self.assertEqual(self.here(self.get(protein='any')), '/cook?protein=any')

    def test_soup_is_a_quick_pick_that_stays_on(self):
        self.assertRegex(self.get(), r'data-key="Soup"><a href="/cook\?dish=soup" data-soft')
        page = self.get(dish='soup')
        self.assertRegex(page, r'data-key="Soup"><a href="/cook" data-soft aria-current="true"')
        self.assertRegex(page, r'name="dish" value="soup" checked')
        behind = int(re.search(r'name="dish" value="soup"[^>]*><span>Only soup</span><small>([\d,]+)', self.get())[1].replace(',', ''))
        self.assertEqual(behind, self.sure(page)[0])
        self.assertEqual(self.here(self.get(f=1, allergy='peanut', without='olive', dish='soup', minutes='30')), '/cook?dish=soup&minutes=30')    # the form with another choice on top
        self.assertEqual(self.here(self.get(dish='pudding')), '/cook')

    def test_a_quick_pick_with_nutrition(self):
        self.web.post('/cook/pick', data={'f': 1, 'iron': '15', 'maybe': 'of_day', 'pick-name': 'Iron', 'pick-keep': 'of_day', 'pick-art': 'rice', 'pick-do': 'keep'})
        self.assertEqual(self.k.picks()['Iron']['choices'], {'of_day': {'iron': 15}, 'maybe': ['of_day']})
        page = self.get(iron='15', maybe='of_day')
        self.assertRegex(page, r'data-key="Iron"><a href="/cook" data-soft aria-current="true"')
        self.assertIn('href="/cook?iron=15&amp;maybe=of_day"', self.get())

    def test_a_number_that_is_not_complete_says_so(self):
        page = self.get(iron='15')
        self.assertNotRegex(page, r'(?i)source of|rich in|high in')
        self.assertIn('class="goal"', page)

    def test_the_number_behind_a_choice_is_what_you_get(self):
        """The number stands there before you tap, and on the button after it"""
        page = self.get(minutes=60)
        tile = lambda page, group, value: int(re.search(rf'name="{group}" value="{value}"[^>]*><b>[^<]*</b><small>([\d,]+)', page)[1].replace(',', ''))
        for group, value in (('diet', 'vegetarian'), ('effort', 'easy'), ('meal', 'sweet')):
            self.assertEqual(tile(page, group, value), self.sure(self.get(minutes=60, **{group: value}))[0], value)
        self.assertEqual(int(re.search(r'data-set="30"[^>]*><b>30</b><small>([\d,]+)', page)[1].replace(',', '')), self.sure(self.get(minutes=30))[0])
        europe = int(re.search(r'name="cuisine" value="Europe".*?<small>([\d,]+)</small>', page, re.S)[1].replace(',', ''))
        self.assertEqual(europe, self.sure(self.get(minutes=60, cuisine='Europe'))[0])

    def test_no_number_rather_than_a_wrong_one(self):
        self.assertNotIn('<b>Easy</b><small>', self.get(q='soup zonder onion'))

    def test_per_100_g(self):
        form = {'f': 1, 'allergy': 'peanut', 'without': 'olive', 'maybe': 'per_100', 'protein-100': '10', 'protein-100-is': 'least', 'iron-100': '1,5'}
        page = self.get(**form)
        self.assertEqual(self.here(page), '/cook?protein-100=least-10&iron-100=least-1.5')
        self.assertIn('≥ 10 g protein +1', page)
        self.assertRegex(page, r'protein[^<]* per 100 g</p>')
        self.assertNotRegex(page, r'(?i)source of|rich in|high in')
        for one in ('x', 'least-²', 'least-', '9' * 40, 'least-1.2.3', 'least-0'):
            self.get(**{'protein-100': one, 'iron-100': one})

    def test_a_slider_is_only_there_when_you_add_it(self):
        page = self.get()
        self.assertNotIn('name="protein-100"', page)
        url = unescape(re.search(r'href="([^"]*)" data-soft>\+ Protein<', page)[1])
        self.assertEqual(url, '/cook?protein-100=least-10')
        self.assertIn('name="protein-100"', self.web.get(url).text)

    def test_an_older_choice_for_one_serving_stays_and_can_go(self):
        page = self.get(protein='least-20', iron='15')
        self.assertRegex(page, r'<input type="hidden" name="protein" value="20"><input type="hidden" name="protein-is" value="least">')
        self.assertIn('<input type="hidden" name="iron" value="15">', page)
        self.assertIn('href="/cook?iron=15"', page)                                    # the cross of protein

    def test_my_standard_per_100_g(self):
        self.web.post('/cook/standard', data={'f': 1, 'protein-100': '10', 'iron-100': '2', 'maybe': 'per_100', 'keep': 'per_100'})
        self.assertEqual(self.k.per_100(), {'protein': (10, None)})                    # iron cannot be one
        self.k.set('per_100', {})

    def test_the_box_in_the_kitchen(self):
        self.web.post('/look', data={'show': ['days', 'x'], 'sort': 'name'})
        page = self.web.get('/').text
        self.assertIn('data-hide="amount added used"', page)
        fridge = re.findall(r'data-key="([^"]+)" data-open', page[page.index('data-place="fridge"'):page.index('data-place="freezer"')])
        self.assertEqual(fridge, sorted(fridge))


if __name__ == '__main__':
    unittest.main()
