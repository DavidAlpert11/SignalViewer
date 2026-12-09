#!/usr/bin/env python3
"""Make the W14 example: three drones that must fly with the same attitude gains (examples/drones/). The recipe is
backend/svcore/example_data/make_drones.py (moved there 2026-12-09 so the app can write the example on first use).

    python tools/make_drone_sweeps.py            # writes examples/drones/drone_{a,b,c}.csv + drones.svstudy.json
"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
from svcore.example_data import make_drones  # noqa: E402

if __name__ == "__main__":
    make_drones.main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "examples", "drones"))
