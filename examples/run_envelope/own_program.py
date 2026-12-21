"""A program with its own command line - it stands in for YOUR program (an .exe, a simulator) that takes its inputs
as name / value pairs on the command line instead of a parameters file:

    python own_program.py -o <out_dir> [-mc N] [-seed S] -per <n> -perdata <k> name value name value ...

-o        the folder the result is written to (created when missing)
-mc N     Monte Carlo: N samples, ONE ROW PER SAMPLE (each with its seed: S, S+1, ... S+N-1)
-seed S   the first sample's seed (default 1)
-per n    the permutation number - the run's number in the study ({{run_index}})
-perdata  how many name / value pairs follow ({{param_count}}); then the pairs ({{param_pairs}})

It writes <out_dir>/statistics_<n>.csv: a header and a row per sample -

    azimuth,distance,wind,miss_m                     (no -mc / -seed: one row, no seed column)
    azimuth,distance,wind,seed,mc,miss_m             (-mc N or -seed S: a row per sample, its seed and number)

The inputs in the order given, then the output. miss_m is a smooth function of azimuth (degrees) and distance (m),
moved by the wind, plus noise drawn from the sample's seed (the same seed, the same draw: common random numbers) and
larger at a longer distance - so two sets' samples go together but not exactly.
The file's name says nothing Signal Viewer needs: it finds each row's run by its inputs. Python 3.8+, standard library
only.
"""
import math
import os
import random
import sys
from typing import Dict, List, Optional, Tuple

USAGE = "usage: own_program.py -o <out_dir> [-mc N] [-seed S] -per <n> -perdata <k> name value name value ..."


def _number(text: str) -> float:
    return float(text)


def parse(argv: List[str]) -> Tuple[str, Optional[int], Optional[int], int, List[Tuple[str, str]]]:
    """(out_dir, mc, seed, per, pairs) - strictly the format above: anything else is an error."""
    out: Optional[str] = None
    mc: Optional[int] = None
    seed: Optional[int] = None
    per: Optional[int] = None
    k: Optional[int] = None
    i = 0
    while i < len(argv) and k is None:
        flag = argv[i]
        if i + 1 >= len(argv):
            raise ValueError(f"{flag} needs a value")
        val = argv[i + 1]
        if flag == "-o":
            out = val
        elif flag == "-mc":
            mc = int(val)
        elif flag == "-seed":
            seed = int(val)
        elif flag == "-per":
            per = int(val)
        elif flag == "-perdata":
            k = int(val)
        else:
            raise ValueError(f"unknown argument {flag!r}")
        i += 2
    if out is None or per is None or k is None:
        raise ValueError("-o, -per and -perdata are required")
    rest = argv[i:]
    if len(rest) != 2 * k:
        raise ValueError(f"-perdata {k}: {2 * k} arguments (name value ...) expected after it, {len(rest)} given")
    if mc is not None and mc < 1:
        raise ValueError("-mc needs a count of 1 or more")
    return out, mc, seed, per, [(rest[2 * j], rest[2 * j + 1]) for j in range(k)]


def miss(values: Dict[str, float], seed: int) -> float:
    """The miss distance (m): best near azimuth 40 + 2 x wind and distance 1800, plus the seed's noise (its size grows
    with the distance)."""
    az, dist, wind = values.get("azimuth", 0.0), values.get("distance", 1000.0), values.get("wind", 0.0)
    smooth = 3.0 + 4.0 * ((dist - 1800.0) / 400.0) ** 2 + 6.0 * (1.0 - math.cos(math.radians(az - 40.0 - 2.0 * wind))) + 0.3 * wind
    return smooth + random.Random(seed).gauss(0.0, 0.5) * (0.5 + dist / 2000.0)


def main(argv: List[str]) -> int:
    try:
        out, mc, seed, per, pairs = parse(argv)
        values = {n: _number(v) for n, v in pairs}
    except ValueError as e:
        print(f"own_program: {e}\n{USAGE}", file=sys.stderr)
        return 2
    os.makedirs(out, exist_ok=True)
    names = [n for n, _ in pairs]
    sampled = mc is not None or seed is not None
    seed = 1 if seed is None else seed
    header = names + (["seed", "mc"] if sampled else []) + ["miss_m"]
    lines = [",".join(header)]
    for j in range(mc or 1):
        row = [v for _, v in pairs] + ([str(seed + j), str(j + 1)] if sampled else []) + [repr(round(miss(values, seed + j), 6))]
        lines.append(",".join(row))
    path = os.path.join(out, f"statistics_{per}.csv")
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    os.replace(path + ".tmp", path)                     # whole or not there: never half a file
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
