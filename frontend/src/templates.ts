import { setpointPairs } from "./desired";
import { focusWhereNext } from "./focusNext";
import { adoptShapes, shapesOf } from "./conditions";
import type { KeptShape } from "./store/model";
import { acrossFiles, bringInputs, captureInputs, plainChange, sameChange, slotTime } from "./templateInputs";
import { preloadMap } from "./mapPreload";
import { api, type RunInfo, type Template, type SignalTransform, type TplMade, type TplObject, type TplObjectRole, type TplPlot, type TplRefs, type TplSlot, type TplTab } from "./api";
import { findDerived } from "./peers";
import { docOf } from "./reportDoc";
import { activeTab, colorAllocator, colorLines, coveredCells, fileLabel, fileMark, keepsColour, newPlotSignal, TRACE_COLORS, uid, useApp, type Condition, type GlanceItem, type MapObject, type MoreTabs, type ObjectKind, type Plot, type PlotSignal, type Tab } from "./store";
import { translate } from "./i18n";
import { detectObjects, type Candidate } from "./objectDetect";
import { addedSummary } from "./objectAdd";
import { isMapPlot, trackOfClass } from "./mapObjects";
import { mergeProfile, profileOf } from "./store/actions/profile";   // D14
import { usedAssets } from "./reportPaste";
import { applyTemplateDecodings, decodingOf } from "./messages";
import { listRecordings } from "./recordings";
import { recordingTag, type RecordingChoice } from "./whichRecordings";

const OBJ_ROLES: TplObjectRole[] = ["lat", "lon", "alt", "yaw", "pitch", "roll", "qw", "qx", "qy", "qz"];

/* ============================================================================ templates
   A template is a set of tabs; each plotted signal is stored by NAME together with the file SLOT it
   comes from ("File", or e.g. "Autopilot log" + "Telemetry"). Opening a template gives every slot an
   open file - suggested automatically from how many of the slot's signals each file has - or "all
   files that fit" (to overlay them). A template may include other templates by reference: a
   collection, which opens all their tabs (slots with the same id are the same file). */

/** FI 3: a plot's settings a template keeps as they are (a histogram's bins, the contours' bands, a spectrogram's top,
 *  the axes' limits, the legend's place; what a map's Tools draw on it) - only those set, so an older template and its plots stay as they were. */
const OWN = ["byRecording", "histBins", "histNorm", "contourLevels", "specFmax", "xlim", "legend", "legendW", "rowSpan", "colSpan",   // LY4: spans
  "relief", "curtain", "attitudeTrack", "comesDown", "partsStill", "relLines", "relHidden", "relFolded", "errorSurface", "showProfile", "showReadout", "flightData", "relView", "alone", "showEvents", "display", "mapUp", "xyzEqual", "xyzFlipZ", "ownBand", "clean", "showNames", "showRings"] as const;
type Own = Pick<Plot, (typeof OWN)[number]>;
function ownSettings(p: Partial<Record<(typeof OWN)[number], unknown>>): Own {
  return Object.fromEntries(OWN.filter((k) => p[k] !== undefined && p[k] !== null).map((k) => [k, p[k]])) as Own;
}

/** An object of a map in its template is known by its key in the plot ("o1", "o2"...): ids are of the session, two names may be one. */
const keyIn = (p: Plot, id?: string | null): string | undefined => { const k = (p.objects ?? []).findIndex((o) => o.id === id); return k < 0 ? undefined : `o${k + 1}`; };
function linksOf(p: Plot, o: MapObject): Pick<TplObject, "key" | "aimFrom" | "attitudeFrom"> {
  const aimFrom = keyIn(p, o.aimFrom), attitudeFrom = o.attitudeSource && typeof o.attitudeSource === "object" ? keyIn(p, o.attitudeSource.object) : undefined;
  return { key: keyIn(p, o.id), ...(aimFrom ? { aimFrom } : {}), ...(attitudeFrom ? { attitudeFrom } : {}) };
}
/** What the map compares and follows, by those keys. */
function refsOf(p: Plot): { refs?: TplRefs } {
  const primary = keyIn(p, p.primaryObject), follow = keyIn(p, p.followObject);
  const related = (p.relatedObjects ?? []).map((id) => keyIn(p, id)).filter((k): k is string => !!k);
  const refs: TplRefs = { ...(primary ? { primary } : {}), ...(related.length ? { related } : {}), ...(follow ? { follow } : {}),
    ...(p.objects?.length && p.camera ? { camera: p.camera } : {}), ...(p.relPlace ? { place: p.relPlace } : {}) };
  return Object.keys(refs).length ? { refs } : {};
}

export const ALL = "*all";                  // slot binding: every open file that has the signal
const nameOf = (sig: string) => sig.slice(sig.indexOf("/") + 1);
const runOf = (sig: string) => sig.slice(0, sig.indexOf("/"));

/* Matching names, choosing files for slots, how well files fit and a template's tabs with real
   signal ids are in the backend (svcore/templates.py, /api/templates/*): one implementation for
   the UI and the command line (batch reports). This file keeps what only the UI does: capturing
   tabs as a template, the structure helpers the dialogs show, the generators, and turning the
   resolved tabs into workspace tabs. */
const bare = (n: string) => n.replace(/ \[[^\]]*\]$/, "").replace(/^([^.[]+)\[\d+\]\./, "$1.");   // generator "compare" only

/** "@key" -> its translation (built-in templates' texts), anything else as it is. */
export function tx(s: string | undefined, lang = useApp.getState().lang): string {
  if (!s) return "";
  if (s.startsWith("@")) return translate(lang, s.slice(1) as "tplApAtt");
  // T51: the built-in templates' names and tab names ("ArduPilot · Attitude") in Hebrew, part by part;
  // a user's own names are not in the table and stay as typed
  if (lang === "he") return s.split(" · ").map((part) => BUILTIN_HE[part] ?? part).join(" · ");
  return s;
}

/** D14: how an at-a-glance number is named - the profile's label ("@key" translated), else "max Engine.Temp". */
export function glanceLabel(g: GlanceItem, lang = useApp.getState().lang): string {
  if (g.label) return tx(g.label, lang);
  return translate(lang, "glItem", { stat: translate(lang, `glStat_${g.stat}` as "glStat_max"), name: g.name.split("|")[0] });
}

const BUILTIN_HE: Record<string, string> = {
  "Quick look": "מבט מהיר", "Compare open files": "השוואת הקבצים הפתוחים", "Position on the map": "מיקום במפה",
  "Full review": "סקירה מלאה", "Full comparison": "השוואה מלאה", "Attitude": "זוויות", "Rates (PID)": "קצבים (PID)",
  "Rates": "קצבים", "Vibration": "רעידות", "Battery & power": "סוללה והספק", "Battery": "סוללה", "Motors & RC": "מנועים ו־RC",
  "Motors": "מנועים", "Altitude": "גובה", "Navigation (L1)": "ניווט (L1)", "Position controller": "בקר מיקום",
  "Guidance loops": "חוגי הנחיה", "Flight on the map": "הטיסה במפה", "Flight": "טיסה",
  "Battery & GPS": "סוללה ו־GPS", "Radio link": "קשר רדיו", "Autopilot log vs telemetry": "לוג הטייס מול טלמטריה",
  "Attitude & altitude": "זוויות וגובה", "Battery, GPS & link": "סוללה, GPS וקשר",
  "Map": "מפה", "3D": "תלת־ממד",
  // C1: the generic built-ins and the tabs they had in English in the Hebrew UI
  "Command and response": "פקודה ותגובה", "Actuator effort and saturation": "מאמץ המפעילים ורוויה",
  "Frequency content": "תוכן התדרים", "Step response": "תגובת מדרגה", "Many runs as an envelope": "ריצות רבות כמעטפת",
  "Filters": "מסננים", "Filter review": "סקירת המסננים", "Vehicle": "כלי",
};

/* --------------------------------------------------------------- capture from the workspace */
/** A tab's name for a template: its own name; if it never got one, what it shows (the first plot
 *  titles, else the first signals), so a template is not saved as "Tab 1". */
export function suggestTabName(tab: Tab, index: number, lang = useApp.getState().lang): string {
  const own = (tab.name || "").trim();
  if (own) return own;
  const titles = tab.plots.map((p) => (p.title || "").trim()).filter(Boolean);
  if (titles.length) return titles.slice(0, 2).join(", ") + (titles.length > 2 ? "…" : "");
  const sigs = Array.from(new Set(tab.plots.flatMap((p) => p.signals.map((x) => (x.label || nameOf(x.sig)).replace(/ \[[^\]]*\]$/, "")))));
  if (sigs.length) return sigs.slice(0, 2).join(", ") + (sigs.length > 2 ? "…" : "");
  const objs = Array.from(new Set(tab.plots.flatMap((p) => (p.objects ?? []).map((o) => o.name))));
  if (objs.length) return objs.slice(0, 2).join(", ") + (objs.length > 2 ? "…" : "");
  return `${translate(lang, "tab")} ${index + 1}`;
}

