"""The program of the Run walk (test_run_walk.py): `walk_program.py N name value ...`, any of them as `file:name`. It decides by itself what its files are called,
fails at some values, gives a text at others, and says in its result what it was given and which start of it this was (`stamp`: run number @ time)."""
import csv
import json
import os
import sys
import time

here = os.path.dirname(os.path.abspath(__file__))


def now():
    return time.time_ns() + int(float(os.environ.get("WALK_AHEAD", 0)) * 1e9)


def add(name, line):
    """One line more, whole: two programs that add to a file at one moment write over each other on Windows."""
    if os.name != "nt":
        with open(name, "a") as f:
            f.write(line)
        return
    import msvcrt
    with open(name + ".lock", "a") as k:                 # (let go by the system when its program is stopped)
        while True:
            try:
                k.seek(0)
                msvcrt.locking(k.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                time.sleep(.002)
        with open(name, "a") as f:
            f.write(line)
        k.seek(0)
        msvcrt.locking(k.fileno(), msvcrt.LK_UNLCK, 1)


how = json.load(open(os.path.join(here, "how.json")))
a = sys.argv[1:]
late = a.pop(0) if a[0].startswith("late=") else ""   # started by the program itself: it writes the result of the start whose stamp this is
where, number = a[0], a[1]
n = int(a[2])
given = {a[3 + 2 * i].rpartition(":")[2]: a[4 + 2 * i] for i in range(n)}
kind = given.get("controller") or given.get("mode") or ""
g, wind, rec = float(given["q"] if kind == "LQR" else given["gain"]), float(given["wind"]), str(given.get("record")) == "1"
stamp = late[5:] or f"{'R' if rec else ''}{number}@{now()}"
if not late:
    add(os.path.join(here, "starts.log"), json.dumps({"stamp": stamp, "kind": kind, "gain": g, "wind": wind}) + "\n")


def ended(how_):
    """The journal's other half: what became of this start (a run that was stopped has no such line)."""
    add(os.path.join(here, "ends.log"), json.dumps({"number": number, "at": now(), "rec": rec, "kind": kind, "gain": g, "wind": wind, "end": how_}) + "\n")


if not late:
    time.sleep(how["sleep"])
mended = os.path.exists(os.path.join(here, "mended"))
if g == 9 and not mended:                            # a good end, and no result written
    ended("nothing")
    sys.exit(0)
if g % 5 == 0 and not mended:
    ended("failed")
    sys.exit("gain out of range")
out = os.path.join(here, "..", "out", "ship") if how["own"] else where
os.makedirs(out, exist_ok=True)
base = os.path.join(out, ("G%g_W%g%s" % (g, wind, "_" + kind if kind else "")) if how["by_inputs"] else "r_%s" % number)
miss = "n/a" if g % 7 == 3 else "jam" if g % 7 == 4 else (g - 6) ** 2 + wind
if how["late"] and not late:                          # the program is over, and a child of it writes the result - up to so many seconds later
    if "NO_PROCESS" in globals():                    # (study_clock.py: run in the test, where nothing can be forked)
        import subprocess
        subprocess.Popen([sys.executable, os.path.abspath(__file__), "late=" + stamp, *a], start_new_session=True)
        sys.exit(0)
    if hasattr(os, "fork"):
        if os.fork():
            os._exit(0)
        os.setsid()
        for fd in (0, 1, 2):
            os.dup2(os.open(os.devnull, os.O_RDWR), fd)
        late = stamp
if late:
    import random
    time.sleep(random.random() * how["late"])
mine = [(c, v) for c, v in given.items() if c != "record"]
with open(base + ".tmp", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow([*(c for c, _v in mine), "miss", "flow", "stamp"])
    w.writerow([*(v for _c, v in mine), miss, g * 2, stamp])
os.replace(base + ".tmp", base + ".csv")
ended("ok")
if rec:
    with open(base + "_rec.csv", "w") as f:
        f.write("time,y\n" + "".join("%g,%g\n" % (t / 10, t * g) for t in range(20)))
