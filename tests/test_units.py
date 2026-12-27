"""Fahrenheit and inches: every good example has a bad one next to it."""
import unittest

from engine.units import metric


class Units(unittest.TestCase):
    def test_oven(self):
        for said, want in (('Bake at 350°F.', 'Bake at 350°F (175 °C).'), ('Heat to 350 degrees F', 'Heat to 350 degrees F (175 °C)'), ('145 °F inside', '145 °F (63 °C) inside'), ('325–350°F', '325–350°F (165 to 175 °C)')):
            self.assertEqual(metric(said), want)

    def test_leaves_alone_what_has_celsius(self):
        for said in ('Bake at 180 °C (350 °F).', 'Bake at 350°F (180°C).', 'Bake at 350°F / 180°C.', '350 g flour', 'Add 4 figs'):
            self.assertEqual(metric(said), said)

    def test_tin(self):
        self.assertEqual(metric('a 9 x 13 inch pan'), 'a 9 x 13 inch (23 × 33 cm) pan')
        self.assertEqual(metric('cut into 2-inch pieces'), 'cut into 2-inch pieces')


if __name__ == '__main__':
    unittest.main()
