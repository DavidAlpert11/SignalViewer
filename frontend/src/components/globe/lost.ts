/* Where a solution went on with no receiver (M4, 2027-01-01): the recording says when there was none (backend/svcore/reference.py lost_fixes), its own track
   shows where - a wide soft band in its colour, and how long by the longest of them. Not a gap and no fault: what every filter does then is drift. */
import type { TFn } from "../../i18n";
import { fmtNum, type Lang } from "../../i18n";
import { visualOrder } from "../../mapObjects";
import type { MapObject } from "../../store/model";
import { trackPoints } from "../../thin";
import { heightAt, type C, type Track3 } from "../globe3dParts";
import type { Drawn, GlobeParts } from "./view";

const WIDER = 11, POINTS = 1000;

/** Each stretch of a track's samples that lie in one of `spans`: [from, to] of its rows. */
export function rowsIn(t: ArrayLike<number>, spans: number[][]): [number, number][] {
  return spans.flatMap(([a, b]) => {
    let i = 0, j = t.length - 1;
    while (i < t.length && t[i] < a) i++;
    while (j >= 0 && t[j] > b) j--;
    return j > i ? [[i, j] as [number, number]] : [];
  });
}

export function drawLost(cz: C, S: GlobeParts, o: MapObject, tr: Track3, d: Drawn, spans: number[][] | undefined, width: number, t: TFn | null, lang: Lang) {
  if (!spans?.length || o.trail === false) return;
  d.lost = [];
  for (const [i, j] of rowsIn(tr.t, spans)) {
    const at = (k: number) => i + k, n = j - i + 1, col = <T extends ArrayLike<number>>(c: T) => Float64Array.from({ length: n }, (_, k) => c[at(k)]);
    const hs = Float64Array.from({ length: n }, (_, k) => heightAt(o, tr, at(k))), { keep } = trackPoints([col(tr.lat), col(tr.lon), hs], n, POINTS);
    if (keep.length < 2) continue;
    const pos = keep.map((k) => cz.Cartesian3.fromDegrees(tr.lon[at(k)], tr.lat[at(k)], hs[k]));
    d.lost.push({ t: keep.map((k) => tr.t[at(k)]), pos, line: S.lines!.add({ positions: pos, width: width + WIDER, material: cz.Material.fromType("Color", { color: cz.Color.fromCssColorString(o.color).withAlpha(0.32) }) }) });
  }
  if (!t) return;                                      // (a picture for others has no words)
  // (two solutions of one recording lost the same receiver: the words once)
  if ([...S.drawn.values()].some((q) => q.lostWord && Math.abs(q.lost![0].t[0] - d.lost![0]?.t[0]) < 1)) return;
  const long = [...d.lost].sort((a, b) => b.t[b.t.length - 1] - b.t[0] - (a.t[a.t.length - 1] - a.t[0]))[0];
  if (long) d.lostWord = S.labels!.add({ position: long.pos[long.pos.length >> 1], text: visualOrder(t("noGnss", { s: fmtNum(Math.round(long.t[long.t.length - 1] - long.t[0]), lang, 4) })), font: `600 11px ${getComputedStyle(document.body).fontFamily}`,
    fillColor: cz.Color.WHITE, showBackground: true, backgroundColor: cz.Color.fromCssColorString("#0b1118").withAlpha(0.72), backgroundPadding: new cz.Cartesian2(5, 3), pixelOffset: new cz.Cartesian2(0, 24),
    horizontalOrigin: cz.HorizontalOrigin.CENTER, verticalOrigin: cz.VerticalOrigin.CENTER, disableDepthTestDistance: Number.POSITIVE_INFINITY });
}

/** The part of them in the part of the track that is shown (moment.ts showTrack). */
export function showLost(d: Drawn, span: readonly [number, number] | null) {
  for (const q of d.lost ?? []) {
    const on = span ? q.pos.filter((_, k) => q.t[k] >= span[0] && q.t[k] <= span[1]) : q.pos;
    q.line.show = on.length > 1;
    if (on.length > 1) q.line.positions = on;
  }
  if (d.lostWord) d.lostWord.show = !span;
}
