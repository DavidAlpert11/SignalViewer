"""
The 2D icons of the map objects - the same vehicles as the 3D models, seen from above: their outlines, from
frontend/public/models/*.glb, written to frontend/src/components/mapIconPaths.ts. Run it after tools/make_models.py:

    python tools/make_map_icons.py

An icon is 16 - 30 pixels: what is thinner than such a pixel (a wing, an arm) is widened, and a rotor is its disc.
"""
import json
import os
import struct
import sys

import contourpy
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

HERE = os.path.dirname(os.path.abspath(__file__))
MODELS = os.path.join(HERE, "..", "frontend", "public", "models")
OUT = os.path.join(HERE, "..", "frontend", "src", "components", "mapIconPaths.ts")
N = 800                                                   # the drawing board, for a box of 112
# kind: the least width of a part, in the icon's units
KINDS = {"aircraft": 5.0, "uav": 7.5, "drone": 7.5, "missile": 10.0, "ship": 6.0, "vehicle": 6.0, "target": 6.0}
WIDER = {"missile": 1.45, "ship": 1.35}        # a needle is not seen at 16 pixels: drawn wider than it is


def triangles(path):
    """[(material, the node's name, triangles (n, 3, 3))] of one of our own .glb files"""
    b = open(path, "rb").read()
    n = struct.unpack("<I", b[12:16])[0]
    j, data = json.loads(b[20:20 + n]), b[28 + n:]

    def acc(i, kind, w):
        a = j["accessors"][i]
        return np.frombuffer(data, kind, a["count"] * w, j["bufferViews"][a["bufferView"]]["byteOffset"]).reshape(-1, w)
    out = []
    for node in j["nodes"]:
        x, y, z, w = node.get("rotation") or (0, 0, 0, 1)
        R = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)], [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                      [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        for p in j["meshes"][node["mesh"]]["primitives"]:
            v = acc(p["attributes"]["POSITION"], "<f4", 3) @ R.T + (node.get("translation") or [0, 0, 0])
            out.append((j["materials"][p["material"]]["name"], node["name"], v[acc(p["indices"], "<u2", 1).ravel()].reshape(-1, 3, 3)))
    return out


def outline(mask, tol):
    """The outlines of a filled drawing as an SVG path: straight runs, no point that is not needed."""
    soft = ndimage.gaussian_filter(mask.astype(float), 3.0)
    d = []
    for line in contourpy.contour_generator(z=np.pad(soft, 1)).lines(0.5):
        p = (line - 1 - N / 2) * 112 / N
        if 0.5 * abs(np.dot(p[:-1, 0], p[1:, 1]) - np.dot(p[1:, 0], p[:-1, 1])) < 6:
            continue
        keep = np.zeros(len(p), bool)
        keep[[0, len(p) // 2, -1]] = True
        todo = [(0, len(p) // 2), (len(p) // 2, len(p) - 1)]
        while todo:
            a, b = todo.pop()
            if b - a < 2:
                continue
            u = p[b] - p[a]
            q = p[a + 1:b] - p[a]
            far = np.abs(u[0] * q[:, 1] - u[1] * q[:, 0]) / (np.hypot(*u) or 1)
            k = int(far.argmax())
            if far[k] > tol:
                keep[a + 1 + k] = True
                todo += [(a, a + 1 + k), (a + 1 + k, b)]
        d.append("M" + " L".join("%g,%g" % tuple(np.round(q, 1) + 0.0) for q in p[keep][:-1]) + " Z")
    return " ".join(d)


def icon(kind):
    tris = triangles(os.path.join(MODELS, kind + ".glb"))
    allp = np.concatenate([t.reshape(-1, 3) for _m, _n, t in tris])
    lo, hi = allp.min(0), allp.max(0)
    mid = (lo + hi) / 2
    k = 96 / max(hi[0] - lo[0], hi[2] - lo[2]) * N / 112
    side = WIDER.get(kind, 1.0)
    at = lambda v: np.stack([(v[..., 2] - mid[2]) * k * side + N / 2, N / 2 - (v[..., 0] - mid[0]) * k], axis=-1)       # noqa: E731  nose up

    def drawn(which):
        im = Image.new("1", (N, N))
        d = ImageDraw.Draw(im)
        for m, node, t in tris:
            if which(m, node):
                for q in at(t):
                    d.polygon([tuple(p) for p in q], fill=1)
        return np.array(im)
    mask = drawn(lambda m, n: not n.startswith("rotor_"))
    r = KINDS[kind] / 2 * N / 112
    dist = lambda a: ndimage.distance_transform_edt(~a)       # noqa: E731
    thin = mask & ~(dist(ndimage.distance_transform_edt(mask) > r * .9) < r)          # what is narrower than a pixel of the icon
    mask = mask | (dist(thin) < r * .55)
    detail = ""
    if kind == "drone":
        yy, xx = np.mgrid[:N, :N]
        for n in range(1, 5):
            t = np.concatenate([v.reshape(-1, 3) for _m, node, v in tris if node == f"rotor_{n}"])
            c = at((t.min(0) + t.max(0)) / 2)
            mask |= np.hypot(xx - c[0], yy - c[1]) < k * .185
    elif kind == "vehicle":
        glass = drawn(lambda m, n: m in ("glass", "rubber") and n == "base")
        top = at(np.array([[0.2, 0, 0], [1.05, 0, 0], [-1.98, 0, 0], [-2.2, 0, 0]]))[:, 1]
        rows = np.arange(N)[:, None]
        detail = outline(glass & (((rows > top[1]) & (rows < top[0])) | ((rows > top[2]) & (rows < top[3]))), .5)
    elif kind == "ship":
        roof = np.array([[-9.5, -4.2], [-9.5, 4.2], [12.5, 4.2], [14, 2.5], [14, -2.5], [12.5, -4.2]])
        im = Image.new("1", (N, N))
        ImageDraw.Draw(im).polygon([tuple(q) for q in at(np.column_stack([roof[:, 0], 0 * roof[:, 0], roof[:, 1]]))], fill=1)
        detail = outline(np.array(im), .4)
    return outline(mask, .35), detail


def main():
    rows = []
    for kind in KINDS:
        body, detail = icon(kind)
        rows.append(f'  {kind}: {{\n    body: "{body}",\n' + (f'    detail: "{detail}",\n' if detail else "") + "  },\n")
        print(kind, len(body), len(detail))
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write('import type { ObjectKind } from "../store";\n\n/* Made by tools/make_map_icons.py from the 3D models (public/models), seen from above: do not edit by hand. */\n'
                "export const ICON_PATHS: Record<ObjectKind, { body: string; detail?: string }> = {\n" + "".join(rows) + "};\n")


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        sys.exit(0)
    main()