/** Tabs of the workspace -> a template. Each file used becomes a slot (one file: a single slot
 *  "File"), so the template can later be given other files of the same kind. US-1: a made signal on a plot goes as
 *  its recipe (`made`: the operation and its inputs by name), made again where the template opens; one without a
 *  recipe (a Python signal, an input from a file the template does not use) is left out and counted (`skipped`). */
export function templateFromTabs(tabs: Tab[], name: string): { template: Template; skipped: number; slotRuns: Record<string, string> } {
  const st = useApp.getState();
  const used: string[] = [];
  let skipped = 0;
  const drv = st.runs.find((r) => r.format === "derived");
  const recipeOf = (id: string) => { const d = drv?.signals.find((x) => x.id === id); return d?.op && d.sources?.length ? d : null; };
  // the files a made signal reads are files the template uses (its inputs' slots)
  const note = (sig: string, depth = 0): void => {
    const r = runOf(sig);
    if (r !== "derived") { if (!used.includes(r)) used.push(r); return; }
    if (depth < 20) recipeOf(sig)?.sources!.forEach((x) => note(x, depth + 1));
  };
  tabs.forEach((t) => t.plots.forEach((p) => {
    p.signals.forEach((s) => note(s.sig)); if (p.xSignal) note(p.xSignal);
    (p.objects ?? []).forEach((o) => [...OBJ_ROLES.map((k) => o[k]), ...(o.vel ?? []), o.vecN, o.vecE, o.trackColor && o.trackColor !== "object" ? o.colorSig : null].forEach((s) => { if (s) note(s); }));
  }));
  tabs.forEach((t) => (t.sharedStates ?? []).forEach(note));
  const slotOf = new Map<string, string>();
  const slots: TplSlot[] = used.map((rid, i) => {
    const run = st.runs.find((r) => r.id === rid);
    const id = used.length === 1 ? "main" : `f${i + 1}`;
    slotOf.set(rid, id);
    // named after its file, and remembers it: opening the template later finds the same file by name
    const file = run ? baseName(run.path) : undefined;
    return { id, name: file ?? fileLabel(st.runs, rid), formats: run ? [run.format] : undefined,
      ...(file ? { file } : {}), ...(run && !run.copy ? { path: run.path } : {}), ...slotTime(run) };
  });
  if (!slots.length) slots.push({ id: "main", name: "@tplSlotFile" });
  const keep = (sig: string) => { if (runOf(sig) === "derived") { skipped++; return false; } return true; };
  // US-1: the made signals on the plots as recipes, an input before the signal made from it
  const made: TplMade[] = [], read = new Set<string>();       // read: the files' signals the recipes are made from
  const recipe = (id: string, depth = 0): string | null => {
    const d = recipeOf(id);
    if (!d || depth > 20) return null;
    if (made.some((m) => m.name === d.name)) return d.name;
    const sources: TplMade["sources"] = [];
    for (const x of d.sources!) {
      if (runOf(x) === "derived") { const n = recipe(x, depth + 1); if (!n) return null; sources.push({ name: n, made: true }); }
      else { sources.push({ name: nameOf(x), slot: slotOf.get(runOf(x)) }); read.add(x); }
    }
    made.push({ name: d.name, op: d.op!, ...(d.params && Object.keys(d.params).length ? { params: d.params } : {}), ...(d.unit ? { unit: d.unit } : {}),
      ...((tf) => (tf ? { transform: tf } : {}))(plainChange((d as { transform?: SignalTransform }).transform)), sources });
    return d.name;
  };
  const madeLines = (p: Plot): NonNullable<TplPlot["made"]> => p.signals.flatMap((s, at) => {
    if (runOf(s.sig) !== "derived") return [];
    const name = recipe(s.sig);
    if (!name) { skipped++; return []; }
    return [{ name, at, color: s.color, width: s.width, scale: s.scale, offset: s.offset, state: s.state, tOffset: s.tOffset, label: s.label,
      ...(s.limits ? { limits: s.limits } : {}), ...(s.axis === "right" ? { axis: "right" as const } : {}), ...(s.lineStyle ? { lineStyle: s.lineStyle } : {}) }];
  });
  const tplTabs: TplTab[] = tabs.map((tab, k) => ({
    name: suggestTabName(tab, st.ws.tabs.indexOf(tab) >= 0 ? st.ws.tabs.indexOf(tab) : k, st.lang), rows: tab.rows, cols: tab.cols, rowSizes: tab.rowSizes, colSizes: tab.colSizes,
    linkX: tab.linkX, linkY: tab.linkY, ...(tab.runLine ? { runLine: tab.runLine } : {}),
    ...(tab.sharedStates?.length ? { lanes: tab.sharedStates.filter(keep).map((id) => ({ name: nameOf(id), slot: slotOf.get(runOf(id)) })) } : {}),
    plots: tab.plots.map((p, k): TplPlot => (coveredCells(tab).has(k) ? { title: "", signals: [], cover: true } : {   // LY4: a cell under a span
      ...(!p.signals.length && !p.objects?.length && !p.xSignal ? { empty: true } : {}),
      title: p.title, mode: p.mode, ...((x): Pick<TplPlot, "xSignal" | "xSlot" | "xMade"> => {
        if (!x) return { xSignal: null };
        if (runOf(x) !== "derived") return { xSignal: nameOf(x), xSlot: slotOf.get(runOf(x)) };
        const n = recipe(x);                               // (X of an X-Y plot may be a made signal too)
        if (!n) skipped++;
        return { xSignal: null, ...(n ? { xMade: n } : {}) };
      })(p.xSignal), xyAlign: p.xyAlign, fftWindow: p.fftWindow, fftMethod: p.fftMethod,
      fftLog: p.fftLog, fftFilters: p.fftFilters, specN: p.specN, caption: p.caption, ylim: p.ylim ?? null,
      // MT1 / N5: the map's trail; N11: the attitude view's camera
      ...(p.tail !== undefined && p.tail !== null ? { tail: p.tail } : {}), ...(p.tailGhost ? { tailGhost: true } : {}),
      ...(p.attAz !== undefined ? { attAz: p.attAz } : {}), ...(p.attEl !== undefined ? { attEl: p.attEl } : {}), ...(p.attRelative ? { attRelative: true } : {}),
      // FI 3: the plot's own settings - optional, an older template has none; the order marks' speed signal by name
      ...ownSettings(p),
      ...(p.fftOrders && keep(p.fftOrders.sig) ? { fftOrders: { name: nameOf(p.fftOrders.sig), slot: slotOf.get(runOf(p.fftOrders.sig)), unit: p.fftOrders.unit,
        ...(p.fftOrders.blades ? { blades: p.fftOrders.blades } : {}) } } : {}),
      ...((ml) => (ml.length ? { made: ml } : {}))(madeLines(p)),
      signals: p.signals.filter((s) => runOf(s.sig) !== "derived").map((s) => ({ name: nameOf(s.sig), slot: slotOf.get(runOf(s.sig)), color: s.color,
        width: s.width, scale: s.scale, offset: s.offset, state: s.state, tOffset: s.tOffset, label: s.label,
        ...(s.limits ? { limits: s.limits } : {}), ...(s.axis === "right" ? { axis: "right" as const } : {}), ...(s.lineStyle ? { lineStyle: s.lineStyle } : {}) })),
      ...refsOf(p),
      ...(p.objects?.length ? { objects: p.objects.map((o): TplObject => ({
        name: o.name, kind: o.kind, color: o.color, angleUnit: o.angleUnit, altRef: o.altRef, trail: o.trail, size: o.size,
        ...(o.altGuess ? { altGuess: true as const } : {}), ...(o.cls ? { cls: o.cls } : {}), ...(o.track ? { track: o.track } : {}), ...(o.aim ? { aim: o.aim } : {}), ...(o.kindSet ? { kindSet: true } : {}),
        ...((o.trackColor === "state" || o.trackColor === "value") && o.colorSig && keep(o.colorSig)
          ? { trackColor: o.trackColor, colorSig: { name: nameOf(o.colorSig), slot: slotOf.get(runOf(o.colorSig)) } } : {}),
        ...(o.hidden ? { hidden: true } : {}), ...(o.model ? { model: o.model } : {}),
        ...(o.vel?.[0] && o.vel[1] && keep(o.vel[0]) && keep(o.vel[1]) ? { vel: o.vel.map((s) => (s && runOf(s) !== "derived" ? { name: nameOf(s), slot: slotOf.get(runOf(s)) } : null)) } : {}),
        ...(o.vecN && o.vecE && keep(o.vecN) && keep(o.vecE) ? { vecN: { name: nameOf(o.vecN), slot: slotOf.get(runOf(o.vecN)) }, vecE: { name: nameOf(o.vecE), slot: slotOf.get(runOf(o.vecE)) } } : {}),
        ...linksOf(p, o),
        // a borrowed attitude: whose, by its key (an app before 1.63 reads "from motion")
        ...(o.attitudeSource && o.attitudeSource !== "own" ? { attitudeSource: "motion" as const, ...(o.minSpeed !== undefined ? { minSpeed: o.minSpeed } : {}) } : {}),
        roles: Object.fromEntries(OBJ_ROLES.filter((k) => o[k] && keep(o[k]!)).map((k) => [k, { name: nameOf(o[k]!), slot: slotOf.get(runOf(o[k]!)) }])),
      })) } : {}),
    })),
  }));
  const slotRuns: Record<string, string> = {};
  slotOf.forEach((slot, rid) => { slotRuns[slot] = rid; });
  // the investigation's conditions go with it: they are written by signal name, so they hold in the
  // next flight's file too (opening the template adds the ones not there yet)
  const conds = (st.ws.conditions ?? []).map(({ visible: _v, ...c }) => c);
  // P7: the session's places too (the range, the ground station of this kind of test)
  const places = st.ws.places ?? [];
  // FI 15: the message streams defined on the template's files, by signal names (the bytes decoded on the next file)
  const decodings = (st.ws.messageStreams ?? []).filter((d) => Object.keys(d.structures ?? {}).length && d.sources.every((s) => slotOf.has(runOf(s))))
    .map((d) => ({ ...decodingOf(d), slot: slotOf.get(runOf(d.sources[0])) }));
  // REV B1: the groups of signals, each signal by its name on its file's slot (signals of other files left out)
  const groups = (st.ws.sigGroups ?? []).map((g) => ({ name: g.name, signals: g.sigs.filter((s) => slotOf.has(runOf(s)))
    .map((s) => ({ name: nameOf(s), slot: slotOf.get(runOf(s)) })) })).filter((g) => g.signals.length);
  // NC2-A: what those made signals and the converted lines rest on
  const drawn = tabs.flatMap((t) => [...(t.sharedStates ?? []), ...t.plots.flatMap((p) => [...p.signals.map((s) => s.sig), ...(p.xSignal ? [p.xSignal] : [])])]).filter((x) => runOf(x) !== "derived");
  const inputs = captureInputs(read, drawn, slotOf, st.runs);
  // D14: the run-at-a-glance numbers and the pinned searches - a template is a profile
  return { template: { version: 2, id: "", name, slots, tabs: tplTabs, ...(conds.length ? { conditions: conds, ...shapesOf(conds.map((c) => c.text), st.ws.shapes) } : {}), ...(places.length ? { places } : {}),
    ...(groups.length ? { groups } : {}), ...(made.length ? { made } : {}), ...(made.length || inputs.length ? { inputs } : {}),
    ...(decodings.length ? { decodings } : {}), ...profileOf(st.ws), ...(st.ws.report?.doc?.text.trim() ? { report: { v: 1 as const, text: st.ws.report.doc.text,
      ...(Object.keys(usedAssets(st.ws.report.doc.text, st.ws.report.assets)).length ? { assets: usedAssets(st.ws.report.doc.text, st.ws.report.assets) } : {}),
      ...(st.ws.report.brand ? { brand: st.ws.report.brand } : {}) } } : {}) }, skipped, slotRuns };
}

