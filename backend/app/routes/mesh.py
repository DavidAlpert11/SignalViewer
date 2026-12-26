"""3D mesh models placed on a map: an OBJ / STL / glTF file read into local metres about its origin (svcore/mesh.py),
and a person's own file as the model of a vehicle that moves (svcore/vehicle_model.py)."""

import math
import os
from typing import List, Optional

import numpy as np
from fastapi import APIRouter, Response
from pydantic import BaseModel

from app.common import fail
from svcore import mesh, vehicle_model

router = APIRouter()


@router.get("/api/mesh")
def mesh_model(path: str, lat: float = 0.0, lon: float = 0.0, alt: float = 0.0, heading: float = 0.0, scale: float = 1.0, up: str = "z"):
    """The model for the map: vertices / indices (flat lists) in east, north, up metres about the
    origin (rounded to millimetres), its bounds, and its lowest / highest altitude above sea level. A file that cannot be read is a 400 saying why."""
    if not (math.isfinite(scale) and scale > 0 and math.isfinite(heading) and up in ("z", "y")):
        fail(400, "the model's scale must be above 0, its heading a number and its up axis \"z\" or \"y\"")
    try:
        v, f, cols = mesh.load_full_cached(path)
        enu = mesh.place(v, heading, scale, up)
    except mesh.MeshError as e:
        fail(400, str(e))
    lo, hi = enu.min(axis=0), enu.max(axis=0)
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
            "base": round(alt + float(lo[2]), 3), "top": round(alt + float(hi[2]), 3)}


@router.get("/api/mesh/vehicle.glb")
def vehicle_glb(path: str, heading: float = 0.0, scale: float = 1.0, up: str = "", run: Optional[str] = None):
    """A person's own file as the model of a vehicle on the map: one .glb with the conventions of the app's own models. `run`:
    the recording beside which the file is looked for when it is not at its path. A file that cannot be read: a 400 saying why."""
    from app.store import store
    try:
        got = vehicle_model.made({"file": path, "heading": heading, "scale": scale, "up": up or None}, store.folders_of(run))
    except mesh.MeshError as e:
        fail(400, str(e))
    return Response(got["glb"], media_type="model/gltf-binary", headers={"Cache-Control": "no-cache"})


@router.get("/api/mesh/vehicle")
def vehicle_info(path: str, heading: float = 0.0, scale: float = 1.0, up: str = "", run: Optional[str] = None):
    """What the object's window says of the same file: its size in metres (length along its front, width, height), the parts
    that can turn, whether anything takes the object's colour, whether its middle stands for a far (0, 0, 0)."""
    from app.store import store
    try:
        got = vehicle_model.made({"file": path, "heading": heading, "scale": scale, "up": up or None}, store.folders_of(run))
    except mesh.MeshError as e:
        fail(400, str(e))
    return {k: v for k, v in got.items() if k != "glb"}


class Drawn(BaseModel):
    objects: List[dict] = []


@router.put("/api/objects/drawn")
def objects_drawn(req: Drawn):
    """How a person chose to have the objects of the maps drawn - [{run, lat, kind?, model?}], all of them, instead of those
    before: the automatic report's scenes draw the same (sites.vehicle_drawn)."""
    from app.store import store
    store.drawn = [{k: o[k] for k in ("run", "lat", "kind", "model") if o.get(k)} for o in req.objects if o.get("run")]
    return {"objects": len(store.drawn)}


class SiteModels(BaseModel):
    models: List[dict] = []


@router.put("/api/site/models")
def site_models(req: SiteModels):
    """The placed 3D models marked *A structure to keep away from*, all of them (instead of those before): every recording's
    distance from them is judged as from a site file's model - the line over the map, the checks, the report."""
    from app import sites
    from app.store import store
    from svcore.site import SiteError
    try:
        return {"models": sites.set_models(store, req.models)}
    except SiteError as e:
        fail(400, str(e))
