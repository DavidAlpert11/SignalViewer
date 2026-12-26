#!/usr/bin/env python3
"""Runs backend/svcore/example_data/make_inspection_local.py - writes a small bridge and three flights in local metres into examples/inspection_local/."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
from svcore.example_data import make_inspection_local  # noqa: E402

if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):     # say what it writes - never write it when asked for help
        print(__doc__)
        sys.exit(0)
    make_inspection_local.main()
