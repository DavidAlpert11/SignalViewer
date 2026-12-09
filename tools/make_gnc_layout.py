#!/usr/bin/env python3
"""Runs backend/svcore/example_data/make_gnc_layout.py - writes the end-to-end example's layout and report into examples/gnc_end_to_end/."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
from svcore.example_data import make_gnc_layout  # noqa: E402

if __name__ == "__main__":
    make_gnc_layout.main()
