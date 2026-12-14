#!/usr/bin/env python3
"""Runs backend/svcore/example_data/make_homework.py - writes the homework example (a second-order step: the
simulation, a noisy measurement, the requirements, the layout and the report) into examples/homework/."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
from svcore.example_data import make_homework  # noqa: E402

if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):     # say what it writes - never write it when asked for help
        print(__doc__)
        sys.exit(0)
    make_homework.main()
