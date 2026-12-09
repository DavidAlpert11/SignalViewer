#!/usr/bin/env python3
"""Runs backend/svcore/example_data/make_ballistics.py - writes examples/ballistics/ (the exterior-ballistics lecture)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
from svcore.example_data import make_ballistics  # noqa: E402

if __name__ == "__main__":
    make_ballistics.main()
