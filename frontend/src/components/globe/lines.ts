/* The objects' tracks (precomputed positions, two lines: whole / the part shown), their marks and names: once per data */
import { useEffect } from "react";
import { AIM_MARK, colorRuns, visualOrder, type TrackColors } from "../../mapObjects";
import type { TrackHeights } from "../../api";
import { useT } from "../../i18n";
import { useApp, type MapObject } from "../../store";
import { trackPoints } from "../../thin";
import { copyHidden, underAt } from "./hidden";
import { drawLost } from "./lost";
import { HALO, heightAt, passHeights, terrainAt, trackMaterial, TRACK_POINTS, type C, type Track3 } from "../globe3dParts";
import type { Drawn, GlobeParts, GlobeView } from "./view";

type Widget = import("cesium").CesiumWidget;
type Cart = import("cesium").Cartesian3;
type Color = import("cesium").Color;
interface One { o: MapObject; tr: Track3; d: Drawn; col: Color; cols: TrackColors | undefined; /** the track's width */ tw: number; /** where it does not fit the ground */ low: boolean[] }
const family = () => getComputedStyle(document.body).fontFamily;

/** Heights and places of an object's track, thinned: every jump of the position or height kept (CLAUDE.md: no point left out of a picture) */
function pointsOf({ objects, tracks, live }: GlobeView, cz: C, o: MapObject, tr: Track3, refId: string | null | undefined): Drawn {
  const hs = Float64Array.from({ length: tr.t.length }, (_, i) => heightAt(o, tr, i));
  // a point aimed at with no height of its own: at the height the vehicle passed it - on the ground far below, every one looked missed
  // - but where something comes down is on the ground (IMP-1)
  const ref = o.aim && o.aim !== "impact" && !o.alt ? objects.find((x) => x.id === (o.aimFrom ?? refId)) : undefined, rt = ref && tracks[ref.id];
  if (ref && rt) passHeights(ref, rt, tr, hs);
  live.aimHeights.set(o.id, ref && rt ? hs : null);
  const idx: number[] = [], pos: Cart[] = [];
  const { keep, cuts } = trackPoints([tr.lat, tr.lon, hs], tr.t.length, TRACK_POINTS);
  for (const i of keep) { idx.push(i); pos.push(cz.Cartesian3.fromDegrees(tr.lon[i], tr.lat[i], hs[i])); }
  return { idx, cuts, pos, full: null, part: null, fullMat: null, label: null };
}

