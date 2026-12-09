#!/usr/bin/env python3
"""Runs backend/svcore/example_data/make_can_bus.py - a car's CAN bus with its DBC, checks, layout and report
(examples/can_bus). Optional argument: the folder to write them in."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
from svcore.example_data import REPO_EXAMPLES, make_can_bus  # noqa: E402

if __name__ == "__main__":
    make_can_bus.main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO_EXAMPLES, "can_bus"))
