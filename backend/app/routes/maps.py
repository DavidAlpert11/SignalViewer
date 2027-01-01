"""Offline map: terrain heights, places and map tiles. Each JSON answer is a declared type, as in routes/objects.py."""

import asyncio
from typing import List, Literal, Optional, Tuple

import numpy as np
from fastapi import APIRouter
from pydantic import BaseModel, Field
from fastapi.responses import Response

from app.common import ABSENT, fail
from app.objecttrack import altitude

router = APIRouter()




class TerrainVersion(BaseModel):
    version: int


@router.get("/api/terrain/version", response_model=TerrainVersion)
def terrain_version():
    """P5: changes when fetched elevation arrived - the 3D view then asks its terrain again (the tile URLs
    carry it, so the browser's cache does not hold the coarser tile)."""
    from app import basemap
    return {"version": basemap.terrain_version()}


class GroundOnline(BaseModel):
    on: bool = False


@router.put("/api/terrain/online", response_model=GroundOnline)
def terrain_online(req: GroundOnline):
    """LM-1: the UI says whether the map's background is an online layer. Only then are finer ground heights
    fetched (Terrain Tiles, AWS) - with the offline map nothing is asked of the internet."""
    from app import basemap
    basemap.set_ground_online(req.on)
    return {"on": basemap.ground_online()}


@router.get("/api/terrain/{z}/{x}/{y}", response_class=Response)
def terrain(z: int, x: int, y: int):
    """Ground heights for the 3D view (from the bundled elevation grids; works offline)."""
    from app import basemap
    data = basemap.terrain_tile(z, x, y)
    if data is None:
        fail(404, "No terrain here.")
    return Response(content=data, media_type="application/octet-stream", headers={"Cache-Control": "max-age=86400"})



class SceneryBody(BaseModel):
    """A tile of the landscape's things, and the tracks' places near it (one every 8 m or so; null: a hole, or between two tracks)."""
    x: int = Field(description="the tile, of the web-Mercator plane at level 15")
    y: int
    lat: List[Optional[float]]
    lon: List[Optional[float]]
    alt: List[Optional[float]] = Field(description="metres above the sea as drawn; null: not known, as if on the ground")
    apart: float = Field(0.0, ge=0, allow_inf_nan=False, description="metres: no place of a track is further than this from one that is sent")
    light: bool = Field(False, description="no graphics card: fewer, and only near the track")
    thin: float = Field(1.0, gt=0, le=1, allow_inf_nan=False, description="a share of them: more would stand at once than the page may hold")
    dark: bool = False
    east: bool = Field(False, description="the sun is in the east")


@router.post("/api/scenery", response_class=Response)
def what_stands_there(req: SceneryBody):
    """The made-up houses, trees and bridges of one tile of the landscape, as a binary glTF (app/scenery.py): never near a track, and never read by
    anything that gives an answer. 204: nothing stands there. Its `extras` say where its frame is, how many of
    each, and where its bridges are: a bridge comes whole, from the one tile its middle is on. The header X-Bridge-Away: 1 (also with 204) says
    that such a bridge does not stand now, by the track it was told of."""
    from app import scenery
    if not len(req.lat) == len(req.lon) == len(req.alt):
        fail(400, "As many longitudes and heights as latitudes.")
    t = scenery.around(req.x, req.y, req.lat, req.lon, req.alt, req.light, req.apart, req.thin)
    away = {"X-Bridge-Away": "1"} if scenery.bridges_away(req.x, req.y, t) else None
    if not len(t):
        return Response(status_code=204, headers=away)
    return Response(content=scenery.glb(t, req.dark, req.east, req.light)[0], media_type="model/gltf-binary", headers=away)


class MapName(BaseModel):
    """A place or an airport the offline map names."""
    x: float = Field(description="longitude")
    y: float = Field(description="latitude")
    n: str = Field(description="in English")
    h: str = Field(description="in Hebrew")
    r: int = Field(description="its rank; 1: the most important")
    a: int = Field(0, description="1: an airport")


class MapNames(BaseModel):
    places: List[MapName]
    attribution: str


@router.get("/api/basemap/places", response_model=MapNames, response_model_exclude_unset=True)
def basemap_places():
    """Place and airport names for the offline map (it draws them itself, in the UI language)."""
    from app import basemap
    if not basemap.available():
        return {"places": [], "attribution": ""}
    return basemap.places()



