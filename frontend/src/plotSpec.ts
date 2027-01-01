import { fileLabel, fileMark, fileMarks, onTimeAxis, rangeKey, recordingLook, shownPlot, showFileTags, signalName, tabBandLanes, useApp, type Plot, type Tab } from "./store";
import type { RunInfo } from "./api";
import { homeRecording } from "./recordings";
import { laneInPlot, laneName } from "./stripRows";
import { translate, type Lang } from "./i18n";
import { lineLook, setpointsIn } from "./desired";
import { effectiveBase, withPhoto } from "./mapBase";
import { withLineTracks } from "./mapDefaults";
import { trackRequest, isMapPlot, mapCamera, recordingOf as runOfId } from "./mapObjects";
import { shownKind, statedReach } from "./movingParts";
import { pairOf } from "./relation";
import { placeIconSvg, shownPlaces } from "./places";

/** P7: the places a page / picture / export draws - the shown points, lines and areas (no saved views); a
 *  point carries its icon (the app's shape, an SVG data URL) for the offline pages. */
export const placesSpec = () => shownPlaces().map(({ mine: _m, hidden: _h, ...p }) => (p.kind === "point" ? { ...p, img: placeIconSvg(p.icon, p.color, 48) } : p));

/** 1.26: why a plot is not in a report / replay page (listed with this reason, never dropped without a word) */
type PageWhy = "pageWhyEmpty" | "pageWhyOcc" | "pageWhyVideo" | "pageWhyAtt";
/** One rule for what goes into a page - the report (every format), the replay and the report panel's list. */
export function pagePlot(p: Plot): { include: boolean; why?: PageWhy } {
  const m = p.mode ?? "time";
  if (m === "occ") return { include: false, why: "pageWhyOcc" };        // needs a condition's stretches
  if (m === "video") return { include: false, why: "pageWhyVideo" };    // the video file is not put into the page
  if (m === "att") return { include: false, why: "pageWhyAtt" };        // N11: the app's view only; the map's 3D view carries the attitudes
  if (m === "geo" || m === "3d") return (p.objects?.length || (m === "geo" && p.signals.length)) ? { include: true } : { include: false, why: "pageWhyEmpty" };
  return p.signals.length ? { include: true } : { include: false, why: "pageWhyEmpty" };
}
export const pagePlots = (tab: Tab) => tab.plots.map((p, pi) => ({ p, pi, ...pagePlot(p) }));

/** L11: what the server needs of a map besides its scene (app/scene3d.py): the objects' positions, the layer shown (an
 *  online one only from the tiles already cached), the cursor, the places and the look set in Settings. */
function geoSpec(plot: Plot) {
  const st = useApp.getState();
  return {
    // N10: a point aimed at goes out as its points (the pages draw a "points" track: the held positions)
    objects: (plot.objects ?? []).map((o) => ({ name: o.name, color: o.color, lat: o.lat, lon: o.lon, alt: o.alt ?? null, track: o.aim ? "points" : o.track ?? null,
      ...(o.aim ? { aim: o.aim } : {}),
      ...(o.hidden ? { hidden: true } : {}) })),   // P6: pictures skip it, the pages start with it hidden
    ...pairNames(plot),
    base: withPhoto(effectiveBase(st.geoBase, st.offlineOnly || st.offlineForced), st.geoPhoto),
    ...(plot.ground ? { ground: plot.ground } : {}),
    cursor: st.cursor.on && st.cursor.t1 !== null ? st.cursor.t1 : null,
    places: placesSpec(),
    // P8: how the pages and pictures draw it - names, the track's width, distances in metres or feet / NM
    names: st.mapPrefs.names !== "hidden", trackWidth: st.mapPrefs.trackWidth, units: st.mapPrefs.units,
    // the trail as the timeline's row has it (owner, 2026-12-09: "also when the map goes to the report"): absent = the
    // whole track, 0 = from the start up to the time, seconds = the last ones, -1 = the object alone
    ...(plot.tail !== undefined && plot.tail !== null ? { tail: plot.tail, ...(plot.tailGhost ? { tailGhost: true } : {}) } : {}),
  };
}

