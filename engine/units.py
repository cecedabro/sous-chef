"""Fahrenheit and inches in a recipe, with Celsius and centimetres behind them. The words of the recipe stay as they are."""
import re

FAHRENHEIT = re.compile(r'(?<![\d.,])(\d{2,4})(?:\s*(?:-|–|to)\s*(\d{2,3}))?\s*(?:°\s*F\b|º\s*F\b|degrees\s+F(?:ahrenheit)?\b)(?!\s*[(/]\s*\d+\s*(?:–\s*\d+\s*)?°?\s*C)', re.I)
INCH = re.compile(r'(?<![\d/.])(?<!\d x )(?<!\d × )(\d+(?:\.\d+)?)\s*(?:x|×|by)\s*(\d+(?:\.\d+)?)[\s-]*(?:inch(?:es)?|in\.)(?!\w)(?!\s*\()', re.I)


def celsius(f):
    """350 -> 175: rounded to 5 degrees from 100 °C on, as on an oven; below that to 1, as on a thermometer"""
    c = (f - 32) / 1.8
    return round(c / 5) * 5 if c >= 100 else round(c)


def metric(text):
    """'Bake at 350°F' -> 'Bake at 350°F (175 °C)'. A text that already gives Celsius stays as it is."""
    def oven(m):
        if re.search(r'\d\s*°?\s*C\b[^a-z]{0,4}$', text[max(0, m.start() - 12):m.start()]):       # "180 °C (350 °F)"
            return m[0]
        low, high = int(m[1]), int(m[2] or 0)
        return f'{m[0]} ({celsius(low)}{f" to {celsius(high)}" if high else ""} °C)'

    def tin(m):
        return f'{m[0]} ({float(m[1]) * 2.54:.0f} × {float(m[2]) * 2.54:.0f} cm)'

    return INCH.sub(tin, FAHRENHEIT.sub(oven, text))
