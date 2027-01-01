/* A track never disappears without a word (M3, 2027-01-01): what the ground hides of it is drawn faint. Two cases, and they look it:
   - it does not fit the ground that is known (the server says where: heights_seen.under): dashed, in every view, whatever stands before it;
   - something only stands before it, or it is nearer to the ground than either is known to: a thin plain line, no words. */
import type { TrackHeights } from "../../api";
import type { Lang, TFn } from "../../i18n";
import { fmtDistance } from "../../mapObjects";
import type { MapObject } from "../../store";
import { hiddenMaterial, stepWords, type C } from "../globe3dParts";
import type { Drawn, GlobeParts } from "./view";

type Widget = import("cesium").CesiumWidget;
type Lines = import("cesium").PolylineCollection;

/** Before everything else of the scene: only the ground is there when they are drawn, so only it can hide (and not the vehicle, nor its own track). */
export function makeHidden(cz: C, w: Widget, S: GlobeParts) {
  for (const k of ["behind", "under"] as const) {
    const c = new cz.PolylineCollection(), at = cz as unknown as { RenderState: { fromCache: (s: object) => unknown } };
    // (the collection makes its own state once, and only if it has none)
    (c as unknown as { _opaqueRS: unknown })._opaqueRS = at.RenderState.fromCache({ depthMask: false, blending: cz.BlendingState.ALPHA_BLEND,
      depthTest: { enabled: true, func: k === "behind" ? cz.DepthFunction.GREATER : cz.DepthFunction.ALWAYS } });
    S[k] = w.scene.primitives.add(c, 0) as Lines;
  }
}

/** Is each of its points where the track does not fit the ground? */
export function underAt(idx: number[], t: ArrayLike<number>, u: TrackHeights["under"][string] | undefined): boolean[] {
  return idx.map((i) => !!u?.spans.some(([a, b]) => t[i] >= a && t[i] <= b));
}

/** The copies that show through: of each line of the track, as much of it as is drawn now (a playback hides what is still to come). */
export function copyBehind(cz: C, S: GlobeParts, of: Map<string, Drawn>, color: (d: Drawn, run: number) => import("cesium").Color, width: number): () => void {
  const pairs: [import("cesium").Polyline, import("cesium").Polyline][] = [];
  const copy = (line: import("cesium").Polyline | null | undefined, c: import("cesium").Color) => {
    if (line) pairs.push([line, S.behind!.add({ positions: line.positions, width: width + 1, material: hiddenMaterial(cz, c.withAlpha(0.45), Math.max(1.2, width * 0.6), false) })]);
  };
  for (const d of of.values()) {
    d.runs?.forEach((r, i) => { if (!r.under) { copy(r.line, color(d, i)); copy(r.faint, color(d, i)); } });
    copy(d.full, color(d, 0)); copy(d.part, color(d, 0));
  }
  return () => { for (const [line, c] of pairs) { if (c.show !== line.show) c.show = line.show; if (line.show && c.positions !== line.positions) c.positions = line.positions; } };
}

/** The one line that says it, of the track that is deepest under: how much, by how much at most, how coarse the ground is there. */
export function underSaid(objects: MapObject[], under: TrackHeights["under"], t: TFn, lang: Lang) {
  const all = objects.filter((o) => under[o.id]).sort((a, b) => under[b.id].by - under[a.id].by), o = all[0];
  if (!o) return null;
  const u = under[o.id], p = Math.round(u.share * 100);
  return { u, text: t("underSaid", { p: p < 1 ? "< 1" : String(p), name: o.name, by: fmtDistance(u.by, lang), d: stepWords(u.step, lang) }) + (all.length > 1 ? ` ${t("underMore", { n: String(all.length - 1) })}` : "") };
}