/** The templates' conditions not in the workspace yet (by name) - new ids, combinations re-pointed;
 *  the conditions are then evaluated on every open file (App: evaluateAll). Returns how many came. */
export function mergeConditions(ws: { conditions?: Condition[]; shapes?: Record<string, KeptShape> }, tpls: Template[]): number {
  const have = new Set((ws.conditions ?? []).map((c) => c.name));
  const ids = new Map<string, string>();
  const add: Condition[] = [];
  for (const tp of tpls) for (const c of adoptShapes(ws, tp.shapes, tp.conditions ?? [])) {
    if (have.has(c.name)) { const same = ws.conditions!.find((x) => x.name === c.name); if (same) ids.set(c.id, same.id); continue; }
    have.add(c.name);
    const id = uid("c");
    ids.set(c.id, id);
    add.push({ ...c, id, visible: true });
  }
  for (const c of add) if (c.combine) c.combine = { ...c.combine, ids: c.combine.ids.map((x) => ids.get(x) ?? x) };
  if (add.length) ws.conditions = [...(ws.conditions ?? []), ...add];
  return add.length;
}

/* --------------------------------------------------------------- collections */
interface Expanded { slots: TplSlot[]; tabs: (TplTab & { from: string })[]; missing: string[]; generators: Template[] }

/** A template with its included templates (recursively, each once; a loop is cut). */
export function expand(t: Template, all: Template[], seen = new Set<string>()): Expanded {
  const out: Expanded = { slots: [...t.slots], tabs: t.tabs.map((x) => ({ ...x, from: t.name })), missing: [], generators: t.generator ? [t] : [] };
  seen.add(t.id);
  for (const id of t.includes ?? []) {
    const inc = all.find((x) => x.id === id);
    if (!inc) { out.missing.push(id); continue; }
    if (seen.has(id)) continue;
    const e = expand(inc, all, seen);
    for (const s of e.slots) if (!out.slots.some((x) => x.id === s.id)) out.slots.push(s);
    out.tabs.push(...e.tabs);
    out.missing.push(...e.missing);
    out.generators.push(...e.generators);
  }
  return out;
}

/** Templates that include `id` (directly or through others) - it cannot include them back. */
export function includers(id: string, all: Template[]): Set<string> {
  const out = new Set<string>([id]);
  let grew = true;
  while (grew) {
    grew = false;
    for (const t of all) if (!out.has(t.id) && (t.includes ?? []).some((i) => out.has(i))) { out.add(t.id); grew = true; }
  }
  return out;
}

/* --------------------------------------------------------------- slots -> files */
const slotOfSignal = (slot: string | undefined, slots: TplSlot[]) => slot ?? slots[0]?.id ?? "main";

/** The signal names a slot asks for, over the given tabs. */
export function slotNames(slotId: string, slots: TplSlot[], tabs: TplTab[]): string[] {
  const out: string[] = [];
  for (const tab of tabs) {
    for (const p of tab.plots) {
      for (const s of p.signals) if (slotOfSignal(s.slot, slots) === slotId) out.push(s.name);
      if (p.xSignal && slotOfSignal(p.xSlot, slots) === slotId) out.push(p.xSignal);
      for (const o of p.objects ?? []) for (const r of Object.values(o.roles)) if (r && slotOfSignal(r.slot, slots) === slotId) out.push(r.name);
    }
  }
  return Array.from(new Set(out));
}

