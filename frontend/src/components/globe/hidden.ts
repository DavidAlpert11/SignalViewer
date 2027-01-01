/* A track never disappears without a word (M3, 2027-01-01): what the ground hides of it is drawn faint. Two cases, and they look it:
   - it does not fit the ground that is known (the server says where: heights_seen.under): dashed, in every view, whatever stands before it;
   - something only stands before it, or it is nearer to the ground than either is known to: a thin plain line, no words.
   Each is a copy of the track's own line, and follows it: a playback, a trail and the rest drawn faint cut the copy too. */
import type { TrackHeights } from "../../api";
import type { Lang, TFn } from "../../i18n";
import { fmtDistance } from "../../mapObjects";
import type { MapObject } from "../../store/model";
import { hiddenMaterial, stepWords, type C } from "../globe3dParts";
import type { Drawn, GlobeParts } from "./view";

type Widget = import("cesium").CesiumWidget;
type Lines = import("cesium").PolylineCollection;
type Line = import("cesium").Polyline;
type Cart = import("cesium").Cartesian3;
type Under = TrackHeights["under"];

const PLAIN = 0.45, DASHED = 0.8, REST = 0.3;       // (the rest of a track behind a trail is fainter still)
const FAR = 50_000;                                  // m: a track larger than this may go beyond the horizon

/** Lines drawn where something stands before them (`behind`), or whatever does: Cesium's line collection has no word for it, but it makes its
 *  render state only when it has none. null where a later Cesium has no such field (hidden.test.ts fails then): the map is as it was before. */
export function throughLines(cz: C, behind: boolean): Lines | null {
  const c = new cz.PolylineCollection(), own = c as unknown as { _opaqueRS?: unknown }, { RenderState } = cz as unknown as { RenderState?: { fromCache?: (s: object) => unknown } };
  if (!("_opaqueRS" in own) || !RenderState?.fromCache) { c.destroy(); return null; }
  const ours = RenderState.fromCache({ depthMask: false, blending: cz.BlendingState.ALPHA_BLEND, depthTest: { enabled: true, func: behind ? cz.DepthFunction.GREATER : cz.DepthFunction.ALWAYS } });
  own._opaqueRS = ours;
  if (own._opaqueRS !== ours) { c.destroy(); return null; }
  return c;
}

/** Before everything else of the scene but its houses (scenery.ts keeps them first): only they and the ground are there when these are drawn, so
 *  only they can hide, and not the vehicle nor the track itself. */
export function makeHidden(cz: C, w: Widget, S: GlobeParts) {
  for (const c of [S.behind, S.dashes]) if (c) w.scene.primitives.remove(c);
  S.under?.destroy();
  S.behind = S.dashes = S.under = null;
  const behind = throughLines(cz, true), dashes = throughLines(cz, false);
  if (!behind || !dashes) return;
  let at = 0;
  while (w.scene.primitives.get(at) instanceof cz.Model) at++;
  S.behind = w.scene.primitives.add(behind, at) as Lines;
  S.dashes = w.scene.primitives.add(dashes, at) as Lines;
  S.under = new cz.PolylineCollection();             // (never drawn: the stretches themselves, moment.ts cuts them by the time)
}

/** Is each of its points where the track does not fit the ground? */
export function underAt(idx: number[], t: ArrayLike<number>, u: Under[string] | undefined): boolean[] {
  return idx.map((i) => !!u?.spans.some(([a, b]) => t[i] >= a && t[i] <= b));
}

/** While a recording comes in, a stretch that was said stays said: with every answer the way is longer and what is asked of a depth is a little
 *  more, and a dash came and went. At rest the answer is the answer. */
export function keepUnder(was: Under, now: Under, streaming: boolean): Under {
  if (!streaming) return JSON.stringify(was) === JSON.stringify(now) ? was : now;
  const out: Under = { ...was };
  for (const [id, u] of Object.entries(now)) {
    const all = [...(was[id]?.spans ?? []), ...u.spans].sort((a, b) => a[0] - b[0]), spans: number[][] = [];
    for (const [a, b] of all) { const end = spans[spans.length - 1]; if (end && a <= end[1]) end[1] = Math.max(end[1], b); else spans.push([a, b]); }
    out[id] = { ...u, spans };
  }
  return JSON.stringify(was) === JSON.stringify(out) ? was : out;
}

