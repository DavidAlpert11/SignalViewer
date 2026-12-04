#!/usr/bin/env python3
"""Runs backend/svcore/example_data/make_payload_transfer.py - writes examples/sweeps/payload_transfer.csv and .svsweep."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
from svcore.example_data import make_payload_transfer  # noqa: E402

if __name__ == "__main__":
    make_payload_transfer.main(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "examples", "sweeps"))
