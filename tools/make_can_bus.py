#!/usr/bin/env python3
"""Runs backend/svcore/example_data/make_can_bus.py - a car's CAN bus with its DBC, checks, layout and report
(examples/can_bus). Optional argument: the folder to write them in. `--vector`: the drive's first half minute as
Vector BLF and ASAM MF4 (needs python-can and asammdf - the [can] extra)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
from svcore.example_data import REPO_EXAMPLES, make_can_bus  # noqa: E402

if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if a != "--vector"]
    folder = args[0] if args else os.path.join(REPO_EXAMPLES, "can_bus")
    if "--vector" in sys.argv:
        make_can_bus.vector(folder)
    else:
        make_can_bus.main(folder)
