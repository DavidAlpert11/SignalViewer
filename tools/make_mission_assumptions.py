#!/usr/bin/env python3
"""Runs backend/svcore/example_data/make_mission_assumptions.py - writes examples/sweeps/mission_assumptions.csv and
.svsweep (TR9: three working assumptions); with --report also the example's report beside them (TR16: one report -
the decision page with the whole Across report in it), mission_assumptions_report.html: the study across payload_kg
alone, 2 -> 1 -> 3 (the numbers checked in TR14: `git show 1b2888ef:docs/dev/TASKS.md`)."""
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
from svcore.example_data import make_mission_assumptions  # noqa: E402

if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):     # say what it writes - never write it when asked for help
        print(__doc__)
        sys.exit(0)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "examples", "sweeps")
    make_mission_assumptions.main(out)
    if "--report" in sys.argv or "--decision" in sys.argv:
        from signalviewer.cli import main as cli
        with tempfile.TemporaryDirectory() as tmp:
            conf = os.path.join(tmp, "payload.json")          # the study's anchors and left-out combination are for 3
            with open(conf, "w", encoding="utf-8") as f:
                json.dump({"anchors": [], "drop": []}, f)
            if cli(["sweep-across", os.path.join(out, "mission_assumptions.csv"), "--question",
                    os.path.join(out, "mission_assumptions.svsweep"), "--config", conf, "--column", "payload_kg",
                    "--order", "payload_kg=2,1,3",
                    "--out", os.path.join(out, "mission_assumptions_report.html")]) not in (0, 1):
                sys.exit(1)