const dataRuns = (runs: RunInfo[]) => runs.filter((r) => r.format !== "derived");
export const baseName = (p: string) => p.split(/[\\/]/).pop() || p;

/** How well the open files fit each template (0..1; null: decide here - the objects generator). */
export async function fits(all: Template[], runs: RunInfo[]): Promise<Map<string, number>> {
  const r = await api.templateFits(all);
  return new Map(all.map((t) => [t.id, r.fits[t.id] ?? (t.generator === "pairs" ? pairsFit(runs) : t.generator === "effort" ? effortFit(runs)
    : t.generator === "envelope" ? envelopeFit(runs) : objectsFit(t, runs))]));
}
/** RW-1.14: which templates a list shows for the open files - the ones that fit them (above the library's threshold)
 *  and the user's own; with no file open, all. The rest are one step away (the library's tick, the editor's "… that do
 *  not fit"). One rule for the library's list and for *Include a template* (two CSVs listed 25 ArduPilot / MAVLink /
 *  PX4 views there, under a ticked "Only what fits the open files"). */
export const FIT_SHOWN = 0.15;
export function splitByFit<T extends Template>(list: T[], fitOf: Map<string, number>, hasData: boolean, mine: ReadonlySet<string>): { fit: T[]; rest: T[] } {
  const fit: T[] = [], rest: T[] = [];
  for (const x of list) (!hasData || (fitOf.get(x.id) ?? 0) > FIT_SHOWN || x.group === "mine" || mine.has(x.id) ? fit : rest).push(x);
  return { fit, rest };
}

/** Templates best first for the open files: how well they fit, a template made for the file's
 *  format (preferFmt) first, and a collection ahead of its parts. Shared by the library (its first
 *  selection) and the start card, so both suggest the same one. */
export function rankTemplates(all: Template[], fitOf: Map<string, number>, preferFmt?: string | null): Template[] {
  const score = (x: Template) => (fitOf.get(x.id) ?? 0) + (preferFmt && x.slots.some((s) => s.formats?.includes(preferFmt)) ? 0.5 : 0)
    + (x.includes?.length ? 0.1 : 0);
  return all.filter((x) => !x.broken).sort((a, b) => score(b) - score(a));
}

/** "Position on the map" fits only when a file has latitude and longitude signals. */
const objectsFit = (t: Template, runs: RunInfo[]) =>
  t.generator === "objects" && dataRuns(runs).some((r) => detectObjects(r).candidates.some((c) => c.pos === "lla")) ? 1 : 0;

/* --------------------------------------------------------------- generators (built-in, any file) */
const PER_TAB = 4;
/** "Position on the map": EVERY object of the file found by its names (N5: truth, navigation
 *  solutions, receivers - each from its own prefix), on a map and in the 3D view. RV5: several files
 *  (the slot bound to every file) share one map, each object named after its file and in its colour. */
function objectTabs(files: { run: RunInfo; slot: string }[], lang: "en" | "he", found?: Candidate[]): TplTab[] {
  const bare = (id: string) => id.slice(id.indexOf("/") + 1);
  const many = files.length > 1;
  const all = useApp.getState().runs;
  const objs: TplObject[] = [];
  let firstCand: Candidate | undefined;
  for (const { run, slot } of files) {
    const cands = detectObjects(run).candidates.filter((c) => c.pos === "lla");   // NED / ENU / ECEF need the dialog
    found?.push(...cands);
    firstCand ??= cands[0];
    cands.forEach((c, i) => objs.push({ name: many ? `${c.name} · ${fileLabel(all, run.id)}` : c.name, kind: "aircraft",
      color: (many && i === 0 ? fileMark(all, run.id)?.color : undefined) ?? TRACE_COLORS[objs.length % TRACE_COLORS.length], cls: c.cls,
      ...(trackOfClass(c.cls) ? { track: trackOfClass(c.cls) } : {}), ...(c.attitude === "none" ? { attitudeSource: "motion" as const } : {}),
      roles: Object.fromEntries(OBJ_ROLES.filter((k) => c.picks[k]).map((k) => [k, { name: bare(c.picks[k]!.id), slot }])) }));
  }
  if (!objs.length) return [];
  const map: TplPlot = { title: translate(lang, "modeGeo"), mode: "3d", signals: [], objects: objs };
  // UR2: one file - the map beside a time plot of the (first) object's altitude and speed, the time axes linked so
  // Play and the cursor move both; several files keep the map alone (their objects already share it)
  const first = many ? undefined : firstCand;
  const side = first ? [first.picks.alt?.id, speedOf(files[0].run, first.prefix)].filter((x): x is string => !!x).map(bare) : [];
  if (!side.length) return [{ name: translate(lang, "tplObjTab"), rows: 1, cols: 1, linkX: false, plots: [map] }];
  return [{ name: translate(lang, "tplObjTab"), rows: 1, cols: 2, colSizes: [1.4, 1], linkX: true, plots: [map,
    { title: side.join(", ").replace(/ \[[^\]]*\]/g, ""), signals: side.map((name, i) => ({ name, slot: files[0].slot,
      // altitude and speed are of different sizes: the second on the right axis
      ...(i > 0 ? { axis: "right" as const } : {}) })) }] }];
}

/** UR2: the object's speed - a speed signal of its own prefix first, else the file's one ground speed */
const SPEED = /^(ground_?speed|gspd|gs|spd|speed|airspeed|vel|velocity)$/i;
function speedOf(run: RunInfo, prefix: string): string | undefined {
  const last = (n: string) => (n.split(".").pop() ?? n).replace(/ \[[^\]]*\]$/, "");
  const sigs = run.signals.filter((x) => !x.labels && SPEED.test(last(x.name)));
  return (sigs.find((x) => prefix && x.name.startsWith(`${prefix}.`)) ?? sigs[0])?.id;
}

/** CC15 "Command and response" (any file, not a vehicle's names): each commanded / measured pair (desired.ts - Pos_cmd /
 *  Pos, DesRoll / Roll, alt_cmd / alt) in a plot of its own, the command first, four plots a tab. */
function pairsOf(run: RunInfo): { setpoint: string; measured: string }[] {
  return setpointPairs(run.signals.filter((s) => !s.labels).map((s) => s.id));
}
const pairsFit = (runs: RunInfo[]) => (dataRuns(runs).some((r) => pairsOf(r).length > 0) ? 1 : 0);
/** The names of several runs, each once, in the order they come (MR8: one tab over several recordings). */
const union = (lists: string[][]) => Array.from(new Set(lists.flat()));
function pairsTabs(runs: RunInfo[], slot: string, lang: "en" | "he"): TplTab[] {
  const bare = (id: string) => id.slice(id.indexOf("/") + 1);
  const seen = new Set<string>();
  const pairs = runs.flatMap(pairsOf).filter((p) => { const k = `${bare(p.setpoint)}|${bare(p.measured)}`; if (seen.has(k)) return false; seen.add(k); return true; });
  const tabs: TplTab[] = [];
  for (let i = 0; i < Math.min(pairs.length, PER_TAB * 6); i += PER_TAB) {
    const part = pairs.slice(i, i + PER_TAB);
    tabs.push({ name: `${translate(lang, "tplPairsTab")}${pairs.length > PER_TAB ? ` ${tabs.length + 1}` : ""}`, rows: part.length, cols: 1, linkX: true,
      plots: part.map((p) => ({ title: bare(p.measured), signals: [{ name: bare(p.setpoint), slot }, { name: bare(p.measured), slot }] })) });
  }
  return tabs;
}

/** CC15 "Actuator effort and saturation" (any file): the signals named as what drives the system - a control effort
 *  (u, effort), an actuator, a motor, a servo, a valve, a throttle, a PWM / duty, a torque, an output - each in a plot of
 *  its own, so a saturation (flat at a limit) or a chatter shows; Checks' automatic flags name the saturated ones. */
