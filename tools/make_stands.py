"""
Build what really stands there for the 3D map: buildings, masts, woods and bridges of an area (MAP M6; read by backend/app/stands.py).
Run by hand, on a machine with internet; the app itself never fetches any of it.

    python tools/make_stands.py --name ein_gev --bbox 32.7615,35.615,32.8065,35.6685        # south,west,north,east (about 5 x 5 km)
    python tools/make_stands.py --count 29.3,34.1,33.5,36.0                                # how many buildings, from the index alone

Source: Overture Maps (https://overturemaps.org), GeoParquet on AWS Open Data, no key. Only the index of each file and the row groups that
touch the area are read, by range requests. Licences: buildings ODbL ((c) OpenStreetMap contributors, Microsoft, Google, Esri), base theme
ODbL (OpenStreetMap), land cover CC BY 4.0 (ESA WorldCover): the map shows the attribution.
Needs pyarrow (already needed by the app's Parquet reader).
"""
import argparse
import concurrent.futures as cf
import os
import re
import struct
import sys
import time
import urllib.request

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "backend"))
HOST = "https://overturemaps-us-west-2.s3.us-west-2.amazonaws.com/"
RELEASE = "2026-12-16.0"
CACHE = os.path.join(os.path.expanduser("~"), ".cache", "sv-stands")
TYPES = {"building": "theme=buildings/type=building", "part": "theme=buildings/type=building_part", "infra": "theme=base/type=infrastructure",
         "land": "theme=base/type=land", "cover": "theme=base/type=land_cover", "segment": "theme=transportation/type=segment"}


def get(url, a=None, b=None, tries=5):
    """The bytes a..b (not with b) of a file on the server."""
    head = {"User-Agent": "stands-builder/1"} | ({"Range": f"bytes={a}-{b - 1}"} if a is not None else {})
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=head), timeout=120) as r:
                body = r.read()
            if a is not None and len(body) != b - a:
                raise OSError(f"{len(body)} bytes of {b - a}")
            return body
        except OSError:
            if i == tries - 1:
                raise
            time.sleep(2 ** i)


def files(kind):
    """[(key, size)] of a type's files."""
    out, token = [], ""
    while True:
        s = get(f"{HOST}?list-type=2&prefix=release/{RELEASE}/{TYPES[kind]}/{token}").decode()
        out += [(k, int(n)) for k, n in re.findall(r"<Key>([^<]+)</Key>.*?<Size>(\d+)</Size>", s)]
        more = re.search(r"<NextContinuationToken>([^<]+)<", s)
        if not more:
            return out
        token = "&continuation-token=" + urllib.request.quote(more.group(1), safe="")


class Ranged:
    """A file on the server as pyarrow wants one: each read a range request, its index kept on the disk."""
    def __init__(self, key, size):
        self.url, self.size, self.at, self.closed, self.read_bytes = HOST + key, size, 0, False, 0
        os.makedirs(CACHE, exist_ok=True)
        path = os.path.join(CACHE, key.replace("/", "_") + ".foot")
        if os.path.exists(path):
            with open(path, "rb") as f:
                self.foot = f.read()
        else:
            n = struct.unpack("<I", get(self.url, size - 8, size - 4))[0] + 8
            self.foot = get(self.url, size - n, size)
            with open(path + ".part", "wb") as f:
                f.write(self.foot)
            os.replace(path + ".part", path)

    def readable(self): return True
    def seekable(self): return True
    def writable(self): return False
    def tell(self): return self.at
    def flush(self): pass
    def close(self): self.closed = True

    def seek(self, n, whence=0):
        self.at = n + (0 if whence == 0 else self.at if whence == 1 else self.size)
        return self.at

    def read(self, n=-1):
        n = self.size - self.at if n is None or n < 0 else min(n, self.size - self.at)
        a, self.at = self.at, self.at + n
        lo = self.size - len(self.foot)
        if a >= lo:
            return self.foot[a - lo:a - lo + n]
        self.read_bytes += n
        return get(self.url, a, a + n) if n else b""


