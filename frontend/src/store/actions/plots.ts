/* Signals and objects in plots: add, remove, move, style, plot modes. Workspace changes, through commit. */
import { newMapFields } from "../../mapDefaults";
import { translate } from "../../i18n";
import { clone, MAX_PLOTS, newPlot, uid, type MapObject, type Plot, type PlotMode, type PlotSignal, type Tab, type Workspace } from "../model";
import { activeTab, carried, colorLines, emptyPlot, findPlot, fitLayout, forgetObjects, newPlotSignal, placePlot, sameSignalKey, signalName, tabFullMessage } from "../selectors";
import { useApp } from "../state";
import type { Toast, ToastWords } from "../types";
import { plotSignalUnit } from "../../units";
import { newSignalLike, peersOf } from "../../peers";
import { pairWithPlots } from "../../pairing";
import { applyLook, type LineLook, type LineRef } from "../../styleLines";
import { flatOnSharedAxis, rangeOf } from "../../flatLine";
import { sparksOf } from "../../sparks";
import { setpointPairs } from "../../desired";
import { mapObjectsFor } from "../../mapObjects";
import { listRecordings, recordingOf } from "../../recordings";

/** MR1 / MR2: THE colour rule (selectors.ts colorLines) on plots whose lines changed - inside the commit. */
function recolor(ws: Workspace, ...plots: (Plot | undefined | null)[]) {
  const runs = useApp.getState().runs;
  for (const p of new Set(plots)) if (p) colorLines(p, runs, ws);
}
/** A patch that gives lines a colour: the colour was chosen (MR1 - the rule keeps it). */
const chosen = (patch: Partial<PlotSignal>): Partial<PlotSignal> => (patch.color !== undefined && patch.colorSet === undefined ? { ...patch, colorSet: true } : patch);

/** UR8: an offer about a line goes after 12 s (time to read it and choose), not before, never stays */
const OFFER_MS = 12000;

/** T47: a signal in other units than the plot's lines (km/h and V) is a flat line on a shared axis -
 *  offer the right axis once per plot and unit (a toast with the action; nothing moves by itself).
 *  No such difference in the units: the values' ranges are asked (offerRightAxisByRange). */
const offeredRight = new Set<string>();
function offerRightAxis(plotId: string, sig: string) {
  const st = useApp.getState();
  const plot = findPlot(st.ws, plotId);
  if (!plot || (plot.mode && plot.mode !== "time")) return;
  const ps = plot.signals.find((s) => s.sig === sig);
  const unit = (s: PlotSignal) => plotSignalUnit(st.runs, s);
  const u = ps && !ps.state ? unit(ps) : null;
  if (!ps || ps.state || ps.axis === "right") return;
  const rightUsed = plot.signals.some((s) => s.axis === "right");
  const toRight = { label: translate(st.lang, "toRightAxis"), words: { key: "toRightAxis" as const }, run: () => plotActions.updateSignal(plotId, sig, { axis: "right" }) };
  const ownPlot = { label: translate(st.lang, "toOwnPlot"), words: { key: "toOwnPlot" as const }, run: () => plotActions.splitPlot(plotId, sig, "bottom", plotId) };
  const others = new Set(plot.signals.filter((s) => s.sig !== sig && !s.state).map(unit));
  if (!rightUsed && u && others.size === 1 && !others.has(null) && !others.has(u)) {
    if (offeredRight.has(`${plotId}|${u}`)) return;
    offeredRight.add(`${plotId}|${u}`);
    st.toast({ kind: "info", key: `flat|${plotId}`, text: translate(st.lang, "rightAxisOffer", { unit: u, other: [...others][0] ?? "" }),
      words: { key: "rightAxisOffer", vars: { unit: u, other: [...others][0] ?? "" } }, action: toRight, action2: ownPlot,
      ms: OFFER_MS, plots: true });
    return;
  }
  void offerRightAxisByRange(plotId, sig, toRight);
}

/** The same offer from the values themselves (flatLine.ts): files without units, or lines of one unit
 *  and very different sizes. Once per plot and signal; the ranges are the file list's small pictures. */
async function offerRightAxisByRange(plotId: string, sig: string, toRight: NonNullable<Toast["action"]>) {
  const lines = (p?: Plot | null) => (p ? p.signals.filter((s) => !s.state && s.axis !== "right") : []);
  const before = lines(findPlot(useApp.getState().ws, plotId));
  if (before.length < 2 || offeredRight.has(`${plotId}|~${sig}`)) return;
  let sparks: Awaited<ReturnType<typeof sparksOf>>;
  // PF-1: the file list's pictures when it has them (kept per signal and version) - not asked again per line added
  try { sparks = await sparksOf(before.map((s) => s.sig), useApp.getState().runs); } catch { return; }
  // the plot as it is now: the line may have been removed, or moved to the right axis, meanwhile
  const st = useApp.getState();
  const plot = findPlot(st.ws, plotId);
  const now = lines(plot);
  const ps = now.find((s) => s.sig === sig);
  if (!plot || !ps) return;
  const range = (s: PlotSignal) => rangeOf(sparks[s.sig], s.scale, s.offset);
  const flat = flatOnSharedAxis(range(ps), now.filter((s) => s !== ps).map(range));
  if (!flat) return;
  offeredRight.add(`${plotId}|~${sig}`);
  // US-1: both ways out, always - the right axis (also when it has lines: the new one may be of their size) and a
  // plot of its own, right below (three sizes do not fit two axes)
  const ownPlot = { label: translate(st.lang, "toOwnPlot"), words: { key: "toOwnPlot" as const }, run: () => plotActions.splitPlot(plotId, sig, "bottom", plotId) };
  const words: ToastWords = { key: flat === "added" ? "rightAxisOfferSmall" : "rightAxisOfferLarge", vars: { name: ps.label || signalName(st.runs, sig, false) } };
  st.toast({ kind: "info", key: `flat|${plotId}`, ms: OFFER_MS, plots: true, action: toRight, action2: ownPlot,
    words, text: translate(st.lang, words.key, words.vars) });
}

/** The right-axis advice of a plot that no longer has a value axis (X-Y, Map, spectrum...) is stale. */
function dropAxisAdvice(plotId: string) {
  const st = useApp.getState();
  const stale = st.toasts.filter((m) => m.key === `flat|${plotId}`);
  if (stale.length) useApp.setState({ toasts: st.toasts.filter((m) => !stale.includes(m)) });
}

/** RP9 (owner, 2026-12-10): the difference of two lines already in the plot (a command and its execution) has values of
 *  another size - it goes on the right axis at once, unless that axis is taken. */