const EFFORT = /^(u|u\d|u_.*|.*[._](u|effort|out|output|cmd_out))$|effort|actuat|motor|servo|valve|throttle|pwm|duty|torque|^rc_?out/i;
export function effortNames(run: RunInfo | undefined): string[] {
  if (!run) return [];
  const pairs = pairsOf(run);
  const commands = new Set(pairs.map((p) => p.setpoint));         // a commanded value is not an effort
  return run.signals.filter((s) => !s.labels && !commands.has(s.id) && EFFORT.test(s.name.split(/[./]/).pop() ?? s.name)).map((s) => s.name);
}
const effortFit = (runs: RunInfo[]) => (dataRuns(runs).some((r) => effortNames(r).length > 0) ? 1 : 0);
/** CC15 "Many runs as an envelope": the signals three or more open files share, each as an envelope (min…max, the
 *  percentile band, the median) of every run - a Monte-Carlo folder or repeated tests. */
export const ENVELOPE_MIN_RUNS = 3;
export function sharedNames(runs: RunInfo[], least: number): string[] {
  const count = new Map<string, number>();
  dataRuns(runs).forEach((r) => new Set(r.signals.filter((s) => !s.labels).map((s) => bare(s.name))).forEach((n) => count.set(n, (count.get(n) ?? 0) + 1)));
  return Array.from(count).filter(([, c]) => c >= least).map(([n]) => n);
}
const envelopeFit = (runs: RunInfo[]) => (sharedNames(runs, ENVELOPE_MIN_RUNS).length ? 1 : 0);
/** Four plots a tab, one signal each, in this kind of plot. */
function onePerPlot(names: string[], slot: string, tabName: string, mode: TplPlot["mode"], most: number): TplTab[] {
  const tabs: TplTab[] = [];
  for (let i = 0; i < Math.min(names.length, PER_TAB * most); i += PER_TAB) {
    const part = names.slice(i, i + PER_TAB);
    tabs.push({ name: `${tabName}${names.length > PER_TAB ? ` ${tabs.length + 1}` : ""}`, rows: part.length, cols: 1, linkX: mode !== "fft",
      plots: part.map((n) => ({ title: n, ...(mode && mode !== "time" ? { mode } : {}), signals: [{ name: n, slot }] })) });
  }
  return tabs;
}

function quickLookTabs(runs: RunInfo[], slot: string, lang: "en" | "he"): TplTab[] {
  const lines = union(runs.map((run) => run.signals.filter((s) => !s.labels).map((s) => s.name)));
  const states = union(runs.map((run) => run.signals.filter((s) => s.labels).map((s) => s.name))).slice(0, 2);
  const tabs: TplTab[] = [];
  for (let i = 0; i < Math.min(lines.length, PER_TAB * 12); i += PER_TAB) {
    const part = lines.slice(i, i + PER_TAB);
    tabs.push({ name: `${translate(lang, "tplQuickTab")} ${tabs.length + 1}`, rows: part.length, cols: 1, linkX: true,
      lanes: states.map((n) => ({ name: n, slot })), plots: part.map((n) => ({ title: n, signals: [{ name: n, slot }] })) });
  }
  return tabs;
}
function compareTabs(runs: RunInfo[], slot: string, lang: "en" | "he"): TplTab[] {
  const data = dataRuns(runs);
  const count = new Map<string, number>();
  data.forEach((r) => new Set(r.signals.filter((s) => !s.labels).map((s) => bare(s.name))).forEach((n) => count.set(n, (count.get(n) ?? 0) + 1)));
  const common = Array.from(count).filter(([, c]) => c >= 2).map(([n]) => n);
  const tabs: TplTab[] = [];
  for (let i = 0; i < Math.min(common.length, PER_TAB * 10); i += PER_TAB) {
    const part = common.slice(i, i + PER_TAB);
    tabs.push({ name: `${translate(lang, "tplCompareTab")} ${tabs.length + 1}`, rows: part.length, cols: 1, linkX: true,
      plots: part.map((n) => ({ title: n, signals: [{ name: n, slot }] })) });
  }
  return tabs;
}

/* --------------------------------------------------------------- open a template */
interface ApplyResult { tabs: number; plots: number; dropped: string[]; missing: string[]; conditions: number;
  /** US-1: the template's made signals that could not be made again on these files (an input is not there) */
  madeLeft?: string[];
  /** NC2-A: what was done to the files' signals so the made ones read them as they were, and what could not be (templateInputs.ts) */
  brought?: { changed: string[]; shifted: string[]; refused: [string, string][]; notLinedUp: string[]; mixed: string[]; unknown: string[] };
  /** N5: the objects the objects generator added (for the toast's list and its *Why?*) */
  objects?: Candidate[] }

/** U1: the tabs opened without asking - those named in `defaultTabs`, by index into the expanded
 *  tabs; every tab when it is absent or names none of them (a template edited since). */
export function defaultTabIdx(t: Template, tabs: { name: string }[]): number[] {
  const all = tabs.map((_x, i) => i);
  const want = new Set(t.defaultTabs ?? []);
  const pick = all.filter((i) => want.has(tabs[i].name));
  return want.size && pick.length ? pick : all;
}

/** Indexes of the expanded tabs with these names (each name once, the first tab of that name). */
function tabIdxByName(tabs: { name: string }[], names: string[]): number[] {
  const left = [...names];
  return tabs.flatMap((x, i) => { const k = left.indexOf(x.name); if (k < 0) return []; left.splice(k, 1); return [i]; });
}

/** MR8: one resolve of a template - legacy (the binding as given), one recording (a tab for each), or several
 *  recordings in one tab (`files`: their ids; the slots bound to every file, the lines of the others left out). */
interface Pass { bind: Record<string, string>; files: string[] | null; suffix: string }

/** The template's slots (its own, its parts', its generators') - the slots a recording choice binds. */
function slotIds(e: Expanded): string[] {
  return Array.from(new Set([...e.slots.map((s) => s.id), ...e.generators.map((g) => g.slots[0]?.id).filter((x): x is string => !!x)]));
}

/** MR8: the recordings a template can be asked about (ids of listRecordings), or null when it is not asked at all:
 *  several file slots (each its own file - the library's slot matching) and the generators that take every file by
 *  themselves (Compare, the envelope). `counts`: how many of the slot's names each run has (api.bindTemplate). */
export function askableRecordings(t: Template, all: Template[], runs: RunInfo[], counts?: Record<string, number>): string[] | null {
  const e = expand(t, all);
  if (slotIds(e).length !== 1 || e.generators.some((g) => g.generator === "compare" || g.generator === "envelope")) return null;
  const fitsRun = (run: RunInfo) => (e.tabs.length > 0 && (counts?.[run.id] ?? 0) > 0) || e.generators.some((g) =>
    g.generator === "pairs" ? pairsOf(run).length > 0 : g.generator === "effort" ? effortNames(run).length > 0
      : g.generator === "objects" ? detectObjects(run).candidates.some((c) => c.pos === "lla") : run.signals.some((x) => !x.labels));
  return listRecordings(runs).filter((rec) => { const run = runs.find((x) => x.id === rec.id); return !!run && fitsRun(run); }).map((rec) => rec.id);
}

/** Open a template's tabs (or only those chosen, by index into the expanded tabs) with these files:
 *  the backend resolves the names to signal ids, this turns the result into workspace tabs.
 *  U1: the tabs NOT chosen are remembered in `ws.moreTabs` ("+N more"), in the same Undo step;
 *  `opts.rest` (opening from "+N more") gives what is left instead, and skips the generators'
 *  tabs (opened the first time already). MR8: `opts.on` - the recordings chosen (*On which recordings?*): a tab for
 *  each (*Attitude · A*, *Attitude · B*) or every recording's lines together in one tab; one Undo step either way. */