def tiles_sources() -> set:
    from app import tiles
    return set(tiles.SOURCES) | set(tiles.COMPOSITES)


class LayerReach(BaseModel):
    down: bool


@router.get("/api/tiles/reach", response_model=LayerReach)
def tiles_reach(src: str):
    """Is the online layer `src` not answering right now (the offline map stands in)? Asks nobody: it reads what
    the last tile requests found."""
    from app import tiles
    return {"down": tiles.down(src)}


class PhotoHere(BaseModel):
    src: Optional[str]
    name: str


@router.get("/api/photo/here", response_model=PhotoHere)
def photo_here(lat: float, lon: float):
    """Is there a real photo of this place on this computer already? Its name, or null. Asks nobody."""
    from app import mymaps, photo
    src = photo.covers(lat, lon)
    m = mymaps.get(src) if src and mymaps.is_mine(src) else None
    return {"src": src, "name": m["name"] if m else ""}


@router.get("/api/tiles/{src}/{z}/{x}/{y}", response_class=Response)
async def map_tile(src: str, z: int, x: int, y: int, cached: int = 0, hd: int = 0, sun: str = "", dark: int = 0):
    """A map tile (cached on disk). 204 (no content, nothing in the browser's console) when it could exist but is
    offline and not cached: the map then draws its offline state (R48-E5); 404 for an unknown source or a tile off
    the grid / beyond the source's zoom - a real mistake. `cached=1` (M1: the background picker's thumbnails): an online layer's tile only if
    it is on the disk already - opening the picker never downloads anything. Drawn tiles: `hd` twice as sharp, `sun=e` the
    landscape lit from the east."""
    from fastapi.responses import Response

    from app.tiles import drawing, tile
    if src == "photo":                                    # a real photo already on this computer (app/photo.py): soft edges, never fetched
        from app import photo
        got = await asyncio.to_thread(photo.png, z, x, y, bool(dark))
        return Response(content=got, media_type="image/webp", headers={"Cache-Control": "max-age=300"}) if got else Response(status_code=204)
    if cached and (src in tiles_sources() or src.startswith("my:")):
        from app import mapimage
        data = await asyncio.to_thread(mapimage._cached_online, src, z, x, y)
        if not data:
            return Response(status_code=404)
        media = "image/png" if data[:4] == b"\x89PNG" else "image/jpeg"
        return Response(content=data, media_type=media, headers={"Cache-Control": "no-store"})
    if src.startswith("offline_"):
        r = await asyncio.get_running_loop().run_in_executor(drawing, tile, src, z, x, y, False, 512 if hd else 256, sun == "e")
    else:
        r = await asyncio.to_thread(tile, src, z, x, y)
    if r is None:
        from app.tiles import addressable
        return Response(status_code=204 if addressable(src, z, x, y) else 404)
    return Response(content=r[0], media_type=r[1], headers={"Cache-Control": "max-age=86400"})


# M3: KEEP AN AREA OFFLINE - only from sources whose terms allow bulk downloading (app/tilekeep.py)

class KeepBody(BaseModel):
    src: str
    bounds: List[float]
    zmin: int = 10
    zmax: int = 16
    name: str = ""


class KeepEstimate(BaseModel):
    src: str
    bounds: List[float]
    zmin: int
    zmax: int
    maxZoom: int
    tiles: int
    have: int
    bytes: int
    allowed: bool
    reason: str
    tooMany: bool
    limit: int
    network: bool


class AreaKept(BaseModel):
    id: str
    name: str
    src: str
    bounds: List[float]
    zmin: int
    zmax: int
    tiles: int
    created: str


class KeptArea(AreaKept):
    present: int = Field(description="its tiles on the disk now")
    bytes: int


class KeepStarted(AreaKept):
    estimate: KeepEstimate


class KeepProgress(BaseModel):
    """The download of an area; none was started: `running` alone."""
    running: bool
    id: str = ""
    name: str = ""
    src: str = ""
    total: int = 0
    done: int = 0
    failed: int = 0
    stopped: bool = False
    error: str = ""


class KeptAreas(BaseModel):
    areas: List[KeptArea]


