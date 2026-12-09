#!/usr/bin/env python3
"""Runs backend/svcore/example_data/make_servo_layout.py - writes the servo example's layout and report into examples/simulation/."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
from svcore.example_data import make_servo_layout  # noqa: E402

if __name__ == "__main__":
    make_servo_layout.main()
