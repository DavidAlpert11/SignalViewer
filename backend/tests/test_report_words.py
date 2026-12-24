"""Every word the Sweeps parts of the report and the page for the boss can ask for is there, in English and in Hebrew - read from the
code itself, never from a list by hand: a key somebody forgot was the whole study's part of a report ("⚠ sweep: 'bpMineBest'")."""
import ast
import glob
import os
import re

import pytest

from app.report_words import WORDS
from app.reportparts_base import S

BACK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = sorted(set(glob.glob(os.path.join(BACK, "svcore", "sweep", "*.py")) + glob.glob(os.path.join(BACK, "app", "*sweep*.py")) + [os.path.join(BACK, "app", "boss_file.py")]))
PAGE = re.compile(r"(bp|rv|tp|rh|sw)[A-Z]\w*|cc_\w+")                # a key of the page's strings
DICTS = {"W": WORDS, "words": WORDS, "S_": S}


def asked():
    """(file:line, the words, the key, whether the code adds to it) of every key the code names."""
    for f in FILES:
        for n in ast.walk(ast.parse(open(f, encoding="utf-8").read())):
            at = f"{os.path.basename(f)}:{getattr(n, 'lineno', 0)}"
            if isinstance(n, ast.JoinedStr) and n.values and isinstance(n.values[0], ast.Constant) and PAGE.fullmatch(str(n.values[0].value)):
                yield at, WORDS, n.values[0].value, True
            elif isinstance(n, ast.Constant) and isinstance(n.value, str) and PAGE.fullmatch(n.value) and not n.value.endswith("_"):
                yield at, WORDS, n.value, False
            elif isinstance(n, ast.Subscript) and isinstance(n.value, ast.Name) and n.value.id == "S_":
                for k in ast.walk(n.slice):                 # S_["a" if one else "b"]: both; what the choice is made by is not a key
                    if isinstance(k, ast.Constant) and isinstance(k.value, str) and re.fullmatch(r"(sv|sweep)_\w+", k.value):
                        yield at, S, k.value, False


@pytest.mark.parametrize("lang", ["en", "he"])
def test_every_word_the_code_asks_for_is_there(lang):
    got = list(asked())
    assert len(got) > 150
    lacks = sorted({f"{at} {k}" for at, d, k, more in got if not (any(x.startswith(k) for x in d[lang]) if more else k in d[lang])})
    assert not lacks, lacks


def test_every_sentence_of_the_conclusion_has_its_words():
    from svcore.sweep.conclude import TEXTS
    assert TEXTS and not [f"{lang} {c}" for lang in ("en", "he") for c in TEXTS if f"cc_{c}" not in WORDS[lang]]