/** The line itself: one of one colour, or a line for each stretch of it. */
function drawLine({ objects, tracks }: GlobeView, cz: C, S: GlobeParts, { o, d, col, cols, tw, low }: One) {
  const { idx, cuts, pos } = d;
  // N5: a navigation solution dashed, a receiver as points (short dashes: one per fix at most zooms)
  const wd = o.track === "points" ? tw * 1.6 : tw;
  const solid = objects.some((x) => x !== o && !x.aim && !x.track && x.trail !== false && tracks[x.id]);
  const mat = (c = col) => trackMaterial(cz, c, wd, o.track === "dash" ? [10, 18] : o.track === "points" ? [4, 10] : undefined, solid);
  if (o.trail !== false && pos.length > 1 && (cols || cuts.size || low.includes(true))) {
    // coloured: a line per stretch of one colour; the trail / the timeline's mode cut them in update (owner,
    // 2026-12-08: the trail holds with the track coloured by the modes too), a faint copy of each for the rest
    // (one colour with holes in it: a line per stretch it has a place in, by its own look)
    const at = idx.map((i, k) => { const c = cols ? cols.at[i] : o.color; return c && low[k] ? `${c} under` : c; }), w0 = cols ? tw + 0.5 : wd;
    const look = (c: Color) => (cols ? trackMaterial(cz, c, w0) : mat(c));
    d.runs = [];
    for (const r of colorRuns(at, 0, at.length, cuts)) if (r.b - r.a > 0) {
      const end = cuts.has(r.b - 1) ? r.b : Math.min(pos.length, r.b + 1);
      if (end - r.a < 2) continue;                     // (one place between two holes has no line)
      const under = r.color.endsWith(" under"), c = cz.Color.fromCssColorString(r.color.replace(" under", "")), seg = pos.slice(r.a, end);
      if (under) { d.runs.push({ a: r.a, b: end, under, faint: S.under!.add({ positions: seg, show: false }), line: S.under!.add({ positions: seg }) }); continue; }     // (drawn by its dashed copy)
      d.runs.push({ a: r.a, b: end, under,
        faint: S.lines!.add({ positions: seg, width: w0 + 2 * HALO, show: false, material: look(c.withAlpha(0.3)) }),
        line: S.parts!.add({ positions: seg, width: w0 + 2 * HALO, material: look(c) }) });
    }
  } else if (o.trail !== false && pos.length > 1) {
    d.fullMat = mat();
    d.full = S.lines!.add({ positions: pos, width: wd + 2 * HALO, material: d.fullMat });
    d.part = S.parts!.add({ positions: pos, width: wd + 2 * HALO, material: mat(), show: false });
  }
  // a place alone between two holes has no line: a dot (no point is left out of a picture)
  if (o.trail !== false && !o.aim && cuts.size) pos.forEach((p, i) => { if ((cuts.has(i) || i === pos.length - 1) && (cuts.has(i - 1) || !i))
    S.labels!.add({ position: p, text: "●", font: `600 ${Math.round(tw * 2 + 6)}px ${family()}`, fillColor: cols?.at[idx[i]] ? cz.Color.fromCssColorString(cols.at[idx[i]]!) : col,
      horizontalOrigin: cz.HorizontalOrigin.CENTER, verticalOrigin: cz.VerticalOrigin.CENTER, disableDepthTestDistance: Number.POSITIVE_INFINITY }); });
}

/** P9: the last 10 s brighter and wider over the whole track (a glow that fades to its sides), the drop line and the disc - moved as the
 *  time passes (moment.ts) */
function drawGlow(cz: C, S: GlobeParts, { d, col, tw }: One) {
  if (!S.recent || !S.drops || !S.discs) return;
  const { pos } = d;
  d.recent = S.recent.add({ positions: pos.slice(0, 2), width: tw + 5, show: false,
    material: cz.Material.fromType("PolylineGlow", { color: col.brighten(0.35, new cz.Color()), glowPower: 0.22, taperPower: 1 }) });
  d.drop = S.drops.add({ positions: pos.slice(0, 2), width: 1.2, show: false, material: cz.Material.fromType("PolylineDash", { color: col.withAlpha(0.8), dashLength: 8 }) });
  d.disc = S.discs.add({ position: pos[0], pixelSize: 18, color: cz.Color.BLACK.withAlpha(0.3), show: false });
}