export async function applyTemplate(t: Template, all: Template[], bind: Record<string, string>, chosen?: number[],
  opts: { rest?: string[]; on?: RecordingChoice } = {}): Promise<ApplyResult> {
  const st = useApp.getState();
  const L = st.lang;
  const e = expand(t, all);
  const rest = opts.rest ?? (chosen ? e.tabs.filter((_x, i) => !chosen.includes(i)).map((x) => x.name) : []);
  const on = opts.on?.recordings.length ? opts.on : null;
  const recs = listRecordings(st.runs);
  const slotsTo = (v: string) => Object.fromEntries(slotIds(e).map((id) => [id, v]));
  const passes: Pass[] = !on ? [{ bind, files: null, suffix: "" }]
    : on.layout === "tabs" || on.recordings.length === 1
      ? on.recordings.map((id) => ({ bind: { ...bind, ...slotsTo(id) }, files: [id],
        suffix: on.recordings.length > 1 ? ` · ${recordingTag(recs.find((x) => x.id === id))}` : "" }))
      : [{ bind: { ...bind, ...slotsTo(ALL) }, files: on.recordings, suffix: "" }];
  const found: Candidate[] = [];
  // US-1: the made signals of the template (and of the templates it includes), made again for each pass's files
  const sources = [t, ...(t.includes ?? []).map((id) => all.find((x) => x.id === id))].filter((x): x is Template => !!x);
  const recipes = sources.flatMap((x) => x.made ?? []);
  const brought = { changed: new Set<string>(), shifted: new Set<string>(), refused: new Map<string, string>(), notLinedUp: new Set<string>(), mixed: new Set<string>(), unknown: new Set<string>() };
  const madeLeft = new Set<string>();
  const done: { pass: Pass; rbind: Record<string, string>; r: Awaited<ReturnType<typeof api.resolveTemplate>> }[] = [];
  for (const pass of passes) {
    const pb = pass.bind;
    const extraTabs: TplTab[] = [];
    const rbind = { ...pb };          // + a slot per file of an objects generator bound to every file
    // the runs a generator reads: the recordings of this pass, else the one file its slot was given
    const runsFor = (slot: string): RunInfo[] => pass.files ? pass.files.map((id) => st.runs.find((r) => r.id === id)).filter((r): r is RunInfo => !!r)
      : st.runs.filter((r) => r.id === pb[slot]);
    for (const g of opts.rest ? [] : e.generators) {
      const slot = g.slots[0].id;
      if (g.generator === "objects") {
        // RV5: bound to every file - each file its own slot, so each object reads its own file's signals
        const files = !pass.files && pb[slot] === ALL ? dataRuns(st.runs).map((run) => ({ run, slot: `${slot}:${run.id}` }))
          : runsFor(slot).map((run, _i, rs) => ({ run, slot: rs.length > 1 ? `${slot}:${run.id}` : slot }));
        for (const f of files) rbind[f.slot] = f.run.id;
        extraTabs.push(...objectTabs(files, L, found));
        continue;
      }
      const rs = runsFor(slot);
      extraTabs.push(...(g.generator === "quicklook" ? quickLookTabs(rs, slot, L)
        : g.generator === "pairs" ? pairsTabs(rs, slot, L)
        : g.generator === "effort" ? onePerPlot(union(rs.map(effortNames)), slot, translate(L, "tplEffortTab"), "time", 6)
        : g.generator === "spectrum" ? onePerPlot(union(rs.map((run) => run.signals.filter((x) => !x.labels).map((x) => x.name))), slot, translate(L, "tplSpectrumTab"), "fft", 6)
        : g.generator === "envelope" ? onePerPlot(sharedNames(st.runs, ENVELOPE_MIN_RUNS), slot, translate(L, "tplEnvelopeTab"), "env", 10)
        : compareTabs(st.runs, slot, L)));
    }
    // UR18: a map among the tabs - its code is fetched now, while the server resolves the names, not once it is drawn
    if ([...extraTabs, ...e.tabs].some((x) => x.plots.some(isMapPlot))) preloadMap();
    // NC2-A: first their inputs as they were (a unit conversion, a lining up) - or the reason they are not
    const one = (slot: string) => { const r = pass.files?.length === 1 ? pass.files[0] : rbind[slot]; return !r || r === ALL || (pass.files?.length ?? 0) > 1 ? null : r; };
    const got = await bringInputs(sources, e.slots, one);
    got.changed.forEach((x) => brought.changed.add(x)); got.shifted.forEach((x) => brought.shifted.add(x));
    const mk = await makeAgain(recipes, rbind, pass.files, e.slots[0]?.id ?? "main", got.blocked);
    mk.left.forEach((n) => madeLeft.add(n));
    mk.refused.forEach((why, n) => brought.refused.set(n, why));
    if (got.notLinedUp.length) { const mixed = acrossFiles(recipes, e.slots[0]?.id ?? "main").filter((n) => n in mk.ids);
      if (mixed.length) { got.notLinedUp.forEach((x) => brought.notLinedUp.add(x)); mixed.forEach((x) => brought.mixed.add(x)); } }
    if (got.unknown) Object.keys(mk.ids).forEach((n) => brought.unknown.add(n));
    done.push({ pass, rbind, r: await api.resolveTemplate(t, all, rbind, chosen ?? null, extraTabs, mk.ids) });
  }
  const res: ApplyResult = { tabs: 0, plots: 0, dropped: Array.from(new Set(done.flatMap((d) => d.r.dropped))),
    missing: Array.from(new Set(done.flatMap((d) => d.r.missing))), conditions: 0, ...(found.length ? { objects: found } : {}),
    ...(madeLeft.size ? { madeLeft: [...madeLeft] } : {}), brought: { changed: [...brought.changed], shifted: [...brought.shifted], refused: [...brought.refused],
      notLinedUp: [...brought.notLinedUp], mixed: [...brought.mixed], unknown: [...brought.unknown] } };
  let firstNew: string | null = null;
  st.commit((ws) => {
    const made: Plot[] = [];
    const objColor = colorAllocator(ws);   // map objects are outside the lines' colour rule (contracts §2)
    // the workspace is just the empty starting tab: the template's tabs replace it
    const emptyStart = ws.tabs.length === 1 && ws.tabs[0].plots.every((p) => !p.signals.length && !p.objects?.length);
    const before = ws.tabs.length;
    for (const { pass, r } of done) {
      // together: the slots were bound to every open file - keep the chosen recordings' own lines (a joined
      // recording's: its group run's, not its files' again)
      const keep = (sig: string | null | undefined) => !sig || !pass.files || pass.files.length < 2 || pass.files.includes(runOf(sig));
      const nameIn = (sig: string) => (pass.files ?? []).map((rid) => `${rid}/${nameOf(sig)}`).find((id) => st.runs.find((x) => x.id === runOf(id))?.signals.some((x) => x.id === id));
      for (const rt of r.tabs) {
        const plots: Plot[] = rt.plots.map((rp) => {
          const sigs = rp.signals.filter((s) => keep(s.sig));
          const objs = (rp.objects ?? []).filter((o) => keep(o.lat));
          if (!sigs.length && !objs.length && (rp.signals.length || rp.objects?.length)) return null;
          const xSignal = rp.xSignal ? (keep(rp.xSignal) ? rp.xSignal : nameIn(rp.xSignal) ?? rp.xSignal) : null;
          const idOf = new Map(objs.map((o) => [o.key ?? "", uid("o")])), known = (k?: string) => (k ? idOf.get(k) : undefined);
          const rf = rp.refs, related = (rf?.related ?? []).map(known).filter((x): x is string => !!x);
          const plot: Plot = {
            // a built-in template's plot titles in the app's language ("Map" -> מפה); a user's own stay as typed
            id: uid("p"), title: t.builtin ? tx(rp.title) : rp.title, mode: (rp.mode as Plot["mode"]) ?? "time", xyAlign: rp.xyAlign as Plot["xyAlign"],
            fftWindow: rp.fftWindow as Plot["fftWindow"], fftMethod: rp.fftMethod as Plot["fftMethod"], fftLog: rp.fftLog, fftFilters: rp.fftFilters, specN: rp.specN,
            caption: rp.caption, ylim: rp.ylim ?? null, ...(xSignal ? { xSignal } : {}),
            ...(rp.tail !== undefined ? { tail: rp.tail } : {}), ...(rp.tailGhost ? { tailGhost: true } : {}),
            ...(rp.attAz !== undefined ? { attAz: rp.attAz } : {}), ...(rp.attEl !== undefined ? { attEl: rp.attEl } : {}), ...(rp.attRelative ? { attRelative: true } : {}),
            ...(known(rf?.primary) ? { primaryObject: known(rf?.primary) } : {}), ...(related.length ? { relatedObjects: related } : {}),
            ...(known(rf?.follow) ? { followObject: known(rf?.follow) } : {}), ...(rf?.camera ? { camera: rf.camera as Plot["camera"] } : {}), ...(rf?.place ? { relPlace: rf.place } : {}),
            ...ownSettings(rp), ...(rp.fftOrders ? { fftOrders: rp.fftOrders } : {}),
            // MR1 / MR2: a colour the template gives is kept when no automatic palette gives it (one chosen by hand when it
            // was saved - a template saves every line's colour); the others come from the one colour rule below
            signals: sigs.map((s) => ({ sig: s.sig, color: s.color ?? newPlotSignal(s.sig, ws).color, width: s.width ?? 1.5, scale: s.scale ?? 1,
              offset: s.offset ?? 0, state: s.state ?? undefined, tOffset: s.tOffset ?? undefined, label: s.label ?? undefined,
              colorSet: !!s.color && keepsColour({ sig: s.sig, color: s.color } as PlotSignal, st.runs),
              ...(s.limits ? { limits: s.limits } : {}), ...(s.axis === "right" ? { axis: "right" as const } : {}), ...(s.lineStyle ? { lineStyle: s.lineStyle } : {}) })),
            ...(objs.length ? { objects: objs.map(({ key, aimFrom, attitudeFrom, ...o }): MapObject => ({ ...o, id: known(key) ?? uid("o"),
              ...(known(aimFrom) ? { aimFrom: known(aimFrom) } : {}), ...(known(attitudeFrom) ? { attitudeSource: { object: known(attitudeFrom)! } } : {}), kind: (o.kind as ObjectKind) ?? "aircraft",
              color: o.color ?? objColor(), angleUnit: o.angleUnit as MapObject["angleUnit"], altRef: o.altRef as MapObject["altRef"] })) } : {}),
          };
          // the one colour rule (contracts §2): one recording - by name; two or more - by recording, a style per name
          colorLines(plot, st.runs, ws);
          return plot;
        }).filter((p): p is Plot => !!p);
        if (!plots.length) continue;
        const lanes = (rt.sharedStates ?? []).filter(keep);
        const tab: Tab = { id: uid("t"), name: (t.builtin ? tx(rt.name, st.lang) : rt.name /* T51 */) + pass.suffix, rows: rt.rows, cols: rt.cols, rowSizes: rt.rowSizes ?? undefined,
          colSizes: rt.colSizes ?? undefined, plots, active: 0, linkX: rt.linkX ?? true, linkY: rt.linkY ?? undefined, ...(rt.runLine ? { runLine: rt.runLine } : {}),
          ...(lanes.length ? { sharedStates: lanes } : {}) };
        if (plots.length < rt.plots.length && tab.rows * tab.cols > plots.length && tab.cols === 1) tab.rows = plots.length;
        ws.tabs.push(tab);
        made.push(...plots);
        firstNew ??= tab.id;
        res.tabs++; res.plots += plots.length;
      }
    }
    if (firstNew) {
      ws.activeTab = firstNew;
      if (emptyStart && ws.tabs.length > before) ws.tabs = ws.tabs.slice(1);
    }
    const withIncluded = [t, ...(t.includes ?? []).map((id) => all.find((x) => x.id === id)).filter((x): x is Template => !!x)];
    res.conditions = mergeConditions(ws, withIncluded);
    // D14: the profile's at-a-glance numbers (its own first, then its parts') and pinned searches
    if (!opts.rest) mergeProfile(ws, withIncluded);
    // RE2: the template's written report - never over a report already written in this session
    const rep = withIncluded.find((x) => x.report?.text)?.report;
    if (rep && !opts.rest && !ws.report?.doc) {
      ws.report = { title: "", intro: "", summary: "", lang: st.lang, theme: "light", scope: "tab", ...(ws.report ?? {}), doc: docOf(ws, rep.text),
        ...(rep.assets ? { assets: { ...(ws.report?.assets ?? {}), ...rep.assets } } : {}), ...(rep.brand ? { brand: rep.brand } : {}) };
    }
    // REV B1: its groups of signals on the files bound (a signal the file does not have is left out; same name: joined)
    if (!opts.rest) {
      const first = e.slots[0]?.id;
      for (const g of withIncluded.flatMap((x) => x.groups ?? [])) {
        const ids = done.flatMap(({ pass, rbind }) => g.signals.flatMap((s) => {
          const rids = pass.files && pass.files.length > 1 ? pass.files : [rbind[s.slot ?? first ?? ""]];
          return rids.map((rid) => st.runs.find((r) => r.id === rid)?.signals.some((x) => x.name === s.name) ? `${rid}/${s.name}` : null);
        })).filter((x): x is string => !!x);
        if (!ids.length) continue;
        const gs = ws.sigGroups ?? [];
        const same = gs.find((x) => x.name === g.name);
        ws.sigGroups = same ? gs.map((x) => (x === same ? { ...x, sigs: Array.from(new Set([...x.sigs, ...ids])) } : x)) : [...gs, { name: g.name, sigs: Array.from(new Set(ids)) }];
      }
    }
    // P7: its places not in the session yet (the same name at the same position is the same place)
    const key = (p: { name: string; lat: number; lon: number }) => `${p.name}|${p.lat.toFixed(6)}|${p.lon.toFixed(6)}`;
    const have = new Set((ws.places ?? []).map(key));
    const addP = (t.places ?? []).filter((p) => !have.has(key(p))).map((p) => ({ ...p, id: uid("pl") }));
    if (addP.length) ws.places = [...(ws.places ?? []), ...addP];
    // a map compared with a place: the place as it is called here; one of "My places" keeps its id
    const placeOf = new Map((t.places ?? []).map((p) => [p.id, ws.places?.find((x) => key(x) === key(p))?.id]));
    for (const p of made) if (p.relPlace && placeOf.get(p.relPlace)) p.relPlace = placeOf.get(p.relPlace);
    // U1: one "+N more" per template - opening it again replaces what was left the time before
    const more = (ws.moreTabs ?? []).filter((m) => m.tpl !== t.id);
    if (rest.length) more.push({ tpl: t.id, name: t.name, ...(t.builtin ? { builtin: true } : {}), bind: { ...bind }, tabs: rest, ...(on ? { on: { ...on } } : {}) });
    if (more.length || ws.moreTabs) ws.moreTabs = more;
    return ws;
  });
  // FI 15: its message streams decoded on the files bound (their recordings made, each stream one Undo step)
  const decs = opts.rest ? [] : [t, ...(t.includes ?? []).map((id) => all.find((x) => x.id === id))].flatMap((x) => x?.decodings ?? []);
  if (decs.length) {
    for (const b of on ? on.recordings.map((id) => ({ ...bind, ...slotsTo(id) })) : [bind]) await applyTemplateDecodings(decs, b);
  }
  return res;
}

