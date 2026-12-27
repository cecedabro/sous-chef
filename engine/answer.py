"""Yes, no or unknown, always with the reasons. Unknown is a normal answer: it is never turned into a yes or a no."""
from dataclasses import dataclass

YES, NO, UNKNOWN = 'yes', 'no', 'unknown'


@dataclass(frozen=True)
class Answer:
    says: str                       # yes, no or unknown
    because: tuple = ()             # sentences
