"""
The 2D icons of the map objects - the same vehicles as the 3D models, seen from above: their outlines, from
frontend/public/models/*.glb, written to frontend/src/components/mapIconPaths.ts. Run it after tools/make_models.py:

    python tools/make_map_icons.py

A chip's icon is 16 pixels: what is thinner than such a pixel (a wing, an arm) is widened, a rotor is a ring, a target its rings.
Where there is room (the window that chooses the kind) the picture is the 3D model itself, lit, in the object's colour:
frontend/src/components/mapPics.ts, two small pictures a kind - all but the accent, and how much of the colour each pixel takes.
"""
import base64
import io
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
OUT_PICS = os.path.join(HERE, "..", "frontend", "src", "components", "mapPics.ts")
PIC = 96                                                  # pixels: shown at 44, sharp on a screen of two pixels a point
# from where each is seen best: round it from the nose, and above it (degrees)
SEEN = {"aircraft": (-55, 42), "uav": (-52, 46), "drone": (-58, 44), "missile": (-60, 30), "ship": (-55, 30), "vehicle": (-50, 28), "target": (-50, 20)}
N = 800                                                   # the drawing board, for a box of 112
# kind: the least width of a part, in the icon's units
KINDS = {"aircraft": 5.0, "uav": 7.5, "drone": 7.5, "missile": 10.0, "ship": 6.0, "vehicle": 6.0, "target": 6.0}
WIDER = {"missile": 1.45, "ship": 1.35}        # a needle is not seen at 16 pixels: drawn wider than it is


def triangles(path, colours=False):
    """[(material, the node's name, triangles (n, 3, 3))] of one of our own .glb files; `colours`: and the material's own colour"""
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
            m = j["materials"][p["material"]]
            out.append((m["name"], node["name"], v[acc(p["indices"], "<u2", 1).ravel()].reshape(-1, 3, 3),
                        *([m.get("pbrMetallicRoughness", {}).get("baseColorFactor", [1, 1, 1, 1])] if colours else [])))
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
            far = np.hypot(xx - c[0], yy - c[1]) / k
            mask = mask & ~((far < .185) & (far > .055)) | (far < .19) & (far > .125)      # the ring its blades draw, the hub in it (a full disc hid the arms)
        arms = drawn(lambda m, n: not n.startswith("rotor_"))
        mask |= dist(arms) < r * .2
    elif kind == "target":
        yy, xx = np.mgrid[:N, :N]
        far = np.hypot(xx - N / 2, yy - N / 2) * 112 / N
        mask = (far < 48) & (far > 34) | (far < 20)              # what is aimed at: rings (from above the model is a ball on a stick)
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


def picture(kind, accent, size=PIC, ss=4):
    """The model as it is seen from SEEN, lit from above, with the accent parts in `accent` (0 - 1): (size, size, 4), 0 - 1."""
    a, e = np.radians(SEEN[kind])
    f = np.array([np.cos(e) * np.cos(a), np.sin(e), np.cos(e) * np.sin(a)])              # to the eye; x forward, y up, z to the right
    right = np.cross([0, 1, 0], f)
    right /= np.linalg.norm(right)
    up = np.cross(f, right)
    tris = triangles(os.path.join(MODELS, kind + ".glb"), True)
    flat = np.concatenate([t.reshape(-1, 3) for _m, _n, t, _c in tris])
    seen = np.c_[flat @ right, flat @ up]
    lo, hi, big = seen.min(0), seen.max(0), size * ss
    k, mid = big * .92 / max(hi - lo), (lo + hi) / 2
    light = np.array([.35, .85, .4]) / np.linalg.norm([.35, .85, .4])
    half = (light + f) / np.linalg.norm(light + f)
    depth, out = np.full((big, big), -np.inf), np.zeros((big, big, 4))
    for m, _n, ts, colour in tris:
        c = np.array(colour[:3])
        c = np.full(3, accent) if m == "accent" else np.where(c <= .0031308, 12.92 * c, 1.055 * c ** (1 / 2.4) - .055)
        for t in ts:
            n = np.cross(t[1] - t[0], t[2] - t[0])
            size_n = np.linalg.norm(n)
            x, y, z = (t @ right - mid[0]) * k + big / 2, big / 2 - (t @ up - mid[1]) * k, t @ f
            d = (y[1] - y[2]) * (x[0] - x[2]) + (x[2] - x[1]) * (y[0] - y[2])
            if size_n == 0 or abs(d) < 1e-9:
                continue
            n = n / size_n * (1 if n @ f >= 0 else -1)
            x0, x1, y0, y1 = max(0, int(x.min())), min(big - 1, int(x.max()) + 1), max(0, int(y.min())), min(big - 1, int(y.max()) + 1)
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
            w0 = ((y[1] - y[2]) * (gx - x[2]) + (x[2] - x[1]) * (gy - y[2])) / d
            w1 = ((y[2] - y[0]) * (gx - x[2]) + (x[0] - x[2]) * (gy - y[2])) / d
            zz = w0 * z[0] + w1 * z[1] + (1 - w0 - w1) * z[2]
            here = (w0 >= -1e-6) & (w1 >= -1e-6) & (w0 + w1 <= 1 + 1e-6) & (zz > depth[y0:y1 + 1, x0:x1 + 1])
            depth[y0:y1 + 1, x0:x1 + 1][here] = zz[here]
            lit = c * (.42 + .62 * max(0, n @ light) + .12 * max(0, -n @ right)) + .25 * max(0, n @ half) ** 40
            out[y0:y1 + 1, x0:x1 + 1][here] = [*np.clip(lit, 0, 1), 1]
    out[..., :3] *= out[..., 3:]
    small = out.reshape(size, ss, size, ss, 4).mean((1, 3))
    return np.concatenate([small[..., :3] / np.maximum(small[..., 3:], 1e-6), small[..., 3:]], -1)