def groups(kind, box):
    """[(key, size, row group, rows, whole inside)] of the row groups that touch the box (south, west, north, east) - from the indexes alone."""
    import pyarrow.parquet as pq
    s, w, n, e = box

    def one(ks):
        md = pq.ParquetFile(Ranged(*ks)).metadata
        names = [md.row_group(0).column(i).path_in_schema for i in range(md.num_columns)]
        col = {k: names.index("bbox." + k) for k in ("xmin", "xmax", "ymin", "ymax")}
        out = []
        for g in range(md.num_row_groups):
            rg = md.row_group(g)
            st = {k: rg.column(i).statistics for k, i in col.items()}
            x0, x1, y0, y1 = st["xmin"].min, st["xmax"].max, st["ymin"].min, st["ymax"].max
            if x0 <= e and x1 >= w and y0 <= n and y1 >= s:
                out.append((*ks, g, rg.num_rows, x0 >= w and x1 <= e and y0 >= s and y1 <= n))
        return out
    with cf.ThreadPoolExecutor(6) as ex:
        return [g for part in ex.map(one, files(kind)) for g in part]


def rows(kind, box, columns):
    """The rows of a type whose box touches `box`."""
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq
    s, w, n, e = box
    out, read = [], 0
    for key, size, g, _n, _in in groups(kind, box):
        f = Ranged(key, size)
        pf = pq.ParquetFile(f)
        has = [c for c in columns if c in pf.schema_arrow.names]
        t = pf.read_row_group(g, columns=has + ["bbox"])
        b = t["bbox"].combine_chunks()
        k = pc.and_(pc.and_(pc.less_equal(b.field("xmin"), e), pc.greater_equal(b.field("xmax"), w)), pc.and_(pc.less_equal(b.field("ymin"), n), pc.greater_equal(b.field("ymax"), s)))
        out.append(t.filter(k))
        read += f.read_bytes
    print(f"{kind}: {len(out)} row groups, {read / 1e6:.0f} MB read, {sum(len(t) for t in out)} rows", flush=True)
    return pa.concat_tables(out, promote_options="default").to_pylist() if out else []


# ------------------------------------------------------------------ what is kept
def shapes(wkb):
    """(type, [rings]) for every part of a WKB geometry: 1 a point, 2 a line, 3 a polygon."""
    out, at = [], 0

    def one():
        nonlocal at
        e = "<" if wkb[at] else ">"
        kind = struct.unpack_from(e + "I", wkb, at + 1)[0] & 0xFF
        at += 5

        def pts(n):
            nonlocal at
            a = np.frombuffer(wkb, dtype=e + "f8", count=2 * n, offset=at).reshape(n, 2)
            at += 16 * n
            return a

        def count():
            nonlocal at
            at += 4
            return struct.unpack_from(e + "I", wkb, at - 4)[0]
        if kind == 1:
            out.append((1, [pts(1)]))
        elif kind == 2:
            out.append((2, [pts(count())]))
        elif kind == 3:
            out.append((3, [pts(count())[:-1] for _ in range(count())]))
        else:
            for _ in range(count()):
                one()
    one()
    return out


def plain(r, box, eps=0.3):
    """A ring without the corners that stand on a straight wall (within eps metres)."""
    k = np.array([111_320 * np.cos(np.radians(r[0, 1])), 111_320])
    while len(r) > 3:
        m = r * k
        a, b = np.roll(m, 1, axis=0), np.roll(m, -1, axis=0)
        d = b - a
        off = np.abs(d[:, 0] * (m[:, 1] - a[:, 1]) - d[:, 1] * (m[:, 0] - a[:, 0])) / np.maximum(np.hypot(*d.T), 1e-9)
        i = int(np.argmin(off))
        if off[i] > eps:
            break
        r = np.delete(r, i, axis=0)
    return r


MASTS = {"communication_tower", "mobile_phone_tower", "power_tower", "power_pole", "utility_pole", "pylon", "catenary_mast", "water_tower", "watchtower", "bell_tower", "minaret",
         "silo", "observation", "cooling", "radar", "lighting", "chimney", "mast", "wind_turbine", "crane"}
WIDE = {"motorway": 22, "trunk": 18, "primary": 14, "secondary": 11, "tertiary": 9, "residential": 7}       # a deck's width (m), by its road


