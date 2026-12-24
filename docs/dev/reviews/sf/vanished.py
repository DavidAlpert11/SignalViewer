"""What the screens said before and no longer say: the strings used by the Sweeps page's code at one commit and not at
another (nothing may vanish unnoticed - owner, 2026-12-23). python docs/dev/reviews/sf/vanished.py [BEFORE] [AFTER]"""
import re
import subprocess
import sys

PATHS = ("frontend/src/components/sweeps/", "frontend/src/sweeps/")
WORDS = ("frontend/src/i18n/sweepsResults.ts", "frontend/src/i18n/sweepsStrip.ts", "frontend/src/i18n/sweepsFlow.ts", "frontend/src/sweeps/i18n.ts", "frontend/src/i18n/study.ts", "frontend/src/i18n/welcome.ts")


def git(*a: str) -> str:
    return subprocess.run(["git", *a], capture_output=True, text=True, check=True).stdout


def used(ref: str) -> set:
    names = [f for f in git("ls-tree", "-r", "--name-only", ref, "frontend/src").split()
             if f.endswith((".ts", ".tsx")) and "i18n" not in f and ".test." not in f]
    out = subprocess.run(["git", "cat-file", "--batch"], input="".join(f"{ref}:{f}\n" for f in names), capture_output=True, text=True, check=True).stdout
    return set(re.findall(r"\w+", out))


before, after = (sys.argv + ["173a75a", "HEAD"][len(sys.argv) - 1:])[1:3]
there = set(git("ls-tree", "-r", "--name-only", before, "frontend/src").split())          # (an old commit has not all of them)
text = "".join(git("show", f"{before}:{w}") for w in WORDS if w in there)
said = {m[1]: m[3] for m in re.finditer(r"\b([a-z][A-Za-z0-9]{3,})\s*:\s*([\"'`])((?:\\.|(?!\2).)*)\2", text)}
was, now = used(before), used(after)
gone = [k for k in said if k in was and k not in now]
print(f"{len(gone)} strings used at {before} and not at {after}:")
for k in gone:
    print(f"  {k:26} {said[k][:120]}")
