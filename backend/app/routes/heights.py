"""What the map says of its tracks' heights (app/heights_seen.py). Each JSON answer is a declared type, as in routes/objects.py."""
from typing import Any, Dict, List, Optional

import numpy as np
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app import gap_seen, heights_seen
from app.common import heavy
from app.routes.export import acmi_objects
from app.store import store

router = APIRouter()


class SeenObject(BaseModel):
    """An object of a map, as far as its height goes."""
    id: str
    lat: str
    lon: str
    alt: Optional[str] = None
    altRef: Optional[str] = None
    kind: Optional[str] = None
    cls: Optional[str] = None
    aim: Optional[str] = None


class HeightsRequest(BaseModel):
    objects: List[SeenObject]
    reference: Optional[str] = Field(None, description="the id of the object whose highest point is asked for")
    plain: bool = Field(False, description="no place is known: the ground is the level 0")
    paper: bool = Field(False, description="a plain ground a person made: a few metres apart is two objects")


class HighestPoint(BaseModel):
    id: str
    t: float
    lat: float
    lon: float
    h: float = Field(description="m above the sea")
    over: float = Field(description="m over the ground there")
    step: Optional[float] = Field(description="how far apart (m) the ground heights there are")


class HeightAt(BaseModel):
    id: str
    h: float = Field(description="m above the sea")
    over: Optional[float] = Field(description="m over the ground there; null: not known")


class CrossingAt(BaseModel):
    lat: float
    lon: float
    of: List[HeightAt] = Field(description="the two, the upper one first")
    step: Optional[float]


class UnderGround(BaseModel):
    """A track that does not fit the ground: under it by more than the two can be wrong by."""
    share: float = Field(description="how much of its time, 0 - 1")
    by: float = Field(description="m under the ground at the worst")
    t: float
    lat: float
    lon: float
    h: float = Field(description="m above the sea, at the worst")
    doubt: float = Field(description="m: what the ground's and the track's heights are known to there")
    step: float = Field(description="how far apart (m) the ground heights there are")
    spans: List[List[float]] = Field(description="from when to when")


class HeightsAnswer(BaseModel):
    aloft: Dict[str, bool] = Field(description="by object: was it off the ground")
    under: Dict[str, UnderGround] = Field(description="by object: where it does not fit the ground that is known")
    peak: Optional[HighestPoint] = Field(description="of the reference; null: it kept to the ground, or its height is not known")
    crossings: List[CrossingAt] = Field(description="where two tracks cross seen from above")
    left: int = Field(description="how many more crossings there are than these")


def _of_map(objects: List[Dict[str, Any]], reference: Optional[str], plain: bool = False, paper: bool = False) -> Dict[str, Any]:
    """The same of the map's objects as the app has them; one that cannot be read (its signal closed) is not in the answer."""
    objs: List[Dict[str, Any]] = []
    for w in objects:
        try:
            o = acmi_objects([w], store, points=heights_seen.WHOLE)[0]
        except (HTTPException, KeyError):
            continue
        objs.append({**{k: np.asarray(o[k], dtype=np.float64) for k in ("t", "lat", "lon", "alt")}, "id": str(w["id"]), "kind": w.get("kind"), "ref": w.get("altRef"), "aim": w.get("aim"),
                     "paper": paper, "one_of": w.get("cls") in ("truth", "navigation", "receiver"), **({} if w.get("alt") and o["altKnown"] else {"alt": None})})
    return heights_seen.seen(objs, reference, plain)


@router.post("/api/track_heights", response_model=HeightsAnswer)
async def track_heights(req: HeightsRequest):
    """What a map says of its tracks' heights (app/heights_seen.py): is each off the ground, the highest point, where two cross."""
    return await heavy(_of_map, [o.model_dump() for o in req.objects], req.reference, req.plain, req.paper)


class GapObject(SeenObject):
    """An object of a map, as far as its place goes."""
    run: str = Field(description="the recording it is from")
    name: Optional[str] = None


class GapRequest(BaseModel):
    objects: List[GapObject]
    reference: Optional[str] = Field(None, description="the map's pair: the id of the reference")
    compared: Optional[str] = Field(None, description="... and of the one compared with it")
    paper: bool = Field(False, description="a plain ground a person made: a few metres apart is two objects")
    limits: Optional[Dict[str, float]] = Field(None, description="the thresholds set in Settings (navErr: a person's own limit), as /api/chain is asked with them")


class WildPlace(BaseModel):
    """A place off the track in a sample or two."""
    of: str = Field(description="whose")
    d: float = Field(description="m off its own track")
    t: float
    n: int = Field(description="samples")


class AfterEnd(BaseModel):
    d: float = Field(description="m")
    t: float
    side: str = Field(description="first | last: which end of the recording holds the number alone")


class ClockShift(BaseModel):
    s: float = Field(description="s the solution's clock would be late (below 0: early)")
    left: float = Field(description="m: the largest gap then")


class HeightGap(BaseModel):
    max: float = Field(description="m, the solution's height from the reference's")
    t: float
    all: Optional[float] = Field(description="m, where it is about the same all along")


class TrackGap(BaseModel):
    """The largest gap between a solution and what it is compared with, sideways, as app/run_nav.py has it."""
    id: str
    of: Optional[str] = Field(description="what it is compared with; null: the other solutions together")
    d: float
    t: float
    lat: float
    lon: float
    lag: float = Field(description="s: its own delay, taken out")
    scatter: Optional[float] = Field(description="m of it that are the receiver's own it is measured from")
    far: List[WildPlace] = Field(description="farther out, in a sample or two alone")
    often: Optional[str] = Field(description="whose of those come again and again: said before the gap")
    then: Optional[AfterEnd] = Field(description="the largest without the first or the last sample or two, where those alone hold the number")
    go: float = Field(description="the moment of what is said first")
    shift: Optional[ClockShift]
    shared: Optional[float] = Field(description="0 - 1, how much of its time the two share; null: nearly all")
    sparse: bool = Field(description="... for the reference's samples being too far apart in the rest")
    upright: bool = Field(description="the two heights are above one zero and were compared too")
    height: Optional[HeightGap] = Field(description="where it is the larger gap, and the two heights are above one zero")


class GapsAnswer(BaseModel):
    gaps: List[TrackGap] = Field(description="of each solution, the farthest first")
    lost: Dict[str, List[List[float]]] = Field(description="by solution: from when to when it went on with no receiver, as the recording says")


def _gaps_of(req: GapRequest) -> Dict[str, Any]:
    objs = [{**o.model_dump(), "paper": req.paper} for o in req.objects]
    return gap_seen.asked(store, objs, req.reference, req.compared, req.limits)


@router.post("/api/track_gaps", response_model=GapsAnswer)
async def track_gaps(req: GapRequest):
    """The largest gap between the map's solutions and what they are compared with (app/gap_seen.py)."""
    return await heavy(_gaps_of, req)