/** The reference and the compared object by name (the offline pages' relation box starts on them). */
function pairNames(plot: Plot) {
  const { primary, secondary } = pairOf(plot), nameOf = (id?: string | null) => plot.objects?.find((o) => o.id === id)?.name ?? null;
  return { primary: nameOf(primary), secondary: nameOf(secondary) };
}

/** A line's name on a page, as the legend says it (RP, 1.58): with two or more recordings open, the recording's tag and
 *  name after the signal's ("Speed · A run_a.csv"; a file of a joined recording: the joined recording's). */
export function pageLabel(runs: RunInfo[], sig: string): string {
  // (DRV-1: a made signal as its file's own; one made of several files: each of them)
  const marks = showFileTags(runs) ? fileMarks(runs, sig).filter((m) => m.tag) : [];
  if (!marks.length) return signalName(runs, sig);
  return `${signalName(runs, sig, false)} · ${marks.map((m) => `${m.tag} ${fileLabel(runs, m.id)}`).join(", ")}`;
}

/** What a page says under a plot besides its caption (RP, 1.58): the recordings hidden with the eye (not drawn - said,
 *  never silently missing), the recording highlighted (the others thin grey, as on the screen), a frequency
 *  response's "trust it where the coherence is high". */
function pageNotes(plot: Plot, lang: Lang): string {
  const st = useApp.getState(), runs = st.runs;
  const name = (rid: string) => { const m = fileMark(runs, rid); return `${m?.tag ? `${m.tag} ` : ""}${fileLabel(runs, rid)}`; };
  const recs = (sigs: string[]) => [...new Set(sigs.map((s) => homeRecording(runs, s)).filter((r): r is string => !!r))];
  const hidden = recs([...plot.signals.map((s) => s.sig), ...(plot.xSignal ? [plot.xSignal] : [])]).filter((r) => st.hiddenRecs.includes(r));
  const hl = st.highlightRec[plot.id];
  const out: string[] = [];
  if (hidden.length) out.push(translate(lang, "rdHiddenRecs", { names: hidden.map(name).join(", ") }));
  if (hl && recs(plot.signals.map((s) => s.sig)).includes(hl) && !hidden.includes(hl)) out.push(translate(lang, "rdHighlightRec", { name: name(hl) }));
  // the app's note under a gain / phase (FrfChart): the page says it too
  if ((plot.mode ?? "time") === "fft" && plot.frf && plot.frf.part !== "coh") out.push(`${translate(lang, "ancFrfTrust")}.`);
  return out.join(" ");
}

const withNote = (cap: string, note: string) => (!note ? cap : !cap.trim() ? note : `${cap.trim()}${/[.!?:]$/.test(cap.trim()) ? "" : "."} ${note}`);

/** What the server needs to draw / export one plot (reports, images, CSV). `lang`: the
 *  page's language (a report's own; else the app's). */
