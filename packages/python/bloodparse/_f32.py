"""32-bit numbers: LiteParse counts in them, and gives them to Python as they are."""

import math
import struct

_F32 = struct.Struct("f")


def f32(value: float) -> float:
    """The 32-bit number nearest to ``value``."""
    try:
        rounded: float = _F32.unpack(_F32.pack(value))[0]
        return rounded
    except OverflowError:
        return math.copysign(math.inf, value)


def f32_of(text: str) -> float:
    """What the program means by a number: it writes the shortest text that stands for each."""
    return f32(float(text))
