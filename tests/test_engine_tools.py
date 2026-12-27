"""Tools read from the text of a recipe, and what you can make with yours. Each rule has a good and a bad example."""
import unittest

from engine import tools
from engine.answer import NO, UNKNOWN, YES
from engine.knowledge import Knowledge

K = Knowledge()


def read(*steps, equipment=(), language='en', title='A dish'):
    text = f'# {title}\n\n'
    if equipment:
        text += '## Equipment\n\n' + '\n'.join(f'- {x}' for x in equipment) + '\n\n'
    return tools.of_recipe(text + '## Procedure\n\n' + '\n'.join(f'1. {s}' for s in steps), language)


def needs(*steps, **more):
    return {n.tool: n.need for n in read(*steps, **more)}


class Reading(unittest.TestCase):
    def test_every_word_is_a_good_pattern(self):
        for language, reader in tools.READERS.items():
            for tool, x in tools.TOOLS.items():
                self.assertEqual({'en', 'nl', 'words'}, set(x), tool)
                self.assertTrue(x['words'][language], tool)
                self.assertIsNone(reader.tools[tool].fullmatch(''), tool)

    def test_needed_with_its_sentence(self):
        n, = read('Mix it all. Preheat the oven to 180°C.')
        self.assertEqual((n.tool, n.need, n.how, n.where, n.sentence), ('oven', 'needed', 'named', 'step', 'Preheat the oven to 180°C.'))

    def test_the_longest_name_wins(self):
        self.assertEqual(needs('Brown the beef in a Dutch oven.'), {'dutch-oven': 'needed'})
        self.assertEqual(needs('Blend it with an immersion blender.'), {'hand-blender': 'needed'})
        self.assertEqual(needs('Heat it in the microwave oven.'), {'microwave': 'needed'})

    def test_something_else_with_the_same_word(self):
        for step in ('Use oven mitts.', 'Pour into an ovenproof dish.', 'Cut in the butter with a pastry blender.', 'Mix in the baking powder on a baking sheet.', 'Serve with grilled chicken.', 'Add the spice blend.'):
            self.assertEqual(needs(step), {}, step)
        self.assertEqual(needs('Zet de pan met de inhoud boven een laag vuur en laat het gaarstoven.', language='nl'), {})

    def test_one_of(self):
        self.assertEqual(needs('Grind it in a blender, food processor, or mortar and pestle.', 'Take it out of the blender.'), dict.fromkeys(('blender', 'food-processor', 'mortar'), 'one of'))
        self.assertEqual(needs('Pureer het met een staafmixer of in een keukenmachine.', language='nl'), {'hand-blender': 'one of', 'food-processor': 'one of'})
        self.assertEqual(needs('Use a blender, a mixer and a wok.'), dict.fromkeys(('blender', 'mixer', 'wok'), 'needed'))

    def test_or_something_that_everybody_has(self):
        for step in ('Heat the oil in a wok or large frying pan.', 'Beat it with a whisk or electric mixer.', 'Cook it in a microwave, a pressure cooker, or slowly on a stove.', 'Heat a cast-iron skillet or wok.'):
            self.assertEqual(set(needs(step).values()), {'optional'}, step)
        self.assertEqual(needs('Melt it in a wok or pan.', 'Stir it in the wok.'), {'wok': 'optional'})

    def test_optional(self):
        for step in ('If desired, blend it with a stick blender.', 'If you have a thermometer, aim for 180°C.', 'Beat it; alternatively, use a food processor.', 'Whisk it well. You can also use a mixer.'):
            self.assertEqual(set(needs(step).values()), {'optional'}, step)
        self.assertEqual(needs('Mix it.', equipment=['Blender (optional)', 'Oven']), {'blender': 'optional', 'oven': 'needed'})
        self.assertEqual(needs('Bake it in the oven, and serve with cream if desired.'), {'oven': 'needed'})

    def test_optional_first_and_needed_later(self):
        self.assertEqual(needs('If desired, toast the nuts in the oven.', 'Put the cake in the oven for an hour.'), {'oven': 'needed'})

    def test_without(self):
        self.assertEqual(needs('You can make this without an oven.'), {})
        self.assertEqual(needs('If you do not have a blender, mash it with a fork.'), {'blender': 'optional'})

    def test_a_word_that_asks_for_a_tool(self):
        self.assertEqual([(n.tool, n.how) for n in read('Bake for 40 minutes.')], [('oven', 'action')])
        self.assertEqual(set(needs('Purée the soup.')), {'blender', 'hand-blender', 'food-processor'})
        self.assertEqual(needs('Heat oil to 175°C.'), {'deep-fryer': 'needed'})
        self.assertEqual(needs('Spread the raspberry purée over the cake.'), {})
        self.assertEqual(needs('Bake on a griddle.'), {'griddle': 'needed'})
        self.assertEqual(needs('Pound the chicken flat.'), {})

    def test_two_ways(self):
        both = '# Mix\n\n## Procedure\n\n### Oven method\n\n1. Bake it in the oven.\n\n### {}\n\n1. {}\n'
        self.assertEqual({n.tool: n.need for n in tools.of_recipe(both.format('Microwave method', 'Microwave it.'))}, {'oven': 'one of', 'microwave': 'one of'})
        self.assertEqual({n.tool: n.need for n in tools.of_recipe(both.format('Stovetop method', 'Fry it in a pan.'))}, {'oven': 'optional'})

    def test_the_title(self):
        self.assertEqual([(n.tool, n.where) for n in read('Boil on high.', title='Microwave Porridge')], [('microwave', 'title')])

    def test_no_steps_is_not_known(self):
        self.assertIsNone(tools.of_recipe('# Soup\n\nAn old soup.\n'))


class Yours(unittest.TestCase):
    CAKE = staticmethod(lambda: read('Mix in a blender or food processor.', 'Bake in the oven.'))

    def test_enough(self):
        self.assertEqual(tools.enough(self.CAKE(), {'oven': True, 'blender': False, 'food-processor': True}).says, YES)
        self.assertEqual(tools.enough([], {}).says, YES)

    def test_no_names_the_sentence(self):
        a = tools.enough(self.CAKE(), {'oven': False})
        self.assertEqual((a.says, a.because), (NO, ('you do not have: oven: "Bake in the oven."',)))

    def test_not_asked_is_unknown(self):
        self.assertEqual(tools.enough(self.CAKE(), {'oven': True, 'blender': False}).says, UNKNOWN)
        self.assertEqual(tools.enough(None, {'oven': True}).says, UNKNOWN)


class InTheData(unittest.TestCase):
    def test_every_tool_has_proof_that_is_in_the_recipe(self):
        files = K.recipe_info()
        for r in list(K.recipe_tools)[::40]:
            text = (tools.Path(tools.__file__).parent.parent/'catalogue'/files[r]['file']).read_text(encoding='utf-8')
            plain = tools.re.sub(r'\*\*?|\[([^\]]*)\]\([^)]*\)', lambda m: m[1] or '', text)
            for n in K.recipe_tools[r]:
                self.assertIn(n.tool, tools.TOOLS)
                self.assertIn(n.sentence, plain, r)

    def test_a_choice_is_never_alone(self):
        for r, some in K.recipe_tools.items():
            for number in {n.one_of for n in some} - {None}:
                self.assertGreater(sum(n.one_of == number for n in some), 1, r)
