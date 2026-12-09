#!/usr/bin/env python3
"""Runs backend/svcore/example_data/make_bridge_inspection.py - writes examples/bridge_inspection/."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
from svcore.example_data import make_bridge_inspection  # noqa: E402

if __name__ == "__main__":
    make_bridge_inspection.main()
