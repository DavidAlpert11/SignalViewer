#!/usr/bin/env python3
"""Runs backend/svcore/example_data/make_mission_assumptions.py - writes examples/sweeps/mission_assumptions.csv and
.svsweep (TR9: three working assumptions)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
from svcore.example_data import make_mission_assumptions  # noqa: E402

if __name__ == "__main__":
    make_mission_assumptions.main(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "examples", "sweeps"))