type Xyz = { x: number; y: number; z: number };
const EQUATOR = 6_378_137 - 500, POLE = 6_356_752 - 500;      // m: the Earth, less than its lowest ground (430 m under the sea)
/** Is a point (m from the Earth's middle) before the horizon as it is seen from `eye`? */
export function onThisSide(eye: Xyz, p: Xyz): boolean {
  const ex = eye.x / EQUATOR, ey = eye.y / EQUATOR, ez = eye.z / POLE, dx = p.x / EQUATOR - ex, dy = p.y / EQUATOR - ey, dz = p.z / POLE - ez;
  const high = ex * ex + ey * ey + ez * ez - 1, down = -(dx * ex + dy * ey + dz * ez);      // (the Earth is a ball of 1 here)
  return !(down > high && down * down > high * (dx * dx + dy * dy + dz * dz));
}

/** The longest stretch of its points that are on this side of the horizon: [from, to). Through the Earth nothing is seen. */
export function seenStretch(n: number, seen: (i: number) => boolean): [number, number] {
  let best: [number, number] = [0, 0], a = -1;
  for (let i = 0; i <= n; i++) {
    const on = i < n && seen(i);
    if (on && a < 0) a = i;
    if (!on && a >= 0) { if (i - a > best[1] - best[0]) best = [a, i]; a = -1; }
  }
  return best;
}

interface Copy { of: Line; line: Line; /** the whole track's line while a part of it is shown over it */ rest: Line | null; long: boolean; was: Cart[] | null; from: Cart | null }

/** The copies of every line of these tracks; what it gives back is called before each picture. */
export function copyHidden(cz: C, w: Widget, S: GlobeParts, color: (d: Drawn, run: number) => string, width: number): () => void {
  const { behind, dashes } = S, copies: Copy[] = [], mats = new Map<string, import("cesium").Material>();
  if (!behind || !dashes) return () => {};
  const look = (css: string, alpha: number, low: boolean) => {
    const k = `${css} ${alpha} ${low}`;
    let m = mats.get(k);
    if (!m) mats.set(k, m = hiddenMaterial(cz, cz.Color.fromCssColorString(css).withAlpha(alpha), low ? width : Math.max(1.2, width * 0.6), low));
    return m;
  };
  const copy = (of: Line | null | undefined, css: string, low: boolean, faint: boolean, rest: Line | null = null) => {
    if (!of) return;
    const line = (low ? dashes : behind).add({ positions: of.positions, width: width + 1, show: of.show, material: look(css, faint ? REST : low ? DASHED : PLAIN, low) });
    copies.push({ of, line, rest, long: cz.BoundingSphere.fromPoints(of.positions).radius > FAR, was: of.positions, from: null });
  };
  for (const d of S.drawn.values()) {
    d.runs?.forEach((r, i) => { copy(r.line, color(d, i), r.under, false); copy(r.faint, color(d, i), r.under, true); });
    copy(d.full, color(d, 0), false, false, d.part); copy(d.part, color(d, 0), false, false);
  }
  return () => {
    const eye = w.camera.positionWC, high = Math.max(100, w.camera.positionCartographic.height);
    for (const c of copies) {
      if (c.line.show !== c.of.show) c.line.show = c.of.show;
      if (!c.of.show) continue;
      if (c.rest) { const a = c.rest.show ? REST : PLAIN; if (c.line.material.uniforms.color.alpha !== a) c.line.material = look(cz.Color.clone(c.line.material.uniforms.color).withAlpha(1).toCssColorString(), a, false); }
      const now = c.of.positions, moved = c.long && (!c.from || cz.Cartesian3.distance(c.from, eye) > high * 0.02);
      if (now === c.was && !moved) continue;
      c.was = now;
      if (!c.long) { c.line.positions = now; continue; }
      c.from = cz.Cartesian3.clone(eye);
      const [a, b] = seenStretch(now.length, (i) => onThisSide(eye, now[i]));
      c.line.positions = now.slice(a, b);
    }
  };
}

/** The one line that says it, of the track that is deepest under: how much of it, how coarse the ground is there, by how much at most. */
export function underSaid(objects: MapObject[], under: Under, t: TFn, lang: Lang) {
  const all = objects.filter((o) => under[o.id]).sort((a, b) => under[b.id].by - under[a.id].by), o = all[0];
  if (!o) return null;
  const u = under[o.id], p = Math.round(u.share * 100);
  return { u, text: t("underSaid", { p: p < 1 ? "< 1" : String(p), name: o.name, by: fmtDistance(u.by, lang), d: stepWords(u.step, lang) }) + (all.length > 1 ? ` ${t("underMore", { n: String(all.length - 1) })}` : "") };
}
