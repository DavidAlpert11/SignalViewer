"""3D mesh models placed on a map: an OBJ / STL / glTF file read into local metres about its origin (svcore/mesh.py)."""

import math
import os

import numpy as np
from fastapi import APIRouter

from app.common import fail
from svcore import mesh

router = APIRouter()
R_EARTH = 6371008.8


@router.get("/api/mesh")
def mesh_model(path: str, lat: float = 0.0, lon: float = 0.0, alt: float = 0.0, heading: float = 0.0, scale: float = 1.0, up: str = "z"):
    """The model for the 3D view and the flat map: vertices / indices (flat lists) in east, north, up metres about the
    origin (rounded to millimetres), its bounds, its outline seen from above in degrees, and its lowest / highest
    altitude above sea level. A file that cannot be read is a 400 saying why."""
    if not (math.isfinite(scale) and scale > 0 and math.isfinite(heading) and up in ("z", "y")):
        fail(400, "the model's scale must be above 0, its heading a number and its up axis \"z\" or \"y\"")
    try:
        v, f, cols = mesh.load_full_cached(path)
        enu = mesh.place(v, heading, scale, up)
        rings = mesh.footprint(enu, f)
    except mesh.MeshError as e:
        fail(400, str(e))
    lo, hi = enu.min(axis=0), enu.max(axis=0)
    kn = math.degrees(1.0 / R_EARTH)
    ke = kn / max(math.cos(math.radians(lat)), 1e-9)
    # IN6: a model with colours (OBJ materials, glTF base colours) - its triangles grouped by colour, each group a
    # part the 3D view draws in that colour (one instance each: no shader of its own)
    parts = None
    if cols:
        c = np.asarray(cols)
        order = np.argsort(c, kind="stable")
        f = f[order]
        names, start, count = np.unique(c[order], return_index=True, return_counts=True)
        parts = [{"color": str(n), "start": int(a) * 3, "count": int(k) * 3} for n, a, k in zip(names, start, count)]
    return {"name": os.path.basename(path), "triangles": int(len(f)), **({"parts": parts} if parts else {}),
            "vertices": np.round(enu, 3).ravel().tolist(), "indices": f.ravel().tolist(),
            "bounds": {"min": [round(float(x), 3) for x in lo], "max": [round(float(x), 3) for x in hi]},
            "footprint": [[[round(lat + n * kn, 8), round(lon + e * ke, 8)] for e, n in ring] for ring in rings],
            "base": round(alt + float(lo[2]), 3), "top": round(alt + float(hi[2]), 3)}