/** What stands on the track: where a plain line began and ended, the points an object held, its mark and its name. */
function drawMarks({ plot }: GlobeView, cz: C, w: Widget, S: GlobeParts, { o, tr, d, col }: One) {
  const { pos } = d, labels = S.labels!, font = `600 13px ${family()}`;
  // a lon / lat line has no object to say where it began and ended: a green and a red dot, as the lines of a map always had
  if (o.id.startsWith("line-") && pos.length > 1) for (const [p, c] of [[pos[0], "#2da44e"], [pos[pos.length - 1], "#e5484d"]] as const)
    labels.add({ position: p, text: "●", font: `600 18px ${family()}`, fillColor: cz.Color.fromCssColorString(c), outlineColor: cz.Color.WHITE,
      outlineWidth: 4, style: cz.LabelStyle.FILL_AND_OUTLINE, horizontalOrigin: cz.HorizontalOrigin.CENTER, verticalOrigin: cz.VerticalOrigin.CENTER, disableDepthTestDistance: Number.POSITIVE_INFINITY });
  if (o.aim === "waypoint" || o.aim === "target") {      // N10: the points it held (their numbers: globe/outcomes.ts; a path with hundreds is no list)
    const held = pos.filter((p, i) => !i || !cz.Cartesian3.equalsEpsilon(p, pos[i - 1], 0, 0.01));
    if (held.length <= 60) for (const p of held) {      // a thin line down to the ground: over which point it is
      const c = cz.Cartographic.fromCartesian(p), low = (plot.ground === "grid" ? 0 : terrainAt(cz, w, cz.Math.toDegrees(c.latitude), cz.Math.toDegrees(c.longitude))) ?? tr.ground?.[0] ?? 0;
      if (c.height - low > 2) S.lines!.add({ positions: [p, cz.Cartesian3.fromRadians(c.longitude, c.latitude, low)], width: 1, material: cz.Material.fromType("Color", { color: col.withAlpha(0.55) }) });
    }
  }
  // by its shape, as in the report (mapimage.AIM_MARK): a ring is what is chosen, nothing else
  if (o.aim) d.mark = labels.add({ position: pos[0] ?? cz.Cartesian3.ZERO, text: AIM_MARK[o.aim], show: false,
    font: `600 20px ${family()}`, fillColor: col, outlineColor: cz.Color.WHITE, outlineWidth: 4, style: cz.LabelStyle.FILL_AND_OUTLINE,
    horizontalOrigin: cz.HorizontalOrigin.CENTER, verticalOrigin: cz.VerticalOrigin.CENTER, disableDepthTestDistance: Number.POSITIVE_INFINITY });
  d.label = labels.add({ position: pos[0] ?? cz.Cartesian3.ZERO, text: visualOrder(o.name) || " ", font, fillColor: cz.Color.WHITE, show: false,
    outlineColor: cz.Color.fromCssColorString("#0b1118"), outlineWidth: 3, style: cz.LabelStyle.FILL_AND_OUTLINE,
    pixelOffset: new cz.Cartesian2(22, -22), disableDepthTestDistance: Number.POSITIVE_INFINITY });
  d.name = o.name;
}

export function useTrackLines(view: GlobeView, { colors, refId, under, lost, clean }: { lost: Record<string, number[][]>; clean: boolean; colors: Record<string, TrackColors>; under: TrackHeights["under"]; refId: string | null | undefined }) {
  const { cz, widgetRef, scene3, updateRef, objects, objKey, objLook, tracks, lightMode, plot } = view;
  const t = useT(), lang = useApp((s) => s.lang);
  const tw = useApp((s) => s.mapPrefs.trackWidth);          // P8: the track's width
  useEffect(() => {
    const S = scene3.current;
    const w = widgetRef.current;
    if (!cz || !w || !S.lines || !S.parts || !S.labels) return;
    S.lines.removeAll();
    S.parts.removeAll();
    S.labels.removeAll();
    for (const c of [S.behind, S.dashes, S.under]) c?.removeAll();
    S.drawn.clear();
    for (const o of objects) {
      const tr = tracks[o.id];
      if (!tr || !tr.t.length) continue;
      const d = pointsOf(view, cz, o, tr, refId), one = { o, tr, d, col: cz.Color.fromCssColorString(o.color), cols: colors[o.id], tw, low: underAt(d.idx, tr.t, S.under ? under[o.id] : undefined) };
      drawLost(cz, S, o, tr, d, lost[o.id], tw, clean ? null : t, lang);
      drawLine(view, cz, S, one);
      if (!lightMode && d.pos.length > 1) drawGlow(cz, S, one);
      drawMarks(view, cz, w, S, one);
      S.drawn.set(o.id, d);
    }
    updateRef.current();
    if (plot.ground === "grid") return;                 // (no place is known: a plain ground hides nothing)
    const of = new Map([...S.drawn].map(([id, d]) => [d, objects.find((o) => o.id === id)!]));
    // (a stretch begins with the last point of the one before it: its colour is its second point's)
    return w.scene.preRender.addEventListener(copyHidden(cz, w, S, (d, run) => (d.runs && colors[of.get(d)!.id]?.at[d.idx[d.runs[run].a + 1]]) || of.get(d)!.color, tw));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cz, tracks, objKey, objLook, colors, tw, lightMode, under, lost, clean, lang, plot.ground]);
}
