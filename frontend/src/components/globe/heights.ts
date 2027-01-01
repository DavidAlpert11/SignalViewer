/* How the tracks stand over the ground (M1, 2026-12-31: a flight of 40 m looked painted on it in the first picture): is each off the ground,
   the reference's highest point with its height over the ground there, and - from above, where heights cannot be seen - which of two tracks
   that cross is the higher. The answers are the server's (backend/app/heights_seen.py), the report's 3D view reads the same. */
import { useEffect, useMemo, useRef, useState } from "react";
import { api, type TrackHeights } from "../../api";
import { translate, type Lang } from "../../i18n";
import { fmtDistance, visualOrder } from "../../mapObjects";
import { shownKind } from "../../movingParts";
import { useApp, type MapObject } from "../../store";
import { isCoarse } from "../globe3dParts";
import { keepUnder } from "./hidden";
import type { GlobeView } from "./view";

const NONE: TrackHeights = { aloft: {}, under: {}, peak: null, crossings: [], left: 0 };

export function useHeights({ plot, objects, tracks }: Pick<GlobeView, "plot" | "objects" | "tracks">, refId: string | null | undefined): TrackHeights {
  const runs = useApp((s) => s.runs), streaming = useApp((s) => s.streaming), [got, setGot] = useState({ r: NONE, of: "" });
  const ask = objects.filter((o) => tracks[o.id] && o.alt).map((o) => ({ id: o.id, lat: o.lat, lon: o.lon, alt: o.alt!, altRef: o.altRef ?? null, kind: shownKind(o, runs), cls: o.cls ?? null, aim: o.aim ?? null }));
  const plain = plot.ground === "grid", paper = plain && !plot.relief, key = JSON.stringify([ask, refId, plain, paper]), any = ask.some((o) => !o.aim), of = JSON.stringify([ask, plain, paper]);
  // (a press on a view hands the same tracks over again in a new holder: it is the data that asks)
  const was = useRef<{ of: ArrayLike<number>[]; n: number }>({ of: [], n: 0 }), now = ask.map((o) => tracks[o.id].t);
  if (now.length !== was.current.of.length || now.some((t, i) => t !== was.current.of[i])) was.current = { of: now, n: was.current.n + 1 };
  const data = was.current.n;
  useEffect(() => {
    if (!any) { setGot({ r: NONE, of }); return; }
    let alive = true;
    const go = () => void api.trackHeights({ objects: ask, reference: refId ?? null, plain, paper }).then((r) => { if (alive) setGot((was) => ({ r: { ...r, under: keepUnder(was.r.under, r.under, streaming && was.of === of) }, of })); }).catch(() => {});      // (none: the map as it was)
    const later = window.setTimeout(go, streaming ? 1500 : 0);          // (a recording that comes in: when it rests, not with every sample)
    return () => { alive = false; window.clearTimeout(later); };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, data, streaming]);                                           // (and once more when it has ended)
  // what was said of other heights is not said of these, while the answer waits for a recording that comes in
  return useMemo(() => (streaming && got.of !== of ? { ...got.r, under: NONE.under } : got.r), [got, of, streaming]);
}

/** The curtain where nobody chose: from the side for all that may fly, and in the free view of a vehicle that was off the ground. From straight
 *  above it is seen end on, and with the camera on the object it is beside the point. */
export function curtainByItself(kind: string, aloft: boolean, seen: "angle" | "above" | "side", onObject: boolean): boolean {
  if (kind === "vehicle" || kind === "ship") return false;
  return seen === "side" || (seen === "angle" && !onObject && aloft);
}

/** What is written at the highest point. */
export function peakText(p: NonNullable<TrackHeights["peak"]>, plain: boolean, lang: Lang): string {
  const h = fmtDistance(p.over, lang);
  return translate(lang, plain ? "peakPlain" : "peakOver", { h: isCoarse(p.step) ? `≈ ${h}` : h });
}

/** What is written where two cross, as it is drawn: the upper one over the lower, each with its height; `more`: how many crossings have no words of
 *  their own. In Hebrew the name is on the right, whatever its letters (the labels of the scene know no direction: visualOrder). */
