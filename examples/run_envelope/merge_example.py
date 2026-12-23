"""A merge program of your own (Signal Viewer: Next runs - Advanced options - One table from: my program).

    python merge_example.py {{results_dir}} {{out}}

Signal Viewer runs it once a round, after the runs: it reads every statistics_*.csv of the results folder and
writes ONE table to {{out}} - here the rows one after the other, each once (a run written twice keeps its last
row), sorted by run_id. Signal Viewer then adds the round column, matches each row to its run and checks the round.
Replace the body with yours (a MATLAB script, a database query): what matters is one CSV with a header at {{out}}.
Python 3.8+, standard library only.
"""
import csv
import glob
import os
import sys


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print(__doc__)
        return 2
    folder, out = argv
    header, rows = None, {}
    for path in sorted(glob.glob(os.path.join(folder, "statistics_*.csv"))):
        with open(path, newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            header = header or reader.fieldnames
            for r in reader:
                rows[r.get("run_id") or f"{path}:{reader.line_num}"] = r
    if header is None:
        print(f"No statistics_*.csv in {folder}: did the runs write there?", file=sys.stderr)
        return 1
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=header)
        w.writeheader()
        for k in sorted(rows):
            w.writerow(rows[k])
    print(f"{len(rows)} rows -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