def pictures(kind):
    """(all but the accent, how much of the object's colour each pixel takes) as base64 .webp. A thin grey edge round it: dark blades on a dark
    page and white wings on a white one are still seen."""
    dark, light = picture(kind, 0.0), picture(kind, 1.0)
    takes = np.clip((light[..., :3] - dark[..., :3]).mean(-1), 0, 1) * dark[..., 3]
    a = dark[..., 3]
    edge = np.clip(ndimage.gaussian_filter(ndimage.grey_dilation(a, footprint=np.hypot(*np.mgrid[-2:3, -2:3]) < 2.3), .6), 0, 1) * .6
    whole = a + edge * (1 - a)
    rgb = (dark[..., :3] * a[..., None] + np.array([.5, .54, .58]) * (edge * (1 - a))[..., None]) / np.maximum(whole, 1e-6)[..., None]

    def packed(x, q):
        b = io.BytesIO()
        Image.fromarray((np.clip(x, 0, 1) * 255 + .5).astype(np.uint8)).save(b, "WEBP", quality=q, method=6)
        return base64.b64encode(b.getvalue()).decode()
    return packed(np.dstack([rgb, whole]), 82), packed(takes, 75)


def main():
    rows = []
    for kind in KINDS:
        body, detail = icon(kind)
        rows.append(f'  {kind}: {{\n    body: "{body}",\n' + (f'    detail: "{detail}",\n' if detail else "") + "  },\n")
        print(kind, len(body), len(detail))
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write('import type { ObjectKind } from "../store";\n\n/* Made by tools/make_map_icons.py from the 3D models (public/models), seen from above: do not edit by hand. */\n'
                "export const ICON_PATHS: Record<ObjectKind, { body: string; detail?: string }> = {\n" + "".join(rows) + "};\n")
    with open(OUT_PICS, "w", encoding="utf-8", newline="\n") as f:
        f.write('''import type { ObjectKind } from "../store";

/* Made by tools/make_map_icons.py from the 3D models (public/models): do not edit by hand. Each kind as its model is seen: [all but the
   accent parts, how much of the object's colour each pixel takes]. Beside the dialog that shows them, not in the first page's code. */
const PICS: Record<ObjectKind, [string, string]> = {
''' + "".join('  %s: ["%s",\n    "%s"],\n' % (k, *pictures(k)) for k in KINDS) + '''};

/** The kind's 3D model in this colour, as a picture (an SVG data URL). */
export function kindPicture(kind: ObjectKind, color: string): string {
  const [base, takes] = PICS[kind], all = `width="96" height="96"`, webp = "data:image/webp;base64,";
  return "data:image/svg+xml;utf8," + encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96"><mask id="m"><image href="${webp}${takes}" ${all}/></mask>`
    + `<image href="${webp}${base}" ${all}/><rect ${all} fill="${color}" mask="url(#m)"/></svg>`);
}
''')


if __name__ == "__main__":
    if {"-h", "--help"} & set(sys.argv[1:]):
        print(__doc__)
        sys.exit(0)
    main()
