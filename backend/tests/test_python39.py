"""The code runs on the oldest Python it is offered for (3.9). A newer one reads f-strings that 3.9 cannot, and nobody saw it before a
release was ready (2026-12-26: 1.63.0 would not have started there). On 3.12+ the f-strings' own tokens tell; on 3.9 the parser does."""
import ast
import io
import os
import subprocess
import sys
import tokenize

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..")


def too_new(src: str) -> list:
    """the lines whose f-strings (or an unpacking inside an index) Python 3.9 cannot read"""
    bad = [n.lineno for n in ast.walk(ast.parse(src, feature_version=(3, 9)))
           if isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Tuple) and any(isinstance(e, ast.Starred) for e in n.slice.elts)
           and (n.slice.lineno, n.slice.col_offset) == (n.slice.elts[0].lineno, n.slice.elts[0].col_offset)]     # (in brackets of its own: it can)
    if sys.version_info < (3, 12):
        return bad
    quotes: list = []                                    # the quotes of the f-strings we are inside
    for t in tokenize.generate_tokens(io.StringIO(src).readline):
        if t.type in (tokenize.FSTRING_START, tokenize.STRING):
            q = t.string.lstrip("rRbBuUfF")
            q = q[:3] if q[:3] in ('"""', "\'\'\'") else q[:1]
            if quotes and any(q[0] == o[0] and len(q) >= len(o) or o in t.string for o in quotes):
                bad.append(t.start[0])
            if t.type == tokenize.STRING and quotes and "\\" in t.string:
                bad.append(t.start[0])
            if t.type == tokenize.FSTRING_START:
                quotes.append(q)
        elif t.type == tokenize.FSTRING_END:
            quotes.pop()
        elif quotes and (t.type == tokenize.COMMENT or (t.type == tokenize.NL and len(quotes[-1]) == 1)):
            bad.append(t.start[0])
    return bad


def test_the_check_sees_what_39_cannot_read():
    for src in ("f\'{o[\'a\']}\'", 'f"{", ".join(x)}"', "a[1, *b]", 'f"{x if y else \'\\n\'}"', 'f"{f"{a}"}"'):
        if sys.version_info >= (3, 12):
            assert too_new(src), src
    for src in ("f\"{o[\'a\']}\"", 'f"""{", ".join(x)}"""', "a[(1, *b)]", 'f"{x}\\n"', "f\"{f\'{a}\'}\""):
        assert not too_new(src), src


def test_every_file_can_be_read_by_python_39():
    files = subprocess.run(["git", "ls-files", "-z", "*.py"], cwd=ROOT, capture_output=True, text=True).stdout.split("\0")
    bad = []
    for f in filter(None, files):
        path = os.path.join(ROOT, f)
        if os.path.exists(path):
            with open(path, encoding="utf-8") as h:
                try:
                    bad += [f"{f}:{n}" for n in too_new(h.read())]
                except SyntaxError as e:
                    bad.append(f"{f}:{e.lineno} {e.msg}")
    assert not bad, bad