class AreaRemoved(BaseModel):
    removed: int
    freed: int = Field(description="bytes")


@router.post("/api/tiles/keep/estimate", response_model=KeepEstimate)
def keep_estimate(req: KeepBody):
    """How many tiles, about how big, how many are kept already, and whether the layer may be kept (and why)."""
    from app import tilekeep
    try:
        return tilekeep.estimate(req.src, req.bounds, req.zmin, req.zmax)
    except ValueError as e:
        fail(400, str(e))


@router.post("/api/tiles/keep", response_model=KeepStarted)
def keep_start(req: KeepBody):
    """Start downloading the area in the background (progress: /api/tiles/keep/progress)."""
    from app import tilekeep
    try:
        return tilekeep.start(req.src, req.bounds, req.zmin, req.zmax, req.name)
    except ValueError as e:
        fail(400, str(e))


@router.get("/api/tiles/keep/progress", response_model=KeepProgress, response_model_exclude_unset=True)
def keep_progress():
    from app import tilekeep
    return tilekeep.progress()


@router.post("/api/tiles/keep/stop", response_model=KeepProgress, response_model_exclude_unset=True)
def keep_stop():
    from app import tilekeep
    return tilekeep.stop()


@router.get("/api/tiles/areas", response_model=KeptAreas)
def kept_areas():
    """The kept areas with what of them is on the disk now."""
    from app import tilekeep
    return {"areas": tilekeep.areas()}


@router.delete("/api/tiles/areas/{area_id}", response_model=AreaRemoved)
def delete_kept_area(area_id: str):
    from app import tilekeep
    try:
        return tilekeep.delete(area_id)
    except KeyError:
        fail(404, "This kept area is not in the list any more (it was deleted already).")


# M4: MY MAPS - raster MBTiles files and the user's own tile server (app/mymaps.py), layers "my:<id>"

class MyMapBody(BaseModel):
    kind: str
    path: str = ""
    url: str = ""
    name: str = ""
    maxzoom: Optional[int] = None
    attribution: str = ""


class MyMap(BaseModel):
    id: str
    kind: Literal["mbtiles", "xyz", "tms"]
    path: str = ""
    url: str = ""
    name: str
    format: str = Field("", description="of a file's tiles")
    minzoom: int
    maxzoom: int
    bounds: Optional[Tuple[float, float, float, float]] = Field(description="south, west, north, east")
    attribution: str
    src: str = Field(description="its layer: my:<id>")
    ok: bool
    problem: str
    localOnly: bool


class MyMapAdded(MyMap):
    reachable: Optional[bool] = Field(None, description="a server's answer; null: not asked")


class MyMaps(BaseModel):
    maps: List[MyMap]


@router.get("/api/mymaps", response_model=MyMaps, response_model_exclude_unset=True)
def my_maps():
    from app import mymaps
    return {"maps": mymaps.listing()}


@router.post("/api/mymaps", response_model=MyMapAdded, response_model_exclude_unset=True)
def add_my_map(req: MyMapBody):
    from app import mymaps
    try:
        return mymaps.add(req.kind, req.path, req.url, req.name, req.maxzoom, req.attribution)
    except ValueError as e:
        fail(400, str(e))


@router.delete("/api/mymaps/{mid}", response_model=MyMaps, response_model_exclude_unset=True)
def remove_my_map(mid: str):
    from app import mymaps
    try:
        mymaps.remove(mid)
    except KeyError:
        fail(404, "This map is not in My maps any more.")
    return {"maps": mymaps.listing()}


# F5: THE HEIGHT PROFILE - an object's height and the ground under it along the distance (app/heightprofile.py)

class ProfileBody(BaseModel):
    lat: str
    lon: str
    alt: Optional[str] = None
    units: str = "deg"
    altRef: str = "msl"
    n: int = 800


class HeightProfile(BaseModel):
    t: List[float]
    d: List[float] = Field(description="the distance along the track, m")
    alt: Optional[List[Optional[float]]]
    ground: Optional[List[Optional[float]]]
    agl: Optional[List[Optional[float]]]
    length_m: float
    step_m: Optional[float] = Field(description="how far apart the ground's heights are")
    why: str = Field(description="why the ground is coarse or missing, and what to do")


