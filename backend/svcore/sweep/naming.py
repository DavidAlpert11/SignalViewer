"""How a combination is called, one way everywhere (the page's own: frontend/src/sweeps/naming.ts): each input and its value, and - where several
tables are looked at together - the table it is from, for the same values may be in two of them: "Kp 2.61, Ki 0.32 (design_A)"."""
import re
from typing import Any, Mapping

from svcore.sweep.columns import SOURCE
from svcore.sweep.conclude import exact, known

_FILE = re.compile(r"\.(csv|tsv|txt|xlsx?|parquet|mat|json|h5|hdf5)$", re.I)


def stem(v: Any) -> str:
    """A table by its name, without the file's ending."""
    return _FILE.sub("", str(v or ""))


HE = re.compile("[\u0590-\u05ff]")
_STRONG = re.compile("[A-Za-z\u00c0-\u024f\u0370-\u05ff]")


def own_order(text: str) -> str:
    """A list of names and values in one piece, in its own direction: that of its first name - a Hebrew one begins at the right (the page's: inOrder)."""
    m = _STRONG.search(text)
    return f"{chr(0x2067) if m and HE.match(m[0]) else chr(0x2066)}{text}\u2069"


def name_value(k: str, v: str, gap: str = " ") -> str:
    """With Hebrew in either, each in a piece of its own: the number stays the name's, not the next one's."""
    first = "\u2066" if re.fullmatch(r"-?[\d.,]+(?:e[-+]?\d+)?", v) else "\u2068"          # (-10: with no letter in it, a piece of its own takes the line's direction)
    return f"\u2068{k}\u2069{gap}{first}{v}\u2069" if HE.search(k + v) else f"{k}{gap}{v}"


def set_in_order(text: str, gap: str = " ") -> str:
    """A combination as a sentence of ours has it ("a 1, b = 2 (table)"), to stand in a line of either language."""
    if not HE.search(text):
        return own_order(text)
    parts = (re.fullmatch(r"(.+?)(?: = |[ \u00a0])(\S+(?: \([^()]*\))?)", x) or x for x in text.split(", "))
    return own_order(", ".join(x if isinstance(x, str) else name_value(x[1], x[2], gap) for x in parts))


def called(values: Mapping[str, Any], table: Any = None, gap: str = " ") -> str:
    of = table or next((v for k, v in values.items() if k == SOURCE), None)
    said = ", ".join(f"{k}{gap}{exact(v)}" for k, v in values.items() if k != SOURCE and known(v))
    return said + (f" ({stem(of)})" if of else "")
