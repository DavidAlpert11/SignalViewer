"""A program that lives in a bin folder - it stands in for YOUR .exe (tools/own_exe/program.c is the same one in C):

    program -o <out_dir> [-mc N] [-seed S] -per <n> -perdata <k> name value name value ...
    program -sweep <n>            the same, its arguments read from permutations/permutations.json, entry <n>

A name is a plain input (azimuth 40) or a field of an XML file (../model/config.xml:distance 1500): the file's value is
replaced for this run only, the file is never written. Every relative path counts from the folder the program is
started in (the bin folder). Everything else of the model comes from ../model/config.xml.

It writes <out_dir>/stat_<c>.csv: c is a counter of ITS OWN (1, 2, 3 ... in the order the runs end), so the name does
not say which run it is; the column `per` does - the number it was given by -per:

    per,miss_m,flight_s                (with -mc / -seed: per,seed,miss_m,flight_s - a row per sample)

permutations.json: {"1": "-o ... -per 1 ...", "2": ...} or [["1", "-o ..."], ["2", ...]].
Python 3.8+, standard library only.
"""
import json
import math
import os
import random
import re
import sys
from typing import Dict, List

MODEL = "../model/config.xml"
PERMUTATIONS = "permutations/permutations.json"


def split(line: str) -> List[str]:
    """A command line's arguments; "..." or '...' keeps spaces together."""
    return [a or b or c for a, b, c in re.findall(r'"([^"]*)"|\'([^\']*)\'|(\S+)', line)]


def entry(n: str) -> List[str]:
    with open(PERMUTATIONS, encoding="utf-8") as f:
        d = json.load(f)
    rows = d if isinstance(d, dict) else dict(d)
    if n not in rows:
        raise ValueError(f"{PERMUTATIONS} has no permutation {n}")
    return split(rows[n])


def field(path: str, name: str) -> float:
    with open(path, encoding="utf-8") as f:
        m = re.search(rf"<{re.escape(name)}(?:\s[^>]*)?>([^<]*)<", re.sub(r"<!--.*?-->", "", f.read(), flags=re.S))
    if not m:
        raise ValueError(f"{path} has no field <{name}>")
    return float(m.group(1))


def main(argv: List[str]) -> int:
    try:
        if argv[:1] == ["-sweep"] and len(argv) == 2:
            argv = entry(argv[1])
        k = argv.index("-perdata")
        opts = dict(zip(argv[:k:2], argv[1:k:2]))
        pairs = argv[k + 2:]
        if len(pairs) != 2 * int(argv[k + 1]):
            raise ValueError(f"-perdata {argv[k + 1]}: {len(pairs)} arguments follow it")
        v: Dict[str, float] = {n: field(MODEL, n) for n in ("distance", "speed", "mass")}
        for name, val in zip(pairs[::2], pairs[1::2]):
            path, _, plain = name.rpartition(":")
            if path:
                field(path, plain)                  # the field must be there: a wrong name is an error, not ignored
            v[plain] = float(val)
        out, per = opts["-o"], int(opts["-per"])
        seeds = [int(opts.get("-seed", 1)) + i for i in range(int(opts.get("-mc", 1)))]
    except (OSError, ValueError, KeyError) as e:
        print(f"program: {e}\nusage: program -o <out_dir> [-mc N] [-seed S] -per <n> -perdata <k> name value ... | program -sweep <n>",
              file=sys.stderr)
        return 2
    sampled = "-mc" in opts or "-seed" in opts
    lines = ["per," + ("seed," if sampled else "") + "miss_m,flight_s"]
    for seed in seeds:
        miss = (3 + 4 * ((v["distance"] - 1800) / 400) ** 2 + 0.3 * v.get("wind", 0) + 0.05 * abs(v["mass"] - 12)
                + 6 * (1 - math.cos(math.radians(v.get("azimuth", 0) - 40 - 2 * v.get("wind", 0)))))
        if sampled:
            miss += random.Random(seed).gauss(0, 0.5)
        lines.append(f"{per}," + (f"{seed}," if sampled else "") + f"{miss:.6f},{v['distance'] / v['speed']:.6f}")
    os.makedirs(out, exist_ok=True)
    c = 1
    while True:                                     # its own counter: the first number no other run has taken
        try:
            f = open(os.path.join(out, f"stat_{c}.csv"), "x", encoding="utf-8", newline="\n")
            break
        except FileExistsError:
            c += 1
    with f:
        f.write("\n".join(lines) + "\n")
    print(f"permutation {per}: miss {miss:.3f} m -> {f.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