/** U1: is a "+N more" still usable - every file its slots were given is open? */
export function moreUsable(m: MoreTabs, runs: RunInfo[]): boolean {
  return Object.values(m.bind).every((r) => !r || r === ALL || runs.some((x) => x.id === r))
    && (m.on?.recordings ?? []).every((r) => runs.some((x) => x.id === r));
}

/** U1: open some (or all) of the tabs a template left out ("+N more from <template>"). */
export async function openMoreTabs(m: MoreTabs, names: string[]): Promise<ApplyResult | null> {
  const st = useApp.getState();
  try {
    const r = await api.templates();
    const all = [...r.builtin, ...r.templates];
    const t = all.find((x) => x.id === m.tpl);
    if (!t) { forgetMore(m.tpl); st.toast({ kind: "error", text: translate(st.lang, "tplGone") }); return null; }
    const e = expand(t, all);
    const chosen = tabIdxByName(e.tabs, names);
    const left = [...m.tabs];
    names.forEach((n) => { const k = left.indexOf(n); if (k >= 0) left.splice(k, 1); });
    // names no longer in the template (edited since) are dropped from the offer
    const rest = left.filter((n) => e.tabs.some((x) => x.name === n));
    if (!chosen.length) { forgetMore(m.tpl); return null; }
    const res = await applyTemplate(t, all, m.bind, chosen, { rest, ...(m.on ? { on: m.on } : {}) });
    announceOpened(t, res);
    return res;
  } catch (err) {
    st.toast({ kind: "error", text: String((err as Error).message) });
    return null;
  }
}

