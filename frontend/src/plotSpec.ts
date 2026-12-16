import { onTimeAxis, rangeKey, shownPlot, signalName, tabBandLanes, useApp, type Plot, type Tab } from "./store";
import { lineLook, setpointsIn } from "./desired";
import { effectiveBase } from "./mapBase";
import { geoViewBounds } from "./globeBridge";
import { trackRequest, isMapPlot, mapCamera } from "./mapObjects";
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

/** L11: a map with objects is drawn by the server as a map (app/mapimage.py): the objects' positions, the
 *  layer shown (an online one only from the tiles already cached), the cursor, and the view (`view`: what is
 *  shown now; else every track fitted). Without objects a map stays the lon-lat X-Y it always was. */
function geoSpec(plot: Plot, view: boolean) {
  const st = useApp.getState();
  return {
    // N10: a point aimed at goes out as its points (the pages draw a "points" track: the held positions)
    objects: (plot.objects ?? []).map((o) => ({ name: o.name, color: o.color, lat: o.lat, lon: o.lon, alt: o.alt ?? null, track: o.aim ? "points" : o.track ?? null,
      ...(o.aim ? { aim: o.aim } : {}),
      ...(o.hidden ? { hidden: true } : {}) })),   // P6: pictures skip it, the pages start with it hidden
    ...pairNames(plot),
    base: effectiveBase(st.geoBase, st.offlineOnly || st.offlineForced),
    cursor: st.cursor.on && st.cursor.t1 !== null ? st.cursor.t1 : null,
    places: placesSpec(),
    // P8: how the pages and pictures draw it - names, the track's width, distances in metres or feet / NM
    names: st.mapPrefs.names !== "hidden", trackWidth: st.mapPrefs.trackWidth, units: st.mapPrefs.units,
    // the trail as the timeline's row has it (owner, 2026-12-09: "also when the map goes to the report"): absent = the
    // whole track, 0 = from the start up to the time, seconds = the last ones, -1 = the object alone
    ...(plot.tail !== undefined && plot.tail !== null ? { tail: plot.tail, ...(plot.tailGhost ? { tailGhost: true } : {}) } : {}),
    bounds: view ? geoViewBounds.get(plot.id)?.() ?? null : null,
  };
}

/** The reference and the compared object by name (the offline pages' relation box starts on them). */
function pairNames(plot: Plot) {
  const { primary, secondary } = pairOf(plot), nameOf = (id?: string | null) => plot.objects?.find((o) => o.id === id)?.name ?? null;
  return { primary: nameOf(primary), secondary: nameOf(secondary) };
}

/** What the server needs to draw / export one plot (reports, images, CSV). `view`: a map as shown now. */
export function plotSpec(tab: Tab, plot: Plot, index: number, plotLabel: string, view = false) {
  const st = useApp.getState();
  // 1.26: the map seen in 3D - the server draws it (app/scene3d.py): a picture in PDF / Word / PNG, a live
  // three.js page in HTML. The objects as the 3D view fetches them (a borrowed attitude resolved).
  // P4: the Map (a 3D map, or a 2D-era map with objects) goes out as the 3D view on its camera (the page's
  // words: "centre" on the object, else "free"); `view` (this view of the flat drawing) stays the flat map
  if (isMapPlot(plot) && plot.objects?.length && !view) {
    const objs = plot.objects, nameOf = (id?: string | null) => objs.find((o) => o.id === id)?.name ?? null;
    return { title: plot.title || plotLabel.replace("{n}", String(index + 1)), caption: plot.caption || "", mode: "3d", signals: [], geo: geoSpec(plot, false),
      scene: { objects: objs.map((o) => ({ ...trackRequest(o, objs), ...(o.hidden ? { hidden: true } : {}) })), follow: nameOf(plot.followObject),
        camera: mapCamera(plot) === "object" ? "centre" : "free", ...pairNames(plot),
        // RP 6: the page draws what the map showed - its height profile, the log's events (shown unless turned off)
        ...(plot.showProfile ? { profile: true } : {}), ...(plot.showEvents === false ? { events: false } : {}) } };
  }
  if (plot.mode === "geo" && plot.objects?.length) {
    return { title: plot.title || plotLabel.replace("{n}", String(index + 1)), caption: plot.caption || "", mode: "geo", signals: [], geo: geoSpec(plot, view) };
  }
  const runs = st.runs;
  const range = st.ranges[rangeKey(tab, plot)] ?? null;
  const shown = shownPlot(plot, runs, st.hiddenRecs).signals;       // LY4: a hidden recording is not drawn here either
  const setpoints = setpointsIn(plot.signals);
  return {
    title: plot.title || plotLabel.replace("{n}", String(index + 1)),
    caption: plot.caption || "",
    mode: plot.mode === "geo" ? "xy" : (plot.mode ?? "time"),   // reports / images draw a map as lon-lat X-Y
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
    signals: [...shown.map((s) => ({
      // N3: the line's style as drawn (by hand, or a setpoint dashed by itself) - time plots only
      ...((plot.mode ?? "time") === "time" && lineLook(s, setpoints).dashed ? { style: lineLook(s, setpoints).style } : {}),
      // MR2: the style says which signal (several recordings in the plot), not a limit line - the axis still names it
      ...((plot.mode ?? "time") === "time" && lineLook(s, setpoints).dashed && !s.lineStyle && s.dash === undefined && !setpoints.has(s.sig) ? { styleAuto: true } : {}),
      id: s.sig, label: s.label || signalName(runs, s.sig), color: s.color, width: s.width,
      scale: s.scale, offset: s.offset, state: !!s.state, tOffset: s.tOffset ?? 0, limits: s.limits ?? null,
      ...(s.axis === "right" ? { axis: "right" } : {}),
    })), ...tabLanes(tab, plot).map((id) => ({ id, label: signalName(runs, id), color: "#888888", width: 1, scale: 1, offset: 0, state: true, tOffset: 0, limits: null }))],
  };
}

/** RP10 (owner, 2026-12-10): the tab's state lanes (and those on every tab) as the app shows them - in a tab whose
 *  time plots share one band above them, the top time plot carries them (drawn once, above it); otherwise every time
 *  plot does. Pages and pictures draw them as the band of a state (RP1). */
export function tabLanes(tab: Tab, plot: Plot): string[] {
  if (!onTimeAxis(plot)) return [];
  const st = useApp.getState();
  const open = (id: string) => st.runs.some((r) => r.signals.some((x) => x.id === id));
  const all = [...new Set([...(st.ws.globalStates ?? []), ...(tab.sharedStates ?? [])])]
    .filter((id) => open(id) && !plot.signals.some((s) => s.sig === id));
  const band = tabBandLanes(st.ws.globalStates, tab);
  if (!band.length || plot.ownBand) return all;
  return tab.plots.find(onTimeAxis)?.id === plot.id ? all : all.filter((id) => !band.includes(id));
}

/** Time range for exporting data: between the cursors, else what is shown, else everything. */
export function exportRange(tab: Tab, plot: Plot): [number, number] | null {
  const st = useApp.getState();
  const c = st.cursor;
  if (c.on && c.dual && c.t1 !== null && c.t2 !== null) return [Math.min(c.t1, c.t2), Math.max(c.t1, c.t2)];
  return st.ranges[rangeKey(tab, plot)] ?? null;
}
