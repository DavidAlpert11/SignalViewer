/* The sky behind the map (owner, 2026-12-25: "the map must look as realistic as possible"): with no graphics card Cesium's
   atmosphere is too slow, so the canvas is see-through where there is no ground and a gradient lies under it, moved with the
   horizon - it costs nothing. With a card the atmosphere itself is drawn. */
import { drawn } from "./i18n/drawn";

type Camera = import("cesium").Camera;

/** Where the horizon is, in pixels from the top of a view `h` pixels high (it may be outside it): the ground curves away, so from high
 *  up it is lower than straight ahead. */
export function horizonY(pitch: number, height: number, fovy: number, h: number): number {
  const dip = Math.acos(6378137 / (6378137 + Math.max(0, height))), a = pitch + dip;      // how far the view's middle looks above it
  if (a <= -1.5) return -1e5;
  return h / 2 + (Math.tan(Math.min(1.5, a)) * h) / 2 / Math.tan(fovy / 2);
}

export function horizonOf(c: Camera, h: number): number {
  return horizonY(c.pitch, c.positionCartographic?.height ?? 0, (c.frustum as import("cesium").PerspectiveFrustum).fovy ?? 0.7, h);
}

/** The sky's colours from the horizon up, light and dark theme: a day's haze to a clear blue, and a night's. */
export const SKY = { light: ["#dfe8ee", "#b9d0e2", "#86aed3", "#5b8cc0"], dark: ["#2b3644", "#1d2735", "#131b27", "#0c121b"] } as const;

/** The picture of the view saved as a file has its sky too: the gradient under the canvas's own pixels; `note`: what must be said on it. */
/** What is said on a picture in as many rows as it needs: broken between its sentences, and between words where one is wider than the picture. */
export function rowsOf(text: string, wide: (x: string) => number, room: number): string[] {
  const rows: string[] = [];
  for (const [join, parts] of text.split(" · ").map((x) => [" · ", wide(x) > room ? x.split(" ") : [x]] as const)) parts.forEach((p, i) => {
    const last = rows[rows.length - 1], more = last === undefined ? p : `${last}${i ? " " : join}${p}`;
    if (last !== undefined && wide(more) <= room) rows[rows.length - 1] = more; else rows.push(p);
  });
  return rows;
}

export function withSky(canvas: HTMLCanvasElement, y: number, dark: boolean, note = ""): HTMLCanvasElement {
  const c = Object.assign(document.createElement("canvas"), { width: canvas.width, height: canvas.height }), g = c.getContext("2d")!;
  const k = canvas.height / Math.max(1, canvas.clientHeight), s = SKY[dark ? "dark" : "light"], at = y * k, tall = 420 * k;
  const f = g.createLinearGradient(0, at, 0, at - tall);
  s.forEach((col, i) => f.addColorStop([0, 0.18, 0.55, 1][i], col));
  g.fillStyle = f; g.fillRect(0, 0, c.width, c.height);
  g.drawImage(canvas, 0, 0);
  if (note) {
    const px = 12 * k, pad = 4 * k, tallRow = 1.5 * px;
    g.font = `${px}px system-ui, sans-serif`; g.textAlign = "center"; g.textBaseline = "middle"; g.direction = /[\u0590-\u05ff]/.test(note) ? "rtl" : "ltr";
    const rows = rowsOf(note, (x) => g.measureText(drawn(x)).width, c.width - 4 * pad), wide = Math.max(...rows.map((r) => g.measureText(drawn(r)).width)) + 2 * pad, mid = c.width / 2, top = c.height - 0.4 * px - rows.length * tallRow;
    g.fillStyle = dark ? "#0c121bcc" : "#ffffffcc"; g.fillRect(mid - wide / 2, top, wide, rows.length * tallRow);
    g.fillStyle = dark ? "#ffffff" : "#1f2a36"; rows.forEach((r, i) => g.fillText(drawn(r), mid, top + (i + 0.5) * tallRow));
  }
  return c;
}