export function plotSpec(tab: Tab, saved: Plot, index: number, plotLabel: string, lang?: Lang) {
  const st = useApp.getState(), plot = withLineTracks(saved);
  // 1.26: the map seen in 3D - the server draws it (app/scene3d.py): a picture in PDF / Word / PNG, a live
  // three.js page in HTML. The objects as the 3D view fetches them (a borrowed attitude resolved).
  // It goes out on its camera (the page's words: "centre" on the object, else "free"); one saved flat from above
  if (isMapPlot(plot) && plot.objects?.length) {
    const objs = plot.objects, nameOf = (id?: string | null) => objs.find((o) => o.id === id)?.name ?? null;
    // the changes of mode the map shows on its reference's track (Globe3D)
    const refObj = objs.find((o) => o.id === pairOf(plot).primary), refRun = runOfId(refObj?.lat, st.runs) ?? "";
    const modes = plot.showEvents === false ? undefined : (plot.relief ? st.chainOf[refRun]?.res.answer?.modes : undefined) ?? (plot.showEvents ? st.runModes[refRun]?.at : undefined);
    const modesFor = modes?.length ? refObj?.id : undefined;
    return { title: plot.title || plotLabel.replace("{n}", String(index + 1)), caption: plot.caption || "", lang: lang ?? st.lang, mode: "3d", signals: [], geo: geoSpec(plot),
      scene: { objects: objs.map((o) => ({ ...trackRequest(o, objs), kind: shownKind(o, st.runs), kindSet: true, run: runOfId(o.lat, st.runs) ?? undefined, reach: statedReach(o, st.runs), ...(o.hidden ? { hidden: true } : {}), ...(plot.comesDown && o.vel ? { vel: o.vel } : {}),
        ...(o.aimFrom ? { aimFrom: nameOf(o.aimFrom) ?? undefined } : {}), ...(o.id === modesFor ? { states: modes!.map((m) => [m.t, m.name]) } : {}) })), follow: nameOf(plot.followObject),
        camera: mapCamera(plot) === "object" ? "centre" : "free", ...(plot.mode === "geo" && !plot.followObject ? { above: true } : {}), ...pairNames(plot),
        // RP 6: the page draws what the map showed - its height profile, the log's events (shown unless turned off)
        // (the curtain and the outlines by the map's one rule, which scene3d.py has too: a choice not made is not sent; a clean picture has none)
        ...(plot.relief ? { relief: true } : {}), ...(plot.clean ? { curtain: false, clean: true } : plot.curtain !== undefined ? { curtain: plot.curtain } : {}),
        ...(plot.attitudeTrack && !plot.clean ? { attitudeTrack: true } : {}), ...(plot.comesDown && !plot.clean ? { comesDown: true } : {}), ...(plot.showEvents === true ? { eventNames: true } : {}),
        ...(plot.showProfile ? { profile: true } : {}), ...(plot.showEvents === false ? { events: false } : {}), ...(plot.partsStill ? { partsStill: true } : {}) } };
  }
  const runs = st.runs;
  const range = st.ranges[rangeKey(tab, plot)] ?? null;
  const shownP = shownPlot(plot, runs, st.hiddenRecs);
  const shown = shownP.signals;       // LY4: a hidden recording is not drawn here either
  const setpoints = setpointsIn(plot.signals);
  // MR3 as on the screen: a highlighted recording wider and the others thin grey; a repeated colour wider / thinner
  const look = (plot.mode ?? "time") === "time" ? recordingLook(shownP, runs, st.highlightRec[plot.id], "#9AA3AD") : null;
  // RP (1.58): the conditions the app shades on this plot (Find ▸, Investigate, a gimbal lock), in the files it draws
  const rids = new Set(shown.map((s) => s.sig.slice(0, s.sig.indexOf("/"))));
  const conds = (plot.mode ?? "time") !== "time" ? [] : (st.ws.conditions ?? []).filter((c) => c.visible).map((c) => ({ name: c.name, color: c.color,
    iv: Object.entries(st.condResults[c.id] ?? {}).filter(([rid]) => rids.has(rid)).flatMap(([, r]) => r.intervals ?? []) })).filter((c) => c.iv.length);
  const shaded = conds.length ? translate(lang ?? st.lang, "rdShadedConds", { names: conds.map((c) => c.name).join(", ") }) : "";
  const notes = [pageNotes(plot, lang ?? st.lang), shaded].filter(Boolean).join(" ");
  return {
    title: plot.title || plotLabel.replace("{n}", String(index + 1)),
    caption: withNote(plot.caption || "", notes),
    mode: plot.mode ?? "time",
    xSignal: plot.xSignal ?? null,
    xLabel: plot.xSignal ? signalName(runs, plot.xSignal, false) : "",
    xyAlign: plot.xyAlign ?? "linear",
    fftWindow: plot.fftWindow ?? "hanning",
    fftMethod: plot.fftMethod ?? "fft",
    fftLog: plot.fftLog ?? true,
    ...(plot.frf ? { frf: plot.frf } : {}),
    xyzEqual: plot.xyzEqual ?? true,
    xyzFlipZ: !!plot.xyzFlipZ,
    ...(plot.histBins ? { histBins: plot.histBins } : {}),
    ...(plot.histNorm ? { histNorm: plot.histNorm } : {}),
    ...(plot.contourLevels ? { contourLevels: plot.contourLevels } : {}),
    range,
    ...(conds.length ? { conds } : {}),
    // FINB: the cursors as on the screen - a dual pair's second one and the span between them shaded (HTML, PDF, Word)
    ...((plot.mode ?? "time") === "time" && st.cursor.on && st.cursor.t1 !== null
      ? { cursors: [st.cursor.t1, ...(st.cursor.dual && st.cursor.t2 !== null ? [st.cursor.t2] : [])] } : {}),
    signals: [...shown.map((s) => ({
      // N3: the line's style as drawn (by hand, or a setpoint dashed by itself) - time plots only
      ...((plot.mode ?? "time") === "time" && lineLook(s, setpoints).dashed ? { style: lineLook(s, setpoints).style } : {}),
      // MR2: the style says which signal (several recordings in the plot), not a limit line - the axis still names it
      ...((plot.mode ?? "time") === "time" && lineLook(s, setpoints).dashed && !s.lineStyle && s.dash === undefined && !setpoints.has(s.sig) ? { styleAuto: true } : {}),
      id: s.sig, label: s.label || pageLabel(runs, s.sig), color: look?.get(s.sig)?.color ?? s.color,
      width: look?.get(s.sig) ? Math.max(0.5, s.width * look.get(s.sig)!.widthMul) : s.width,
      scale: s.scale, offset: s.offset, state: !!s.state, tOffset: s.tOffset ?? 0, limits: s.limits ?? null,
      ...(s.axis === "right" ? { axis: "right" } : {}),
    })), ...tabLanes(tab, plot).map((id) => ({ id, label: laneName(runs, id, plot.signals.map((s) => s.sig)), color: "#888888", width: 1, scale: 1, offset: 0, state: true, tOffset: 0, limits: null }))],
  };
}

