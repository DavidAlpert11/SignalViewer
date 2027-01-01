"""What the map says of its tracks' heights (app/heights_seen.py). Each JSON answer is a declared type, as in routes/objects.py."""
from typing import Any, Dict, List, Optional

import numpy as np
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app import heights_seen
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
