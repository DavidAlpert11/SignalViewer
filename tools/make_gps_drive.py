#!/usr/bin/env python3
"""Runs backend/svcore/example_data/make_gps_drive.py - the GPS example: a city drive under a bridge, its serial port,
checks, layout and report (examples/gps_nmea). Optional argument: the folder to write them in."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "backend"))
from svcore.example_data import REPO_EXAMPLES, make_gps_drive  # noqa: E402

if __name__ == "__main__":
    make_gps_drive.main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO_EXAMPLES, "gps_nmea"))