@router.post("/api/profile", response_model=HeightProfile)
async def height_profile(req: ProfileBody):
    from app.heightprofile import profile
    from app.store import store
    from svcore.analysis import align_to
    try:
        t, la = store.signal(req.lat)
        _, lo = store.signal(req.lon)
        alt = None
        if req.alt:
            ta, aa, _known = altitude(store, req.alt)
            alt = align_to(np.asarray(t, dtype=np.float64), np.asarray(ta, dtype=np.float64), aa, "linear")
    except KeyError as e:
        fail(404, f"Signal not found: {e.args[0] if e.args else ''} (its file was closed?)")
    try:
        return await asyncio.to_thread(profile, t, la, lo, alt, max(50, min(4000, req.n)), req.units == "rad", req.altRef)
    except ValueError as e:
        fail(400, str(e))


class VectorsBody(BaseModel):
    lat: str
    lon: str
    vn: str
    ve: str
    alt: Optional[str] = None
    units: str = "deg"
    altRef: str = "msl"
    n: int = 40


class TrackVectors(BaseModel):
    t: List[float]
    lat: List[float]
    lon: List[float]
    alt: Optional[List[Optional[float]]]
    vn: List[float]
    ve: List[float]
    max: float


@router.post("/api/vectors", response_model=TrackVectors)
async def vectors(req: VectorsBody):
    """F6: two signals (north, east) as arrows along an object's track, on the track's own times."""
    from app.heightprofile import vectors_along
    from app.store import store
    from svcore.analysis import align_to
    try:
        t, la = store.signal(req.lat)
        _, lo = store.signal(req.lon)
        t = np.asarray(t, dtype=np.float64)
        def on(sid: str) -> np.ndarray:
            ts, ys = store.signal(sid)
            return align_to(t, np.asarray(ts, dtype=np.float64), np.asarray(ys, dtype=np.float64), "linear")
        vn, ve = on(req.vn), on(req.ve)
        alt = None
        if req.alt:
            ta, aa, _known = altitude(store, req.alt)
            alt = align_to(t, np.asarray(ta, dtype=np.float64), np.asarray(aa, dtype=np.float64), "linear")
    except KeyError as e:
        fail(404, f"Signal not found: {e.args[0] if e.args else ''} (its file was closed?)")
    try:
        return await asyncio.to_thread(vectors_along, t, la, lo, vn, ve, alt, max(2, min(200, req.n)), req.units == "rad", req.altRef)
    except ValueError as e:
        fail(400, str(e))


# =============================================================================
# P7: PLACES - My places (~/.signalviewer/places.json, a file a colleague can be given), import / export,
# the coordinate parser, the ground under a point
# =============================================================================

class PlacesBody(BaseModel):
    places: List[dict] = []


class PlacesFile(BaseModel):
    path: str
    places: List[dict] = []
    title: str = ""


class PlaceModel(BaseModel):
    """A 3D mesh model (OBJ / STL file on this machine) standing at a point place: the place's lat / lon / alt are the file's point (0, 0, 0)."""
    file: str
    heading: float = Field(0, description="degrees clockwise seen from above (0)")
    scale: float = Field(1, description="file units to metres (1)")
    up: Literal["z", "y"] = Field("z", description="the file's up axis (z)")
    site: bool = Field(False, description="a structure to keep away from: every recording's distance from it is judged, as a site file's model (siteModels.ts)")
    clearance: float = Field(0, description="the distance to keep from it, metres (none: 3)")


class PlaceView(BaseModel):
    heading: float = Field(description="degrees")
    pitch: float = Field(description="degrees (down < 0)")
    range: float = Field(description="metres")


class Place(BaseModel):
    """A named point, line or area on every Map (the airfield, the range, the ground station), or a saved camera view (svcore/places.py `clean`)."""
    id: str
    name: str
    kind: Literal["point", "line", "area", "view"]
    lat: float = Field(description="a point's position; a line's / area's first point; a view's camera")
    lon: float
    alt: float = Field(0, description="metres above sea level (a point: the ground there when made; a view: the camera's)")
    top: float = Field(0, description="an area only: metres above sea level of its top - a BODY (a building, a bridge deck); `alt` is then its base (none: from the ground up)")
    points: List[Tuple[float, float]] = Field([], description="line / area: [lat, lon] each")
    icon: Literal["pin", "airfield", "target", "antenna", "flag", "home", "camera"] = "pin"
    color: str = ""
    model: PlaceModel = Field(ABSENT, description="a point only: a 3D model standing at the point")
    note: str = ""
    view: PlaceView = Field(ABSENT, description="a saved view")
    hidden: bool = Field(False, description="not drawn (its eye in the Places panel)")


