import type { ObjectKind } from "../store";
import { ICON_PATHS } from "./mapIconPaths";

/* Top-view silhouettes of the objects drawn on the map, in a 100 x 100 box around (0, 0) with the
   nose pointing up (north): rotating by the heading points them where they go. Vector paths, so they
   stay sharp at any size and need no image files (the app works offline). The outlines are the 3D models' own
   (mapIconPaths.ts, made by tools/make_map_icons.py). */

const P = (d: string) => new Path2D(d);
export const OBJECT_KINDS: ObjectKind[] = ["aircraft", "uav", "drone", "missile", "ship", "vehicle"];

const SHAPES = Object.fromEntries(OBJECT_KINDS.map((k) => [k, { body: P(ICON_PATHS[k].body), detail: ICON_PATHS[k].detail ? P(ICON_PATHS[k].detail!) : undefined }])) as
  Record<ObjectKind, { body: Path2D; detail?: Path2D }>;

/** Draw an object at (x, y) pointing `headingDeg` (0 = north, clockwise), `size` px across.
 *  outline (N5): its attitude is derived (from motion, or borrowed) - drawn as an outline, not filled. */
export function drawObjectIcon(ctx: CanvasRenderingContext2D, kind: ObjectKind, x: number, y: number,
  headingDeg: number | null, size: number, color: string, dark: boolean, outline = false) {
  const sh = SHAPES[kind] ?? SHAPES.aircraft;
  ctx.save();
  ctx.translate(x, y);
  if (headingDeg !== null && Number.isFinite(headingDeg)) ctx.rotate((headingDeg * Math.PI) / 180);
  ctx.scale(size / 100, size / 100);
  ctx.lineJoin = "round";
  ctx.lineWidth = 9;
  ctx.strokeStyle = dark ? "rgba(10,14,20,.9)" : "rgba(255,255,255,.95)";
  ctx.stroke(sh.body);                                     // outline: readable on terrain and water
  if (outline) {
    ctx.fillStyle = dark ? "rgba(10,14,20,.55)" : "rgba(255,255,255,.6)";
    ctx.fill(sh.body, "nonzero");
    ctx.lineWidth = 6; ctx.strokeStyle = color; ctx.stroke(sh.body);
    ctx.restore();
    return;
  }
  ctx.fillStyle = color;
  ctx.fill(sh.body, "nonzero");
  if (sh.detail) { ctx.fillStyle = dark ? "rgba(255,255,255,.75)" : "rgba(0,0,0,.35)"; ctx.fill(sh.detail); }
  ctx.lineWidth = 2.5;
  ctx.strokeStyle = dark ? "rgba(0,0,0,.55)" : "rgba(0,0,0,.45)";
  ctx.stroke(sh.body);
  ctx.restore();
}

/** A small preview of an icon (for buttons): an SVG data URL. */
export function iconSvg(kind: ObjectKind, color: string): string {
  const { body, detail } = ICON_PATHS[kind];
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="-56 -56 112 112"><path d="${body}" fill="${color}" stroke="#000" stroke-opacity=".45" stroke-width="4" stroke-linejoin="round"/>${detail ? `<path d="${detail}" fill="#000" fill-opacity=".35"/>` : ""}</svg>`;
  return "data:image/svg+xml;utf8," + encodeURIComponent(svg);
}