function isDifferenceOf(sig: string, plot: Plot): boolean {
  const info = useApp.getState().runs.find((r) => r.id === "derived")?.signals.find((x) => x.id === sig);
  return !!info && (info.op === "sub" || info.op === "absdiff") && info.sources?.length === 2 && (!plot.mode || plot.mode === "time")
    && info.sources.every((x) => plot.signals.some((p) => p.sig === x)) && !plot.signals.some((p) => p.axis === "right");
}

/** US-1: a signal made from ONE line of this plot that is on the right axis, and of its size - a filter, a smoothing,
 *  its absolute value (or any operation that keeps the unit, where the file has units) - goes on the right axis with
 *  it: on the left it was a flat line at 0 beside lines a hundred times larger. */
const KEEPS_SIZE = new Set(["lowpass", "smooth", "abs", "negate", "rms"]);
function sourceOnRightAxis(sig: string, plot: Plot): boolean {
  const runs = useApp.getState().runs;
  const info = runs.find((r) => r.id === "derived")?.signals.find((x) => x.id === sig);
  if (!info?.op || info.sources?.length !== 1 || (plot.mode && plot.mode !== "time")) return false;
  const src = plot.signals.find((p) => p.sig === info.sources![0]);
  if (!src || src.axis !== "right" || src.state) return false;
  const u = plotSignalUnit(runs, { ...src, sig }), us = plotSignalUnit(runs, src);
  return KEEPS_SIZE.has(info.op) ? !u || !us || u === us : !!u && u === us;
}

/** An empty map that gets its first object is a map of today: seen at an angle, not from above as one saved flat. */
const newMapIs3d = (p: Plot) => { if (p.mode === "geo" && !p.objects?.length && !p.signals.length && !p.xSignal) p.mode = "3d"; };