/** RP10 (owner, 2026-12-10): the tab's state lanes (and those on every tab) as the app shows them - in a tab whose
 *  time plots share one band above them, the top time plot carries them (drawn once, above it); otherwise every time
 *  plot does. Pages and pictures draw them as the band of a state (RP1). */
export function tabLanes(tab: Tab, plot: Plot): string[] {
  if (!onTimeAxis(plot)) return [];
  const st = useApp.getState();
  const open = (id: string) => st.runs.some((r) => r.signals.some((x) => x.id === id));
  const tabs = [...new Set([...(st.ws.globalStates ?? []), ...(tab.sharedStates ?? [])])].filter(open);
  const band = plot.ownBand ? [] : tabBandLanes(st.ws.globalStates, tab);
  const top = tab.plots.find(onTimeAxis)?.id === plot.id;
  // WA: a lane inside a plot is the recording of the plot's lines (laneInPlot); the band (the tab's own lanes) rides
  // on the top time plot, a plot of another recording draws its own lane besides
  const sigs = plot.signals.map((s) => s.sig);
  const out: string[] = [];
  for (const id of tabs) {
    const own = laneInPlot(st.runs, id, sigs);
    if (top && band.includes(id)) out.push(id);
    if (own !== id || !band.includes(id)) out.push(own);
  }
  return [...new Set(out)].filter((id) => !sigs.includes(id));
}

/** Time range for exporting data: between the cursors, else what is shown, else everything. */
export function exportRange(tab: Tab, plot: Plot): [number, number] | null {
  const st = useApp.getState();
  const c = st.cursor;
  if (c.on && c.dual && c.t1 !== null && c.t2 !== null) return [Math.min(c.t1, c.t2), Math.max(c.t1, c.t2)];
  return st.ranges[rangeKey(tab, plot)] ?? null;
}