def build(name, box, out):
    from app import stands
    from app.stands import FLOOR_M
    left = {}

    def skip(why):
        left[why] = left.get(why, 0) + 1

    def height(r):
        h, f = r.get("height"), r.get("num_floors")
        return (float(h), "height") if h and 0 < h < 1000 else (f * FLOOR_M, "floors") if f and 0 < f < 250 else (None, None)
    buildings = []
    for r in rows("building", box, ["geometry", "height", "num_floors", "class", "is_underground", "min_height"]):
        if r.get("is_underground"):
            skip("under the ground")
            continue
        h, how = height(r)
        for kind, rings in shapes(r["geometry"]):
            rs = [p for p in (plain(q, box) for q in rings) if len(p) > 2]
            if kind != 3 or not rs:
                skip("no footprint")
                continue
            buildings.append({"rings": rs, "h": h, "how": how, "kind": "roof" if r.get("class") in ("roof", "carport") or r.get("min_height") else ""})
    masts, bridges, woods = [], [], []
    for r in rows("infra", box, ["geometry", "height", "class", "subtype"]):
        if r["class"] in MASTS:
            g = np.concatenate(shapes(r["geometry"])[0][1]).mean(axis=0)
            masts.append({"lon": g[0], "lat": g[1], "h": height(r)[0], "kind": r["class"]})
        elif r["class"] in ("power_line", "minor_line"):
            skip("a power line (only its towers are drawn)")
    for r in rows("segment", box, ["geometry", "class", "road_flags"]):
        line = shapes(r["geometry"])[0][1][0]
        for f in r.get("road_flags") or []:
            if "is_bridge" in (f["values"] or []):
                cut = along(line, *(f["between"] or (0, 1)))
                bridges.append({"rings": [deck(cut, WIDE.get(r["class"], 4))], "h": None, "kind": "deck"})
    for r in rows("land", box, ["geometry", "subtype"]):
        if r["subtype"] == "forest":
            for kind, rings in shapes(r["geometry"]):
                if kind == 3:
                    woods.append({"rings": [p for p in (plain(q, box, 3.0) for q in rings) if len(p) > 2], "h": None, "kind": "forest"})
    body = stands.encode(buildings, masts, woods, bridges, name=name, box=list(box), release=RELEASE,
                         credit="Buildings © OpenStreetMap contributors, Microsoft (ODbL), by Overture Maps")
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, name + stands.EXT)
    with open(path, "wb") as f:
        f.write(body)
    b = stands.encode(buildings, [], [], [])
    print(f"{path}: {len(body)} bytes; {len(buildings)} buildings ({sum(x['h'] is not None for x in buildings)} with a height or floors, {len(b) / len(buildings):.1f} bytes each), "
          f"{len(masts)} masts ({sum(x['h'] is not None for x in masts)} with a height), {len(woods)} woods, {len(bridges)} bridges. Left out: {left or 'nothing'}")


def along(line, a, b):
    """The part of a line between two fractions of its length."""
    k = np.array([np.cos(np.radians(line[0, 1])), 1.0])
    s = np.concatenate([[0], np.cumsum(np.hypot(*(np.diff(line, axis=0) * k).T))])
    w = np.unique(np.concatenate([[a * s[-1], b * s[-1]], s[(s > a * s[-1]) & (s < b * s[-1])]]))
    return np.column_stack([np.interp(w, s, line[:, 0]), np.interp(w, s, line[:, 1])])


def deck(line, wide):
    """A road's line as its deck: as wide as its road."""
    k = np.array([111_320 * np.cos(np.radians(line[0, 1])), 111_320])
    m = line * k
    d = np.gradient(m, axis=0)
    n = np.column_stack([-d[:, 1], d[:, 0]]) / np.maximum(np.hypot(*d.T), 1e-9)[:, None] * wide / 2
    return np.vstack([m + n, (m - n)[::-1]]) / k


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", help="the file's name")
    ap.add_argument("--bbox", help="south,west,north,east (degrees)")
    ap.add_argument("--count", metavar="BBOX", help="only count the buildings there and the share with a height, from the index alone")
    ap.add_argument("--out", default=os.path.join(ROOT, "backend", "app", "basemap_data", "stands"))
    a = ap.parse_args()
    if a.count:
        count(tuple(float(v) for v in a.count.split(",")))
    elif a.name and a.bbox:
        build(a.name, tuple(float(v) for v in a.bbox.split(",")), a.out)
    else:
        ap.error("--name and --bbox, or --count")


def count(box):
    import pyarrow.parquet as pq
    n = {"rows": 0, "height": 0, "num_floors": 0}
    gs = groups("building", box)
    for key, size, g, k, _in in gs:
        rg = pq.ParquetFile(Ranged(key, size)).metadata.row_group(g)
        n["rows"] += k
        for i in range(rg.num_columns):
            c = rg.column(i)
            if c.path_in_schema in n:
                n[c.path_in_schema] += k - c.statistics.null_count
    print(f"{n['rows']} buildings in the {len(gs)} row groups that touch the area ({sum(g[3] for g in gs if g[4])} in those wholly inside); "
          f"{n['height']} with a height, {n['num_floors']} with floors")


if __name__ == "__main__":
    main()