export const plotActions = {
  addSignal(sig: string, plotId?: string) {
    const { commit } = useApp.getState();
    let target: string | null = null;
    commit((ws) => {
      const tab = activeTab(ws);
      const plot = plotId ? tab.plots.find((p) => p.id === plotId) : tab.plots[tab.active];
      if (!plot || plot.signals.some((s) => s.sig === sig)) return ws;
      if ((plot.mode === "xy" || plot.mode === "geo") && !plot.xSignal) { plot.xSignal = sig; return ws; }
      plot.signals.push(newPlotSignal(sig, ws));
      if (isDifferenceOf(sig, plot) || sourceOnRightAxis(sig, plot)) plot.signals[plot.signals.length - 1].axis = "right";
      recolor(ws, plot);
      target = plot.id;
      if (plotId) tab.active = tab.plots.findIndex((p) => p.id === plotId);
      return ws;
    });
    if (target) offerRightAxis(target, sig);
  },
  /** T20: split a plot - a new plot with this signal right after it (to its right or below it),
   *  the grid growing a column or a row when it is full. moveFrom: a legend chip moved out of
   *  that plot (not copied). One undo step. */
  splitPlot(plotId: string, sig: string, side: "right" | "bottom", moveFrom?: string) {
    let full = false;
    useApp.getState().commit((ws) => {
      const tab = activeTab(ws);
      const i = tab.plots.findIndex((p) => p.id === plotId);
      if (i < 0) return ws;
      if (tab.plots.length >= MAX_PLOTS) { full = true; return ws; }
      const src = moveFrom ? tab.plots.find((p) => p.id === moveFrom)?.signals.find((x) => x.sig === sig) : undefined;
      const np: Plot = { id: uid("p"), title: "", signals: [src ? carried(src) : newPlotSignal(sig, ws)] };
      const from = moveFrom ? tab.plots.find((p) => p.id === moveFrom) : undefined;
      if (from) from.signals = from.signals.filter((x) => x.sig !== sig);
      tab.plots.splice(i + 1, 0, np);
      recolor(ws, np, from);
      const n = tab.plots.length;
      if (n > tab.rows * tab.cols) {
        if (side === "right") { tab.cols += 1; tab.rows = Math.max(1, Math.ceil(n / tab.cols)); }
        else { tab.rows += 1; tab.cols = Math.max(1, Math.ceil(n / tab.rows)); }
        if (tab.rows * tab.cols > MAX_PLOTS) fitLayout(tab);
        tab.rowSizes = undefined; tab.colSizes = undefined;     // sizes were for the old grid
      }
      tab.active = i + 1;
      return ws;
    });
    if (full) tabFullMessage();
  },
  /** N11: the attitudes of a map's objects in one place - a plot beside it (to its right) with the same objects, as the
   *  attitude view; one Undo. */
  attitudeBeside(plotId: string) {
    let full = false;
    useApp.getState().commit((ws) => {
      const tab = ws.tabs.find((tb) => tb.plots.some((p) => p.id === plotId));
      const i = tab ? tab.plots.findIndex((p) => p.id === plotId) : -1;
      if (!tab || i < 0) return ws;
      if (tab.plots.length >= MAX_PLOTS) { full = true; return ws; }
      const src = tab.plots[i];
      const np: Plot = { id: uid("p"), title: "", signals: [], mode: "att", objects: (src.objects ?? []).filter((o) => !o.aim && !o.id.includes("-fall-")).map((o) => ({ ...o })),
        ...(src.primaryObject ? { primaryObject: src.primaryObject } : {}) };
      tab.plots.splice(i + 1, 0, np);
      const n = tab.plots.length;
      if (n > tab.rows * tab.cols) {
        tab.cols += 1; tab.rows = Math.max(1, Math.ceil(n / tab.cols));
        if (tab.rows * tab.cols > MAX_PLOTS) fitLayout(tab);
        tab.rowSizes = undefined; tab.colSizes = undefined;
      }
      tab.active = i + 1;
      return ws;
    });
    if (full) tabFullMessage();
  },
  /** The objects already set on the maps (mapObjectsFor) into this plot - the attitude view opened on its own gets
   *  them in one click, with the map's reference; one Undo. */
  useMapObjects(plotId: string) {
    useApp.getState().commit((ws) => {
      const plot = ws.tabs.flatMap((tb) => tb.plots).find((p) => p.id === plotId);
      const add = mapObjectsFor(ws, plotId);
      if (!plot || !add.length) return ws;
      plot.objects = [...(plot.objects ?? []), ...add.map((o) => ({ ...o }))];
      if (!plot.primaryObject) {
        const src = ws.tabs.flatMap((tb) => tb.plots).find((p) => p.id !== plotId && p.primaryObject && add.some((o) => o.id === p.primaryObject));
        if (src?.primaryObject) plot.primaryObject = src.primaryObject;
      }
      return ws;
    });
  },
  /** Several signals into the active plot (or plotId) as ONE undo step (a nested group). */
  addSignals(ids: string[], plotId?: string) {
    useApp.getState().commit((ws) => {
      const tab = activeTab(ws);
      const plot = plotId ? tab.plots.find((p) => p.id === plotId) : tab.plots[tab.active];
      if (!plot) return ws;
      for (const id of ids) if (!plot.signals.some((s) => s.sig === id)) plot.signals.push({ ...newPlotSignal(id, ws), ...(sourceOnRightAxis(id, plot) ? { axis: "right" as const } : {}) });
      recolor(ws, plot);
      return ws;
    });
  },
  /** One signal into each of the tab's plots - paired by the part of the names that differs (X / Y / Z),
   *  else by order; signals with no plot left get new ones. One undo step; a message says what went
   *  where (and undoes it). */
  addSignalsOnePerPlot(ids: string[]) {
    const st = useApp.getState();
    const tab0 = activeTab(st.ws);
    const pr = pairWithPlots(ids, tab0.plots, tab0.active);
    if (!pr.pairs.length) { plotActions.addSignalsToNewPlots(ids); return; }
    const label = (p: Plot) => p.title || (p.signals.find((s) => !s.state)?.sig ?? "").replace(/^[^/]*\//, "");
    const lines = pr.pairs.map(({ sig, plot }) => `${sig.slice(sig.indexOf("/") + 1)} → ${label(tab0.plots[plot])}`);
    let full = false;
    st.commit((ws) => {
      const tab = activeTab(ws);
      for (const { sig, plot } of pr.pairs) {
        const p = tab.plots[plot];
        if (!p || p.signals.some((s) => s.sig === sig)) continue;
        p.signals.push(newPlotSignal(sig, ws));
        recolor(ws, p);
      }
      for (const id of pr.extra) {
        const np = newPlot();
        np.signals.push(newPlotSignal(id, ws));
        recolor(ws, np);
        if (placePlot(tab, np) < 0) { full = true; break; }
      }
      return ws;
    });
    if (full) tabFullMessage();
    const L = st.lang;
    st.toast({ kind: "info", undoesWs: true, ms: 9000,
      text: translate(L, pr.byName ? "onePerPlotByName" : "onePerPlotByOrder", { list: lines.join(", ") })
        + (pr.extra.length ? ` ${translate(L, "onePerPlotExtra", { n: pr.extra.length })}` : "")
        + ` ${translate(L, "onePerPlotErrHint")}`,
      action: { label: translate(L, "undo"), run: () => useApp.getState().undo() } });
  },
  /** Each signal in a plot of its own (empty plots are used first), as one undo step. */
  addSignalsToNewPlots(ids: string[]) {
    let full = false;
    useApp.getState().commit((ws) => {
      const tab = activeTab(ws);
      for (const id of ids) {
        const p = newPlot();
        p.signals.push(newPlotSignal(id, ws));
        recolor(ws, p);
        const at = placePlot(tab, p);
        if (at < 0) { full = true; break; }
        tab.active = at;
      }
      return ws;
    });
    if (full) tabFullMessage();
  },
  toggleSignal(sig: string) {
    const ws = useApp.getState().ws;
    const tab = activeTab(ws);
    const plot = tab.plots[tab.active];
    if (plot?.signals.some((s) => s.sig === sig)) plotActions.removeSignal(plot.id, sig);
    else plotActions.addSignal(sig);
  },
  addSignalToNewPlot(sig: string) {
    let full = false;
    useApp.getState().commit((ws) => {
      const tab = activeTab(ws);
      const p = newPlot();
      p.signals.push(newPlotSignal(sig, ws));
      recolor(ws, p);
      const at = placePlot(tab, p);
      if (at < 0) { full = true; return ws; }
      tab.active = at;
      return ws;
    });
    if (full) tabFullMessage();
  },
  /** These signals together in one new plot (the same signal of several files: coloured by file).
   *  From the investigation's lists: a candidate is looked at on its own scale, not squeezed into
   *  whatever plot is active. One undo step. */
  /** ANC: a new tab of plots, one under the other (a comparison, a frequency response) - one undo step. Each plot's
   *  signals, title, mode and other fields (`patch`); the colour rule on each. */
  addTabOfPlots(name: string, plots: { ids: string[]; title?: string; mode?: PlotMode; patch?: Partial<Plot> }[]) {
    if (!plots.length) return;
    useApp.getState().commit((ws) => {
      const list = plots.slice(0, MAX_PLOTS).map((d) => {
        const p: Plot = { ...newPlot(), title: d.title ?? "", ...(d.mode ? { mode: d.mode } : {}), ...(d.patch ?? {}) };
        for (const id of d.ids) p.signals.push(newPlotSignal(id, ws));
        recolor(ws, p);
        return p;
      });
      const tab: Tab = { id: uid("t"), name, rows: list.length, cols: 1, plots: list, active: 0, linkX: true };
      ws.tabs.push(tab);
      ws.activeTab = tab.id;
      return ws;
    });
  },
  addSignalsToOneNewPlot(ids: string[], mode?: PlotMode) {
    if (!ids.length) return;
    let full = false;
    useApp.getState().commit((ws) => {
      const tab = activeTab(ws);
      const p = newPlot();
      if (mode) p.mode = mode;          // TB6: a histogram of these, contours of these three (the list's menu, Ctrl+K)
      // ANB F8: X-Y of two lines - the first is X (as setPlotMode makes it)
      const xy = mode === "xy" && ids.length >= 2;
      if (xy) p.xSignal = ids[0];
      for (const id of xy ? ids.slice(1) : ids) p.signals.push(newPlotSignal(id, ws));
      recolor(ws, p);
      const at = placePlot(tab, p);
      if (at < 0) { full = true; return ws; }
      tab.active = at;
      return ws;
    });
    if (full) tabFullMessage();
  },
  removeSignal(plotId: string, sig: string) {
    // with "Link plots" on, the same signal of the other files (by name; derived: peers.ts) leaves together
    const st0 = useApp.getState();
    // Q87: derived signals too - their copies made for the other files (peers.ts)
    const peers = new Set(st0.linkRuns ? peersOf(st0.runs, sig) : []);
    const goes = (x: string) => x === sig || peers.has(x);
    useApp.getState().commit((ws) => {
      ws.tabs.forEach((t) => t.plots.forEach((p) => { if (p.id === plotId) { p.signals = p.signals.filter((s) => !goes(s.sig)); recolor(ws, p); } }));
      return ws;
    });
    const sel = useApp.getState().selected;
    if (sel && sel.plotId === plotId && sel.sig === sig) useApp.getState().set({ selected: null });
  },
  /** One undoable step for several signals (batch edit). */
  updateSignals(items: { plotId: string; sig: string }[], patch0: Partial<PlotSignal>) {
    const patch = chosen(patch0);
    useApp.getState().commit((ws) => {
      ws.tabs.forEach((t) => t.plots.forEach((p) => {
        p.signals = p.signals.map((s) => (items.some((i) => i.plotId === p.id && i.sig === s.sig) ? { ...s, ...patch } : s));
      }));
      return ws;
    });
  },
  removeSignals(items: { plotId: string; sig: string }[]) {
    useApp.getState().commit((ws) => {
      ws.tabs.forEach((t) => t.plots.forEach((p) => {
        const n = p.signals.length;
        p.signals = p.signals.filter((s) => !items.some((i) => i.plotId === p.id && i.sig === s.sig));
        if (p.signals.length !== n) recolor(ws, p);
      }));
      return ws;
    });
    useApp.setState({ multi: [], selected: null });
  },
  /** Map objects (Undo-able like everything in the workspace). */
  addObject(plotId: string, o: MapObject) {
    useApp.getState().commit((ws) => { const p = findPlot(ws, plotId); if (p) { newMapIs3d(p); p.objects = [...(p.objects ?? []), o]; } return ws; });
  },
  /** P6: hide or show map objects (one Undo). `only`: show this one alone (again, when it already is: all).
   *  A camera on an object that is now hidden goes back to General. */
  toggleObjectHidden(plotId: string, objectId: string, only = false) {
    useApp.getState().commit((ws) => {
      const p = findPlot(ws, plotId);
      if (!p?.objects) return ws;
      const alone = p.objects.every((o) => (o.id === objectId) !== !!o.hidden);
      p.objects = p.objects.map((o) => {
        const hidden = only ? (alone ? false : o.id !== objectId) : o.id === objectId ? !o.hidden : !!o.hidden;
        const { hidden: _h, ...rest } = o;
        return hidden ? { ...rest, hidden: true } : rest;
      });
      if (p.followObject && p.objects.find((o) => o.id === p.followObject)?.hidden) {
        p.followObject = null;
        delete p.camera;
      }
      return ws;
    });
  },
  /** N5: several objects in one step (one Undo) - *Add all* / *Add selected*. */
  addObjects(plotId: string, objs: MapObject[]) {
    if (!objs.length) return;
    let n = 0;
    useApp.getState().commit((ws) => { const p = findPlot(ws, plotId); if (p) { newMapIs3d(p); p.objects = [...(p.objects ?? []), ...objs]; n = p.objects.length; } return ws; });
    if (n > 1) useApp.setState({ compareOffer: plotId });          // N7: offer to compare them
  },
  /** T17c: map objects in a new Map of the active tab (false: the tab is full). */
  addObjectsToNewPlot(objs: MapObject[], title = ""): boolean {
    let full = false;
    useApp.getState().commit((ws) => {
      const tab = activeTab(ws);
      const at = placePlot(tab, { ...newPlot(), title, mode: "3d", objects: objs, ...newMapFields(objs[0]?.id) });   // P8: a new Map's camera / box
      if (at < 0) { full = true; return ws; }
      tab.active = at;
      return ws;
    });
    if (full) tabFullMessage();
    return !full;
  },
  /** N5: objects onto every map / 3D plot of the active tab (each plot its own copies), or onto a new
   *  map when it has none - one commit. Returns the first plot's id (null: the tab is full). */
  addObjectsToMaps(objs: MapObject[]): string | null {
    let first: string | null = null, full = false;
    useApp.getState().commit((ws) => {
      const tab = activeTab(ws);
      const maps = tab.plots.filter((p) => p.mode === "geo" || p.mode === "3d");
      if (!maps.length) {
        const np: Plot = { ...newPlot(), mode: "3d", objects: objs, ...newMapFields(objs[0]?.id) };   // P4: new maps are the 3D Map; P8: its camera / box
        const at = placePlot(tab, np);
        if (at < 0) { full = true; return ws; }
        tab.active = at;
        first = tab.plots[at].id;                    // placePlot keeps an empty plot's id when it fills it
        return ws;
      }
      maps.forEach((p, i) => {
        // a copy per plot: a borrowed attitude points at the copy in the same plot
        const ids = new Map(objs.map((o) => [o.id, i ? uid("o") : o.id]));
        const mine = objs.map((o) => ({ ...o, id: ids.get(o.id)!,
          ...(o.attitudeSource && typeof o.attitudeSource === "object" ? { attitudeSource: { object: ids.get(o.attitudeSource.object) ?? o.attitudeSource.object } } : {}) }));
        newMapIs3d(p);
        p.objects = [...(p.objects ?? []), ...mine];
      });
      first = maps[0].id;
      return ws;
    });
    if (full) tabFullMessage();
    const p = first ? findPlot(useApp.getState().ws, first) : null;
    if (p && (p.objects?.length ?? 0) > 1) useApp.setState({ compareOffer: first });   // N7: offer to compare them
    return first;
  },
  updateObject(plotId: string, id: string, patch: Partial<MapObject>) {
    useApp.getState().commit((ws) => {
      const p = findPlot(ws, plotId);
      if (p?.objects) p.objects = p.objects.map((o) => (o.id === id ? { ...o, ...patch } : o));
      // the attitude view beside it holds the same objects: one look (its colour, kind, name) in both
      const same = ws.tabs.find((tb) => tb.plots.some((x) => x.id === plotId))?.plots.filter((x) => x.id !== plotId && (x.mode === "att" || p?.mode === "att")) ?? [];
      const look = Object.fromEntries((["name", "color", "kind", "kindSet", "model"] as const).filter((k) => k in patch).map((k) => [k, patch[k]]));
      if (Object.keys(look).length) for (const q of same) if (q.objects) q.objects = q.objects.map((o) => (o.id === id ? { ...o, ...look } : o));
      return ws;
    });
  },
  removeObject(plotId: string, id: string) {
    useApp.getState().commit((ws) => {
      const p = findPlot(ws, plotId);
      if (p?.objects) p.objects = p.objects.filter((o) => o.id !== id);
      if (p) forgetObjects(p);
      return ws;
    });
  },
  /** The Map's camera (2D and 3D): on this object, or Free (null) - the bar, F, a double-click on an object,
   *  Ctrl+K and Fit all go through here. An older `camera` value is replaced. */
  setMapCamera(plotId: string, on: string | null) {
    plotActions.updatePlot(plotId, on ? { followObject: on, camera: undefined } : { followObject: null, camera: "free" });
  },
  updatePlot(plotId: string, patch: Partial<Plot>) {
    useApp.getState().commit((ws) => {
      ws.tabs.forEach((t) => t.plots.forEach((p) => { if (p.id === plotId) Object.assign(p, patch); }));
      return ws;
    });
  },
  /** the same change to several plots, one Undo step (the timeline's Trail row sets every map of the tab) */
  updatePlots(plotIds: string[], patch: Partial<Plot>) {
    useApp.getState().commit((ws) => {
      ws.tabs.forEach((t) => t.plots.forEach((p) => { if (plotIds.includes(p.id)) Object.assign(p, patch); }));
      return ws;
    });
  },
  /** T15: the video a video-mode plot plays (a new file keeps the plot's offset). */
  setVideo(plotId: string, path: string) {
    useApp.getState().commit((ws) => {
      ws.tabs.forEach((t) => t.plots.forEach((p) => {
        if (p.id === plotId) p.video = { path, offset: p.video?.offset ?? 0 };
      }));
      return ws;
    });
  },
  /** T15: data time = video time + offset. */
  setVideoOffset(plotId: string, offset: number) {
    if (!Number.isFinite(offset)) return;
    useApp.getState().commit((ws) => {
      ws.tabs.forEach((t) => t.plots.forEach((p) => {
        if (p.id === plotId && p.video) p.video = { ...p.video, offset: Math.round(offset * 1000) / 1000 };
      }));
      return ws;
    });
  },
  setPlotMode(plotId: string, mode: PlotMode) {
    useApp.getState().commit((ws) => {
      ws.tabs.forEach((t) => t.plots.forEach((p) => {
        if (p.id !== plotId) return;
        p.mode = mode;
        if (mode !== "time") dropAxisAdvice(p.id);        // "to the right axis" is about a time plot's value axis
        if (mode === "geo" && !p.xSignal && p.signals.length >= 2) {
          // longitude = the signal named lon / lng / long (else the first one); the rest are latitudes
          const nameOf = (id: string) => id.slice(id.indexOf("/") + 1);
          const lon = p.signals.find((x) => /(^|[^a-z])(lon|lng|long)/i.test(nameOf(x.sig))) ?? p.signals[0];
          p.xSignal = lon.sig;
          p.signals = p.signals.filter((x) => x !== lon);
        } else if (mode === "xy" && !p.xSignal && p.signals.length >= 2) {
          // first signal becomes X, the rest stay as Y
          p.xSignal = p.signals[0].sig;
          p.signals = p.signals.slice(1);
        } else if (mode !== "xy" && mode !== "geo" && p.xSignal) {
          // only X-Y and Map have a separate X; leaving them puts it back as the first line (XYZ: the plot's
          // signals in threes are X, Y, Z - the X-Y / map X goes first)
          if (!p.signals.some((x) => x.sig === p.xSignal)) { p.signals.unshift(newPlotSignal(p.xSignal, ws)); recolor(ws, p); }
          p.xSignal = null;
        }
      }));
      return ws;
    });
  },
  /** Map plot: choose the (first) latitude signal; further latitude tracks are added like any signal. */
  setGeoLat(plotId: string, sig: string) {
    useApp.getState().commit((ws) => {
      ws.tabs.forEach((t) => t.plots.forEach((p) => {
        if (p.id !== plotId) return;
        if (p.signals.some((s) => s.sig === sig)) return;
        if (p.signals.length) p.signals[0] = { ...p.signals[0], sig };
        else { p.signals.push(newPlotSignal(sig, ws)); recolor(ws, p); }
      }));
      return ws;
    });
  },
  updateSignal(plotId: string, sig: string, patch0: Partial<PlotSignal>) {
    const patch = chosen(patch0);
    useApp.getState().commit((ws) => {
      ws.tabs.forEach((t) => t.plots.forEach((p) => {
        if (p.id !== plotId) return;
        p.signals = p.signals.map((s) => (s.sig === sig ? { ...s, ...patch } : s));
        if (patch.colorSet === false) recolor(ws, p);         // the colour handed back to the rule
      }));
      return ws;
    });
  },
  /** D-12: with "Link plots" on, add the same signal from every open file (Q87: derived signals too). */
  addSignalLinked(sig: string, plotId?: string) {
    const st = useApp.getState();
    const peers = st.linkRuns ? peersOf(st.runs, sig) : [];
    if (!peers.length) { plotActions.addSignal(sig, plotId); return; }
    const ids = [sig, ...peers];
    st.commit((ws) => {
      const tab = activeTab(ws);
      const plot = plotId ? tab.plots.find((p) => p.id === plotId) : tab.plots[tab.active];
      if (!plot) return ws;
      for (const id of ids) if (!plot.signals.some((x) => x.sig === id)) plot.signals.push(newPlotSignal(id, ws));
      recolor(ws, plot);
      return ws;
    });
  },
  duplicateToNewPlot(plotId: string, sig: string) {
    let full = false;
    useApp.getState().commit((ws) => {
      const tab = activeTab(ws);
      const src = tab.plots.find((p) => p.id === plotId)?.signals.find((s) => s.sig === sig);
      if (!src) return ws;
      const p = newPlot();
      p.signals.push(carried(src));
      recolor(ws, p);
      const at = placePlot(tab, p);
      if (at < 0) { full = true; return ws; }
      tab.active = at;
      return ws;
    });
    if (full) tabFullMessage();
  },
  moveSignal(plotId: string, sig: string, dir: -1 | 1) {
    useApp.getState().commit((ws) => {
      ws.tabs.forEach((t) => t.plots.forEach((p) => {
        if (p.id !== plotId) return;
        const i = p.signals.findIndex((s) => s.sig === sig), j = i + dir;
        if (i < 0 || j < 0 || j >= p.signals.length) return;
        [p.signals[i], p.signals[j]] = [p.signals[j], p.signals[i]];
      }));
      return ws;
    });
  },
  /** Drag a chip: reorder inside a plot (before `beforeSig`) or move / copy to another plot. */
  /** A legend chip's line to another plot - on this tab or any other (the chip's Move to / Copy to) - moved, or
   *  copied with `copy` (Ctrl while dropping); placed before `beforeSig`, else last. */
  dropSignal(fromPlot: string, sig: string, toPlot: string, beforeSig: string | null, copy: boolean) {
    useApp.getState().commit((ws) => {
      const all = ws.tabs.flatMap((t) => t.plots);
      const src = all.find((p) => p.id === fromPlot), dst = all.find((p) => p.id === toPlot);
      if (!src || !dst) return ws;
      const item = src.signals.find((s) => s.sig === sig);
      if (!item) return ws;
      if (!copy || src === dst) src.signals = src.signals.filter((s) => s.sig !== sig);
      if (src !== dst && dst.signals.some((s) => s.sig === sig)) return ws;
      const at = beforeSig ? dst.signals.findIndex((s) => s.sig === beforeSig) : -1;
      if (at >= 0) dst.signals.splice(at, 0, carried(item)); else dst.signals.push(carried(item));
      recolor(ws, src, dst);
      return ws;
    });
  },
  setAsX(plotId: string, sig: string) {
    const st = useApp.getState();
    // a state / text signal is codes: they would be numbers on an axis that mean nothing
    if (st.runs.flatMap((r) => r.signals).find((x) => x.id === sig)?.labels) {
      st.toast({ kind: "info", text: translate(st.lang, "xNotState") });
      return;
    }
    useApp.getState().commit((ws) => {
      ws.tabs.forEach((t) => t.plots.forEach((p) => {
        if (p.id !== plotId) return;
        p.mode = "xy"; p.xSignal = sig;
        p.signals = p.signals.filter((s) => s.sig !== sig);
        recolor(ws, p);
      }));
      return ws;
    });
  },
  clearPlot(plotId: string) {
    useApp.getState().commit((ws) => {
      ws.tabs.forEach((t) => t.plots.forEach((p) => { if (p.id === plotId) emptyPlot(p); }));
      return ws;
    });
  },
  /** LY4: several plots emptied at once (the selected ones) - one Undo */
  clearPlots(plotIds: string[]) {
    useApp.getState().commit((ws) => {
      ws.tabs.forEach((t) => t.plots.forEach((p) => { if (plotIds.includes(p.id)) emptyPlot(p); }));
      return ws;
    });
  },
  /** LY3: the lines of one recording (its run ids: a joined recording's members too) out of one plot - one Undo */
  /** ANB F13: *Add the same signal from ▸ <recording>* - each pair's second signal beside its first in this plot, drawn
   *  like it (peers.ts newSignalLike); the colour rule then colours by recording by itself. One Undo. */
  addSameFrom(plotId: string, pairs: [string, string][]) {
    if (!pairs.length) return;
    useApp.getState().commit((ws) => {
      const p = findPlot(ws, plotId);
      if (!p) return ws;
      for (const [src, id] of pairs) {
        const at = p.signals.findIndex((s) => s.sig === src);
        if (at < 0 || p.signals.some((s) => s.sig === id)) continue;
        // after the source and the lines added beside it already (B, C after A, in the menu's order)
        let k = at + 1;
        while (k < p.signals.length && pairs.some(([s2, id2]) => s2 === src && id2 === p.signals[k].sig)) k++;
        p.signals.splice(k, 0, newSignalLike(p.signals[at], id, ws));
      }
      recolor(ws, p);
      return ws;
    });
  },
  removeRecordingFromPlot(plotId: string, runIds: string[]) {
    const goes = (sig: string) => runIds.some((r) => sig.startsWith(`${r}/`));
    useApp.getState().commit((ws) => {
      ws.tabs.forEach((t) => t.plots.forEach((p) => {
        if (p.id !== plotId) return;
        p.signals = p.signals.filter((s) => !goes(s.sig));
        recolor(ws, p);
      }));
      return ws;
    });
    const sel = useApp.getState().selected;
    if (sel && sel.plotId === plotId && goes(sel.sig)) useApp.setState({ selected: null });
  },
  /** LY4 (audit, 2026-12-16): *Show B instead of A* - every line (and lane, and X axis) of recording `from` in these plots
   *  (a tab's, or one plot) becomes the same signal of recording `to` (sameSignalKey: the name without the file and a
   *  unit after it); a signal `to` does not have stays `from`'s. A line already there is not drawn twice. Colours by the
   *  rule; one Undo. Returns how many were swapped and how many stayed. */
  showRecordingInstead(plotIds: string[], from: string, to: string): { swapped: number; kept: number } {
    const runs = useApp.getState().runs;
    const recTo = listRecordings(runs).find((r) => r.id === to);
    const out = { swapped: 0, kept: 0 };
    if (!recTo || from === to) return out;
    const inTo = new Map<string, string>();
    for (const rid of recTo.runIds) for (const x of runs.find((r) => r.id === rid)?.signals ?? []) if (!inTo.has(sameSignalKey(x.id))) inTo.set(sameSignalKey(x.id), x.id);
    const swap = (sig: string): string | null | undefined => (recordingOf(runs, sig) !== from ? undefined : inTo.get(sameSignalKey(sig)) ?? null);
    for (const t of useApp.getState().ws.tabs) for (const p of t.plots) if (plotIds.includes(p.id))
      for (const sig of [...p.signals.map((s) => s.sig), ...(p.xSignal ? [p.xSignal] : [])]) { const c = swap(sig); if (c) out.swapped++; else if (c === null) out.kept++; }
    if (!out.swapped) return out;
    useApp.getState().commit((ws) => {
      ws.tabs.forEach((t) => t.plots.forEach((p) => {
        if (!plotIds.includes(p.id)) return;
        let changed = false;
        const lines: PlotSignal[] = [];
        for (const s of p.signals) {
          const c = swap(s.sig);
          if (!c) { lines.push(s); continue; }
          changed = true;
          if (!p.signals.some((x) => x.sig === c && !!x.state === !!s.state) && !lines.some((x) => x.sig === c)) lines.push({ ...s, sig: c });
        }
        const cx = p.xSignal ? swap(p.xSignal) : undefined;
        if (cx) { p.xSignal = cx; changed = true; }
        if (changed) { p.signals = lines; recolor(ws, p); }
      }));
      return ws;
    });
    return out;
  },
  /** Empty the plots of this tab (files stay open). Undoable - the toast says so and offers it,
   *  which is what tells it apart from "Clear everything" in the TopBar. */
  clearAllPlots() {
    const st = useApp.getState();
    st.commit((ws) => { const t = activeTab(ws); t.plots.forEach(emptyPlot); return ws; });
    st.toast({ kind: "info", text: translate(st.lang, "plotsCleared"),
      action: { label: translate(st.lang, "undo"), run: () => useApp.getState().undo() }, undoesWs: true });
  },
  /** Take the 3D view away: its objects and 3D settings go, the plot is an empty time plot again (Undo brings it back). */
  remove3d(plotId: string) {
    useApp.getState().commit((ws) => {
      ws.tabs.forEach((t) => t.plots.forEach((p) => { if (p.id === plotId) { emptyPlot(p); p.mode = "time"; } }));
      return ws;
    });
  },
  removeRunSignals(runId: string) { plotActions.removeSignalRefs((sig) => sig.startsWith(`${runId}/`)); },
  removeSignalRefs(match: (sig: string) => boolean) {
    useApp.getState().commit((ws) => {
      ws.tabs.forEach((t) => t.plots.forEach((p) => {
        const n = p.signals.length;
        p.signals = p.signals.filter((s) => !match(s.sig));
        if (p.signals.length !== n) recolor(ws, p);
        if (p.xSignal && match(p.xSignal)) p.xSignal = null;
        if (t.sharedStates) t.sharedStates = t.sharedStates.filter((x) => !match(x));
        // an object without its position goes; a lost optional signal just goes from it
        if (p.objects) {
          p.objects = p.objects.filter((o) => !match(o.lat) && !match(o.lon)).map((o) => {
            const c = { ...o };
            for (const k of ["alt", "yaw", "pitch", "roll", "qw", "qx", "qy", "qz"] as const) if (c[k] && match(c[k]!)) c[k] = null;
            return c;
          });
          forgetObjects(p);
        }
      }));
      // 1.40: lanes shown on every plot, and a closed file's byte streams (the Messages page listed them still)
      if (ws.globalStates) ws.globalStates = ws.globalStates.filter((x) => !match(x));
      if (ws.messageStreams) ws.messageStreams = ws.messageStreams.filter((m) => !m.sources.some(match) && !(m.dir && match(m.dir)));
      return ws;
    });
  },
  /** Where a state lane is shown: this plot only, every time plot of the tab, every time plot of
   *  every tab - or nowhere (`null`: off the plot it was on, out of the tab's and the global lanes).
   *  One place at a time, so a lane is never listed twice; one undo step. */
  setLaneScope(plotId: string, sig: string, scope: "plot" | "tab" | "all" | null) {
    useApp.getState().commit((ws) => {
      const tab = ws.tabs.find((t) => t.plots.some((p) => p.id === plotId));
      const plot = tab?.plots.find((p) => p.id === plotId);
      if (!tab || !plot) return ws;
      ws.globalStates = (ws.globalStates ?? []).filter((x) => x !== sig);
      const drop = (t: Tab) => { t.sharedStates = (t.sharedStates ?? []).filter((x) => x !== sig); };
      if (scope === "all") ws.tabs.forEach(drop); else drop(tab);
      const own = plot.signals.find((s) => s.sig === sig);
      if (scope === "plot") {
        if (own) own.state = true; else plot.signals.push({ ...newPlotSignal(sig, ws), state: true });
      } else if (own?.state) {
        plot.signals = plot.signals.filter((s) => s !== own);     // shown by the wider scope now
      }
      if (scope === "tab") tab.sharedStates = [...(tab.sharedStates ?? []), sig];
      if (scope === "all") ws.globalStates = [...ws.globalStates, sig];
      return ws;
    });
  },
  /** RP10 (owner, 2026-12-10): the active tab's states strip - another state on it (flight mode, control mode...) */
  addTabLane(sig: string) {
    plotActions.addTabLanes([sig]);
  },
  /** MR5: several states onto the active tab's strip at once - a lane for each, in order, one Undo step */
  addTabLanes(sigs: string[]) {
    useApp.getState().commit((ws) => {
      const tab = activeTab(ws);
      if (!tab) return ws;
      const have = new Set([...(tab.sharedStates ?? []), ...(ws.globalStates ?? [])]);
      const add = [...new Set(sigs)].filter((s) => !have.has(s));
      if (add.length) tab.sharedStates = [...(tab.sharedStates ?? []), ...add];
      return ws;
    });
  },
  /** RP10: a lane of the strip one place up (-1) or down (+1) */
  moveTabLane(sig: string, by: -1 | 1) {
    useApp.getState().commit((ws) => {
      const tab = activeTab(ws);
      const l = [...(tab?.sharedStates ?? [])], i = l.indexOf(sig), j = i + by;
      if (!tab || i < 0 || j < 0 || j >= l.length) return ws;
      [l[i], l[j]] = [l[j], l[i]];
      tab.sharedStates = l;
      return ws;
    });
  },
  /** RP10: the active tab's strip onto another tab (its id) or every tab (null) - added to what each shows, in order */
  copyTabLanes(to: string | null) {
    useApp.getState().commit((ws) => {
      const from = activeTab(ws);
      const lanes = from?.sharedStates ?? [];
      if (!lanes.length) return ws;
      for (const t of ws.tabs) if (t !== from && (to === null || t.id === to)) t.sharedStates = [...new Set([...(t.sharedStates ?? []), ...lanes])];
      return ws;
    });
  },
  /** "Always as a state" for a signal NAME (every file): every plot showing it follows at once,
   *  and every later add of it is a lane (newPlotSignal). */
  setAlwaysState(sig: string, on: boolean) {
    const name = sig.slice(sig.indexOf("/") + 1);
    useApp.getState().commit((ws) => {
      ws.stateNames = { ...(ws.stateNames ?? {}), [name]: on };
      for (const t of ws.tabs) for (const p of t.plots) for (const s of p.signals) {
        if (s.sig.slice(s.sig.indexOf("/") + 1) === name) s.state = on || undefined;
      }
      return ws;
    });
  },
  /** N3: the Settings' width and style given to every line of every open plot (not state lanes) - one
   *  commit, a message says how many changed. Solid clears a style set by hand (a setpoint dashes again). */
  applyLineDefaults() {
    const st = useApp.getState();
    const w = st.lineWidth, want = st.lineStyle === "solid" ? undefined : st.lineStyle;
    const differs = (s: PlotSignal) => !s.state && (s.width !== w || s.lineStyle !== want || s.dash !== undefined);
    const n = st.ws.tabs.reduce((k, tb) => k + tb.plots.reduce((m, p) => m + p.signals.filter(differs).length, 0), 0);
    if (n) st.commit((ws) => {
      for (const tb of ws.tabs) for (const p of tb.plots) for (const s of p.signals) {
        if (!differs(s)) continue;
        s.width = w;
        if (want) s.lineStyle = want; else delete s.lineStyle;
        delete s.dash;
      }
      return ws;
    });
    const L = useApp.getState().lang;
    useApp.getState().toast(n ? { kind: "info", text: translate(L, "setLinesApplied", { n }), undoesWs: true,
      action: { label: translate(L, "undo"), run: () => useApp.getState().undo() } } : { kind: "info", text: translate(L, "setLinesNone") });
  },
  /** N4: one look (colour or palette, width, line style) on these lines - one Undo step, said in a toast. */
  styleLines(targets: LineRef[], look: LineLook) {
    const st = useApp.getState();
    const n = applyLook(clone(st.ws), targets, look).changed;
    if (n) st.commit((ws) => applyLook(ws, targets, look).ws);
    const L = useApp.getState().lang;
    useApp.getState().toast(n ? { kind: "info", text: translate(L, "styleApplied", { n }), undoesWs: true,
      action: { label: translate(L, "undo"), run: () => useApp.getState().undo() } } : { kind: "info", text: translate(L, "styleNone") });
    return n;
  },
  /** N7: a new time tab with these plots (a plot per entry, up to 6), linked in time; one commit. */
  plotsInNewTab(plots: { title: string; ids: string[] }[], name: string) {
    plotActions.plotTabs([{ name, plots }]);
  },
  /** L8: new time tabs, one commit (one Undo). A tab with more plots than fit (MAX_PLOTS, in whole rows of
   *  `cols`) goes on in "name (2)"...; a plot with more than PLOT_SIGNALS signals keeps the first ones and the
   *  toast says what was left out - nothing is dropped silently. Returns the number of tabs made. */
  plotTabs(tabs: { name: string; plots: { title: string; ids: string[]; mode?: PlotMode; extra?: Partial<Plot> }[]; cols?: number;
    /** state signals drawn as a lane on every time plot of the tab (MSG7: which message passed when) */
    lanes?: string[];
    /** how a signal is drawn in these tabs (by its id): a comparison names each line by its object and
     *  gives it the object's colour in every plot - absent: the signal's own name, colours in order */
    look?: Record<string, Partial<Pick<PlotSignal, "label" | "color" | "lineStyle">>>;
    /** WA-6: the step of a run's check the tab shows */
    check?: Tab["check"];
    /** the first plots alone are drawn until the others are asked for */
    fold?: number }[],
    /** the person is not taken off the tab they are on (a run's check makes its tabs behind its map) */
    stay = false): number {
    const PLOT_SIGNALS = 10;
    const left: string[] = [];
    let made = 0;
    useApp.getState().commit((ws) => {
      let first: string | null = null;
      // UR10: the workspace is just the empty starting tab - the new tabs take its place (as a template's do), not
      // an empty "Tab 1" left before them (the serial-link example)
      const emptyStart = ws.tabs.length === 1 && ws.tabs[0].plots.every((p) => !p.signals.length && !p.objects?.length);
      for (const tb of tabs) {
        const list = tb.plots.filter((p) => p.ids.length);
        if (!list.length) continue;
        const cols = Math.max(1, Math.min(tb.cols ?? (list.length > 3 ? 2 : 1), MAX_PLOTS));
        const per = Math.max(cols, Math.floor(MAX_PLOTS / cols) * cols);
        for (let k = 0; k * per < list.length; k++) {
          const ps: Plot[] = list.slice(k * per, (k + 1) * per).map((x) => {
            const p: Plot = { id: uid("p"), title: x.title, signals: [], ...(x.mode ? { mode: x.mode } : {}), ...x.extra };
            if (x.ids.length > PLOT_SIGNALS) left.push(`${x.title} (${x.ids.length - PLOT_SIGNALS})`);
            x.ids.slice(0, PLOT_SIGNALS).forEach((id) => {
              const look = tb.look?.[id];       // a look's colour has a meaning (the object's): kept by the rule
              p.signals.push(look ? { ...newPlotSignal(id, ws), ...look, ...(look.color ? { colorSet: true } : {}) } : newPlotSignal(id, ws));
            });
            recolor(ws, p);
            return p;
          });
          const tab: Tab = { id: uid("t"), name: k ? `${tb.name} (${k + 1})` : tb.name, rows: Math.ceil(ps.length / cols), cols, plots: ps, active: 0, linkX: true,
            ...(tb.lanes?.length ? { sharedStates: tb.lanes } : {}), ...(tb.check ? { check: tb.check } : {}), ...(tb.fold && !k && tb.fold < ps.length ? { fold: tb.fold } : {}) };
          ws.tabs.push(tab);
          first ??= tab.id;
          made++;
        }
      }
      if (first) {
        if (emptyStart) ws.tabs = ws.tabs.slice(1);
        if (!stay || !ws.tabs.some((x) => x.id === ws.activeTab)) ws.activeTab = first;
      }
      return ws;
    });
    if (left.length) useApp.getState().toast({ kind: "info", text: translate(useApp.getState().lang, "tabsLeftOut", { n: PLOT_SIGNALS, list: left.join(", ") }) });
    return made;
  },
  /** N7: the primary and the secondary object of a map / 3D plot - and of the tab's other maps and 3D
   *  views (their own copies of the same objects, found by their latitude signal); one commit. */
  setObjectPair(plotId: string, primary: string | null, secondary: string | null) {
    useApp.getState().commit((ws) => {
      const tab = ws.tabs.find((t) => t.plots.some((p) => p.id === plotId));
      const src = tab?.plots.find((p) => p.id === plotId);
      if (!tab || !src) return ws;
      const latOf = (id: string | null) => src.objects?.find((o) => o.id === id)?.lat;
      const pl = latOf(primary), sl = latOf(secondary);
      for (const p of tab.plots) {
        if (p.mode !== "geo" && p.mode !== "3d") continue;
        const find = (lat?: string) => (lat ? p.objects?.find((o) => o.lat === lat)?.id ?? null : null);
        const pr = p.id === plotId ? primary : find(pl), se = p.id === plotId ? secondary : find(sl);
        if (!pr && p.id !== plotId) continue;
        p.primaryObject = pr;
        const rest = (p.relatedObjects ?? []).filter((x) => x !== pr && x !== se);
        p.relatedObjects = se ? [se, ...rest].slice(0, 2) : rest;
        if (se) delete p.alone; else p.alone = true;
        if (p.mode === "3d" && p.followObject) p.followObject = pr;   // a 3D camera on the primary moves with it
      }
      return ws;
    });
  },
  /** P (owner, 2026-11-16): a plot per commanded / measured pair of a file (or of every open file) in a new tab,
   *  the measured value first, the setpoint dashed by itself (desired.ts); one Undo. None found: said, no step. */
  plotSetpointPairs(runId?: string): number {
    const st = useApp.getState();
    const files = st.runs.filter((r) => r.format !== "derived" && (!runId || r.id === runId));
    const pairs = setpointPairs(files.flatMap((r) => r.signals.map((s) => s.id)));
    const t = (k: Parameters<typeof translate>[1], v?: Record<string, string | number>) => translate(st.lang, k, v);
    if (!pairs.length) {
      st.toast({ kind: "info", text: t("spPairsNone", { what: files.length === 1 ? files[0].name : t("spPairsAll") }) });
      return 0;
    }
    plotActions.plotTabs([{ name: t("spPairsTab"), plots: pairs.map((p) => ({ title: signalName(st.runs, p.measured), ids: [p.measured, p.setpoint] })) }]);
    return pairs.length;
  },
  /** A new tab with one plot of these signals (health check, log panel). */
  plotSignalsInNewTab(ids: string[], title: string) {
    const st = useApp.getState();
    st.commit((ws) => {
      const p: Plot = { id: uid("p"), title, signals: [] };
      ids.slice(0, 10).forEach((id) => p.signals.push(newPlotSignal(id, ws)));
      recolor(ws, p);
      const tab: Tab = { id: uid("t"), name: title, rows: 1, cols: 1, plots: [p], active: 0, linkX: true };
      ws.tabs.push(tab);
      ws.activeTab = tab.id;
      return ws;
    });
  },
};
