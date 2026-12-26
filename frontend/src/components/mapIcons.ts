import type { ObjectKind } from "../store";
import { ICON_PATHS } from "./mapIconPaths";

/* Top-view silhouettes of the objects (the chips, the dialogs), in a 100 x 100 box around (0, 0) with the nose pointing up. The
   outlines are the 3D models' own (mapIconPaths.ts, made by tools/make_map_icons.py). */

export const OBJECT_KINDS: ObjectKind[] = ["aircraft", "uav", "drone", "missile", "ship", "vehicle", "target"];

/** A small preview of an icon (for buttons): an SVG data URL. */
export function iconSvg(kind: ObjectKind, color: string): string {
  const { body, detail } = ICON_PATHS[kind];
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="-56 -56 112 112"><path d="${body}" fill="${color}" stroke="#000" stroke-opacity=".45" stroke-width="4" stroke-linejoin="round"/>${detail ? `<path d="${detail}" fill="#000" fill-opacity=".35"/>` : ""}</svg>`;
  return "data:image/svg+xml;utf8," + encodeURIComponent(svg);
}
