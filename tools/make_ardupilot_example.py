#!/usr/bin/env python3
"""Runs backend/svcore/example_data/make_ardupilot_example.py - writes examples/ardupilot/ (the flight log's layout and report)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
from svcore.example_data import make_ardupilot_example  # noqa: E402

if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):     # say what it writes - never write it when asked for help
        print(__doc__)
        sys.exit(0)
    make_ardupilot_example.main()
