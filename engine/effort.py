"""How much work is a recipe: easy, some work or a project. Counted, not judged, and the reasons come with it.

Three things give 0, 1 or 2 points: the steps, the techniques and the time. 0 or 1 point is easy, 2 or 3 some work, 4 or more a project.
The borders are ours, put where our own recipes split: about one in ten is above the second border of each.
Time not known gives no points and is said. A single long step ("simmer 3 hours") does count: it cannot take less than that.
"""
from dataclasses import dataclass

LEVELS = ('easy', 'some work', 'project')
STEPS, TECHNIQUES, MINUTES = (7, 12), (6, 8), (61, 151)      # from here on 1 point, from here on 2


@dataclass(frozen=True)
class Work:
    """What the text of a recipe says about the work"""
    steps: int
    sentences: int                  # some writers put everything in three long steps
    longest: float | None           # minutes: the longest single time in a step


@dataclass(frozen=True)
class Effort:
    level: str
    points: int
    time_known: bool
    because: tuple


def points(value, borders):
    return sum(value >= b for b in borders)


def duration(minutes):
    """95 -> '1 h 35 min'"""
    hours, rest = divmod(round(minutes), 60)
    return ' '.join(x for x in (f'{hours} h' if hours else '', f'{rest} min' if rest or not hours else '') if x)


def effort(work, techniques, minutes):
    """work: Work, or None when we cannot read the steps. minutes: None = the recipe does not say. -> Effort, or None = not known"""
    if not work:
        return None
    size = max(work.steps, work.sentences // 2)
    why = [f'{work.steps} step{"s" * (work.steps != 1)}' + (f', but long ones: {work.sentences} sentences' if size > work.steps else ''),
           f'{len(techniques)} technique{"s" * (len(techniques) != 1)}' + (f': {", ".join(sorted(techniques))}' if techniques else '')]
    if minutes:
        why.append(f'{duration(minutes)}, says the recipe')
    else:
        why.append('time not known' + (f'; one step alone takes {duration(work.longest)}' if work.longest else ''))
    total = points(size, STEPS) + points(len(techniques), TECHNIQUES) + points(minutes or work.longest or 0, MINUTES)
    return Effort(LEVELS[0 if total < 2 else 1 if total < 4 else 2], total, bool(minutes), tuple(why))
