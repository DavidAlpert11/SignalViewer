"""IMP-1: the terrain a fall ends on, given to svcore/ballistic.py (svcore does not import app): the heights kept on this
computer - the bundled grids, the person's .hgt files, Terrain Tiles already here. Nothing is fetched for it."""
from typing import Tuple

import numpy as np

from svcore import ballistic


def heights(lat: np.ndarray, lon: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
    from app import basemap                      # (it opens its grids: only when a fall is asked for)
    g, step = basemap.ground_and_step(lat, lon, fetch=False)
    return np.asarray(g, dtype=np.float64), np.asarray(step, dtype=np.float64)


ballistic.GROUND = heights