class MyPlaces(BaseModel):
    places: List[Place]
    path: str


class PlacesKept(BaseModel):
    places: List[Place]


class PlacesRead(BaseModel):
    places: List[Place]
    skipped: int = Field(description="left out: no valid position, or too many")
    site: bool = Field(False, description="from a site file")


class PlacesWritten(BaseModel):
    path: str
    places: int


class PlaceParsed(BaseModel):
    ok: bool
    lat: float = 0
    lon: float = 0


@router.get("/api/places", response_model=MyPlaces, response_model_exclude_unset=True)
def my_places():
    from app import prefs
    from svcore.places import clean_all
    doc = prefs._read("places.json", {})
    return {"places": clean_all(doc.get("places") or []), "path": prefs._path("places.json")}


@router.put("/api/places", response_model=PlacesKept, response_model_exclude_unset=True)
def put_my_places(req: PlacesBody):
    from app import prefs
    from svcore.places import clean_all
    out = clean_all(req.places)
    with prefs._lock:
        prefs._write("places.json", {"version": 1, "places": out})
    return {"places": out}


@router.post("/api/places/import", response_model=PlacesRead, response_model_exclude_unset=True)
async def import_places(req: PlacesFile):
    """Places from a .kml / .kmz / .geojson / .csv file (svcore/places.py), or a site file's bodies, points to inspect and
    3D models (svcore/site.py - what *End to end* puts on the map from the one beside a recording; `site`: its own ids)."""
    import os

    from svcore.places import read_places
    path = os.path.expanduser(req.path or "")
    if not os.path.isfile(path):
        fail(404, f"File not found: {req.path}")
    if path.lower().endswith(".json"):
        from svcore import site as st_
        if await asyncio.to_thread(st_.is_site_file, path):
            try:
                return {"places": st_.file_places(await asyncio.to_thread(st_.load, path), path), "skipped": 0, "site": True}
            except (OSError, st_.SiteError) as e:
                fail(400, f"{os.path.basename(path)}: {e}")
    try:
        places, skipped = await asyncio.to_thread(read_places, path)
    except ValueError as e:
        fail(400, str(e))
    return {"places": places, "skipped": skipped}


@router.post("/api/places/export", response_model=PlacesWritten)
def export_places(req: PlacesFile):
    """Places as one .kml file (Google Earth opens it)."""
    import os

    from svcore.atomic import atomic_open
    from svcore.kml import write_kml
    from svcore.places import clean_all
    path = os.path.abspath(os.path.expanduser(req.path or ""))
    if not path.lower().endswith(".kml"):
        path += ".kml"
    if not os.path.isdir(os.path.dirname(path)):
        fail(400, f"Folder not found: {os.path.dirname(path)}")
    body = write_kml([], clean_all(req.places), title=req.title or "Places")
    with atomic_open(path, "w", "utf-8", "\n") as f:
        f.write(body)
    return {"path": path, "places": len(req.places)}


@router.get("/api/places/parse", response_model=PlaceParsed, response_model_exclude_unset=True)
def parse_place(q: str = ""):
    """A typed position - decimal degrees or degrees-minutes-seconds - as {lat, lon}; ok false when not one."""
    from svcore.places import parse_coords
    p = parse_coords(q)
    return {"ok": True, "lat": p[0], "lon": p[1]} if p else {"ok": False}


class GroundAt(BaseModel):
    ground: Optional[float]
    step: Optional[float]


@router.get("/api/ground", response_model=GroundAt)
def ground(lat: float, lon: float):
    """The ground height (m above sea level) at a point (null where none is known), and how far apart (m) the heights it is read from are."""
    import math

    import numpy as np

    from app import basemap
    h, s = basemap.ground_and_step(np.array([lat]), np.array([lon]), fetch=False)
    g, step = float(h[0]), float(s[0])
    return {"ground": round(g, 1) if math.isfinite(g) else None, "step": step if math.isfinite(step) else None}
