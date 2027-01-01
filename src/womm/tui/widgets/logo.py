"""The WOMM logo as terminal pixels: two per cell, one above the other."""

from __future__ import annotations

from rich.style import Style
from rich.text import Text

# docs/assets/logo.svg, redrawn on a 16x14 grid. "." is the background.
_PIXELS = (
    "............ry..",
    ".ccc.......rOyyy",
    "nccl.......rOOO.",
    "nttcl.....rOOOk.",
    ".nttl.nllorOOk..",
    ".ntttbctoorOOk..",
    "..ntttcctoOOk...",
    "..nttttcnoOOk...",
    "...ntttnnooOk...",
    "...pptn.dook....",
    "...nppn.dook....",
    "....pn..dok.....",
    "....pn...r......",
    "....n...........",
)
_COLORS = {
    "n": "#4c7896",
    "b": "#2f83b0",
    "t": "#2fb4d4",
    "c": "#35d0f7",
    "l": "#7fdcf7",
    "p": "#a5d3dc",
    "d": "#a25456",
    "r": "#cf5a50",
    "o": "#f59a40",
    "O": "#ffb765",
    "y": "#ffd796",
    "k": "#a8764a",
}


def logo() -> Text:
    """Return the logo, 16 columns by 7 lines."""
    text = Text(no_wrap=True)
    for upper, lower in zip(_PIXELS[::2], _PIXELS[1::2], strict=True):
        if text:
            text.append("\n")
        for top, bottom in zip(upper, lower, strict=True):
            above, below = _COLORS.get(top), _COLORS.get(bottom)
            if above:
                text.append("▀", Style(color=above, bgcolor=below))
            elif below:
                text.append("▄", Style(color=below))
            else:
                text.append(" ")
    return text
