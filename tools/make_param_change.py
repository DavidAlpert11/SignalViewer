#!/usr/bin/env python3
"""Runs backend/svcore/example_data/make_param_change.py (IV5: two runs, one parameter changed); see that file for what
it writes (examples/param_change/)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
from svcore.example_data import make_param_change  # noqa: E402

if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):     # say what it writes - never write it when asked for help
        print(__doc__)
        sys.exit(0)
    make_param_change.main()