export function crossText(c: TrackHeights["crossings"][number], nameOf: (id: string) => string, plain: boolean, more: number, lang: Lang): string {
  const ground = c.of.every((q) => q.over !== null && q.over >= 0)      /* (one under the ground known here: above the sea, both) */, near = isCoarse(c.step) ? "≈ " : "";
  const over = translate(lang, plain ? "hOverPlain" : ground ? "hOver_agl" : "hOver_msl");
  const lines = c.of.map((q, i) => {
    const name = visualOrder(nameOf(q.id)), h = visualOrder(`${near}${fmtDistance(ground ? q.over! : q.h, lang)}${i ? ` ${over}` : ""}`);
    return lang === "he" ? `${h} · ${name}` : `${name} · ${h}`;
  });
  if (more) lines.push(visualOrder(translate(lang, "crossMore", { n: String(more) })));
  return lines.join("\n");
}

/** Draws the words. Kept off the names and what became of the points (names.ts). They are for the track seen whole: none with the camera on an object,
 *  where one may stand on the vehicle itself. */
export function useHeightWords({ cz, widgetRef, scene3, plot, objects, clean }: GlobeView, heights: TrackHeights, above: boolean) {
  const lang = useApp((s) => s.lang), units = useApp((s) => s.mapPrefs.units), names = objects.map((o) => `${o.id}:${o.name}:${o.color}`).join("|"), plain = plot.ground === "grid", on = !clean && !plot.followObject;
  useEffect(() => {
    const w = widgetRef.current, S = scene3.current;
    if (!cz || !w || !on || !(heights.peak || heights.crossings.length)) return;
    const labels = w.scene.primitives.add(new cz.LabelCollection()) as import("cesium").LabelCollection, dots = w.scene.primitives.add(new cz.PointPrimitiveCollection()) as import("cesium").PointPrimitiveCollection;
    const font = `600 12px ${getComputedStyle(document.body).fontFamily}`, by = (id: string): MapObject | undefined => objects.find((o) => o.id === id);
    const write = (lat: number, lon: number, h: number, text: string, color: string) => {
      const position = cz.Cartesian3.fromDegrees(lon, lat, h);
      dots.add({ position, pixelSize: 7, color: cz.Color.WHITE, outlineColor: cz.Color.fromCssColorString(color), outlineWidth: 2.5, disableDepthTestDistance: Number.POSITIVE_INFINITY });
      return labels.add({ position, text, font, fillColor: cz.Color.WHITE, showBackground: true, backgroundColor: cz.Color.fromCssColorString("#0b1118").withAlpha(0.72), backgroundPadding: new cz.Cartesian2(6, 4),
        pixelOffset: new cz.Cartesian2(0, -24), horizontalOrigin: cz.HorizontalOrigin.CENTER, verticalOrigin: cz.VerticalOrigin.CENTER, disableDepthTestDistance: Number.POSITIVE_INFINITY });
    };
    const p = heights.peak, o = p && by(p.id), out: import("cesium").Label[] = [];
    if (p && o) out.push(write(p.lat, p.lon, p.h, visualOrder(peakText(p, plain, lang)), o.color));
    if (above) heights.crossings.forEach((c, i) => {
      if (c.of.every((q) => by(q.id))) out.push(write(c.lat, c.lon, c.of[0].h, crossText(c, (id) => by(id)!.name, plain, i === heights.crossings.length - 1 ? heights.left : 0, lang), by(c.of[0].id)!.color));
    });
    S.heights = out;
    w.scene.requestRender();
    return () => { S.heights = []; if (!w.isDestroyed()) { w.scene.primitives.remove(labels); w.scene.primitives.remove(dots); w.scene.requestRender(); } };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, heights, names, on, above, plain, lang, units]);
}

/** Its height as it was recorded, and above what: the plot's number, not the sea's in its place. Two are side by side above one thing: the
 *  same start, or else the sea. */
export type Ref = NonNullable<MapObject["altRef"]>;
export interface Said { v: number; ref: Ref }
export function saidHeights(...of: { alt: number; rec: number | null; ref: Ref }[]): Said[] {
  const zero = (s: (typeof of)[number]) => s.alt - (s.rec ?? NaN);
  const one = of.every((s) => s.rec !== null && s.ref === of[0].ref && (of.length < 2 || s.ref === "msl" || (s.ref === "home" && Math.abs(zero(s) - zero(of[0])) < 0.5)));
  return of.map((s) => (one ? { v: s.rec!, ref: s.ref } : { v: s.alt, ref: "msl" }));
}