/** US-1: a template's made signals made again for the files of one pass: each input by its name in the file bound to
 *  its slot (or the signal just made from another recipe); one that is there already (the same operation on the same
 *  inputs) is used as it is. `ids`: recipe name -> signal id; `left`: the recipes an input of which is not there - also
 *  every recipe when a slot takes "every file that fits" (which file's input would it be?). */
async function makeAgain(recipes: TplMade[], bind: Record<string, string>, files: string[] | null, first: string, blocked: Map<string, string>):
  Promise<{ ids: Record<string, string>; left: string[]; refused: Map<string, string> }> {
  const ids: Record<string, string> = {}, left: string[] = [], refused = new Map<string, string>();
  if (!recipes.length) return { ids, left, refused };
  for (const m of recipes) {
    if (m.name in ids || left.includes(m.name) || refused.has(m.name)) continue;
    // NC2-A: an input in another unit than then - not made, and why
    const why = m.sources.map((x) => (x.made ? refused.get(x.name) : blocked.get(`${x.slot ?? first}/${x.name}`))).find(Boolean);
    if (why) { refused.set(m.name, why); continue; }
    const src: string[] = [];
    for (const x of m.sources) {
      if (x.made) { if (ids[x.name]) src.push(ids[x.name]); else break; continue; }
      const rid = files?.length === 1 ? files[0] : bind[x.slot ?? first];
      const run = rid && rid !== ALL && !(files && files.length > 1) ? useApp.getState().runs.find((r) => r.id === rid) : undefined;
      if (!run?.signals.some((s) => s.name === x.name)) break;
      src.push(`${run.id}/${x.name}`);
    }
    if (src.length !== m.sources.length) { left.push(m.name); continue; }
    const runs = useApp.getState().runs;
    const have = findDerived(runs, m.op, m.params, src);
    if (have && sameChange((runs.find((r) => r.format === "derived")?.signals.find((s) => s.id === have) as { transform?: SignalTransform } | undefined)?.transform, m.transform)) { ids[m.name] = have; continue; }
    try {
      // the same name when it is free; beside one made from another file's signals, the file's name says which
      const taken = runs.find((r) => r.format === "derived")?.signals.some((s) => s.name === m.name);
      const file = runs.find((r) => r.id === runOf(src.find((s) => runOf(s) !== "derived") ?? ""))?.name;
      const r = await api.createDerived(m.op, src, m.params ?? {}, taken && file ? `${m.name} (${file})` : m.name, m.unit);
      const now = m.transform ? await api.setTransformSpecs({ [r.id]: m.transform }) : r;      // (a change made on it after it was made)
      useApp.setState({ runs: now.runs });
      ids[m.name] = r.id;
    } catch { left.push(m.name); }
  }
  return { ids, left, refused };
}

/** "2 tabs", "1 plot" in the message after a template opened (plural or not). */
export function openedCounts(name: string, res: { tabs: number; plots: number }, L = useApp.getState().lang) {
  return { name: tx(name, L), tabs: res.tabs === 1 ? translate(L, "tplTabsOne") : translate(L, "tplTabsN", { n: res.tabs }),
    plots: res.plots === 1 ? translate(L, "tplPlotsOne") : translate(L, "tplPlotsN", { n: res.plots }) };
}

/** The message after a template opened (or why nothing did); `undo` adds an Undo button. */
export function announceOpened(t: Template, res: ApplyResult, undo = false, asked = true) {
  const st = useApp.getState();
  const L = st.lang;
  if (!res.tabs) {
    // NC2-C: three files opened, nothing in common to compare: "Nothing to open: ... signals ()" over files that opened.
    // A view nobody asked for that has nothing to show says nothing; one that was asked for says why
    if (res.missing.length) st.toast({ kind: "error", text: translate(L, "tplNothing2", { names: res.missing.slice(0, 5).join(", ") }), ms: 12000 });
    else if (asked) st.toast({ kind: "info", text: translate(L, "tplNothingShared"), ms: 9000 });
    return;
  }
  focusWhereNext();
  const few = (xs: string[]) => xs.slice(0, 4).join(", ") + (xs.length > 4 ? "…" : "");
  const b = res.brought;
  // NC2-A: numbers that may not be what they were are a message of their own, and it stays until it is closed
  const wrong = b ? [...(b.refused.length ? [translate(L, "tplRefused", { list: few(b.refused.map(([n]) => n)), why: Array.from(new Set(b.refused.map(([, w]) => w))).slice(0, 3).join("; ") })] : []),
    ...(b.mixed.length ? [translate(L, "tplNotLinedUp", { files: few(b.notLinedUp), list: few(b.mixed) })] : []),
    ...(b.unknown.length ? [translate(L, "tplOldInputs", { list: few(b.unknown) })] : [])] : [];
  if (wrong.length) st.toast({ kind: b!.refused.length || b!.mixed.length ? "error" : "info", key: "tpl-numbers", ms: 2 ** 31 - 1, text: wrong.join(" "),
    ...(b!.mixed.length ? { action: { label: translate(L, "syncAlign"), run: () => useApp.setState({ syncFor: useApp.getState().runs.find((r) => r.name === b!.notLinedUp[0])?.id ?? null }) } } : {}) });
  const more = (res.dropped.length ? " " + translate(L, "tplLeftOut", { list: few(res.dropped) }) : "")
    + (b?.changed.length ? " " + translate(L, "tplBrought", { list: few(b.changed) }) : "") + (b?.shifted.length ? " " + translate(L, "tplShifted", { list: few(b.shifted) }) : "")
    // US-1: a made signal that could not be made again is named - it used to vanish from its plot without a word
    + (res.madeLeft?.length ? " " + translate(L, "tplMadeLeft", { list: few(res.madeLeft) }) : "")
    + (res.conditions ? " " + translate(L, "tplCondsAdded", { n: res.conditions }) : "")
    + (res.objects?.length ? " " + addedSummary(res.objects, L) : "");
  // LEAP: the tabs and plots are on screen - "N tabs, N plots opened" alone is no notice; what is not seen is
  if (!more && !undo) return;
  st.toast({ kind: "info", ms: res.dropped.length || res.madeLeft?.length || b?.changed.length || b?.shifted.length ? 12000 : undo ? 5000 : 2500,
    text: translate(L, "tplOpened", openedCounts(t.name, res, L)) + more,
    ...(undo ? { action: { label: translate(L, "undo"), run: () => useApp.getState().undo() } } : {}),
    // N5: *Why?* opens the found list with every explanation open, on the new map
    ...(res.objects?.length ? { action2: { label: translate(L, "objWhy"), run: () => {
      const p = activeTab(useApp.getState().ws).plots.find((x) => isMapPlot(x) && x.objects?.length);
      if (p) useApp.setState({ objectDialog: { plotId: p.id, why: true } });
    } } } : {}) });
}

/** U1: stop offering a template's left-out tabs. */
export function forgetMore(tpl: string) {
  useApp.getState().commit((ws) => { ws.moreTabs = (ws.moreTabs ?? []).filter((m) => m.tpl !== tpl); return ws; });
}
