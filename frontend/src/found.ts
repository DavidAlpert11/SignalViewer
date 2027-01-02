/* AU1 (owner, 2026-11-26: "the user cannot guess such a thing exists"): what the app can do by itself with a file,
   found from its signal names - one list, offered in one place (the file panel's *Found in this file* line, the
   file's right-click menu, the palette). Each find names the signals it matched (its *Why?*); the rules live in
   their own modules (desired.ts, objectDetect.ts, templates.ts) - this file only gathers them, plus the two rules of
   its own: truth and navigation of the same platform (AU2) and sensors recorded in several copies (AU3). */
import { layoutOnItsWay } from "./templateExample";
import type { RunInfo, SignalInfo } from "./api";
import { actions, activeTab, fileLabel, useApp, type MapObject, type Plot } from "./store";
import { translate, type TKey } from "./i18n";
import { unheld } from "./i18n/held";
import { isEmptyStart, openTemplateNow } from "./smartStart";
import { getPrefValue, setPref } from "./prefs";
import { openTemplates } from "./templateMenu";
import { addable, asAim, candidateObject, byPosition, heldAims, resolveFrames, candidateSource, firstSource, isAdded, objectColors, positionCounts, positionNote, addedSummary } from "./objectAdd";
import { isUnplaced } from "./flatGround";
import { setpointPairs } from "./desired";
import { classOfSegment, detectObjects, parseName, QUAT, type Candidate } from "./objectDetect";
import { api, type ChainElement, type ChainResult } from "./api";
import { CHAIN_MARK, chainTabs, stageMark } from "./chainTabs";
import { tabRun } from "./tabRun";
import { chainOpts } from "./autoSettings";
import { chainAsked } from "./standouts";
import { mapKinds, mapProfile } from "./mapProfile";
import { freeGroup } from "./frames";
import { navInputs } from "./autoEvents";
import { CHAIN_WORDS, GUIDANCE_WORDS } from "./naming";
import { effortNames, ENVELOPE_MIN_RUNS, sharedNames } from "./templates";
import { BYTE_COL } from "./messages";
import { splitPlain } from "./plainNames";
import { plotPairsAsked } from "./whichRecordings";

export type FindId = "gnc" | "pairs" | "objects" | "truthnav" | "navcheck" | "angles" | "states" | "copies" | "effort" | "bytes" | "envelope" | "flat";
export interface Find {
  id: FindId;
  n: number;
  /** what was matched, one line each ("roll_cmd → roll", "truth ↔ ins") - the *Why?* */
  why: string[];
}

const bare = (name: string) => name.replace(/ \[[^\]]*\]$/, "");
const data = (run: Pick<RunInfo, "signals">) => run.signals.filter((s) => !s.labels);

/* ---- AU2: truth and navigation of the same platform ---------------------------------------------- */

/** A prefix without its class words: the platform it belongs to ("uav1.truth" -> "uav1", "6dof" -> ""). */
export function platformOf(prefix: string): string {
  return prefix.replace(/six_dof/i, "sixdof").replace(/ground_truth/i, "groundtruth").split(/[./_]/).filter((s) => s && !["truth", "navigation"].includes(classOfSegment(s) ?? "")).join(".").toLowerCase();
}
/** Each navigation solution with the truth of its platform: the same prefix once the class words are taken out
 *  (`uav1.truth` / `uav1.nav`), or - one truth in the file - that truth for every navigation solution. */
export function truthNavPairs(cands: Candidate[]): { truth: Candidate; nav: Candidate }[] {
  const ok = cands.filter(addable);
  const truths = ok.filter((c) => c.cls === "truth"), navs = ok.filter((c) => c.cls === "navigation");
  const out: { truth: Candidate; nav: Candidate }[] = [];
  for (const nav of navs) {
    const same = truths.find((c) => platformOf(c.prefix) === platformOf(nav.prefix));
    const truth = same ?? (truths.length === 1 ? truths[0] : undefined);
    if (truth) out.push({ truth, nav });
  }
  return out;
}

/* ---- AU3: sensors in several copies ---------------------------------------------------------------- */

/** A group written with a copy number: IMU[1], imu2, gyro_3. */
const INSTANCE = /^(?:(.+?)\[(\d+)\]|(.*[A-Za-z])[_-]?(\d+))$/;
/** Fields every message has (time, its counter, the instance itself): not what makes two groups copies. */
const COMMON = /^(time|timeus|timems|timestamp|t|c|i|id|idx|index|inst|instance)$/i;
interface CopySet {
  base: string;                   // "IMU", "imu"
  copies: string[];               // "IMU[0]", "IMU[1]"
  fields: { field: string; ids: string[] }[];
}
/** The groups recorded in several copies - the same fields under a group that differs only by its number. A group
 *  numbered without brackets (imu1 / imu2) must share most of its fields with its siblings: XKF1 and XKF2 are
 *  different messages, IMU1 and IMU2 are two sensors. */
export function copySets(signals: Pick<SignalInfo, "id" | "name" | "labels">[]): CopySet[] {
  const groups = new Map<string, { base: string; bracket: boolean; copies: Map<string, Map<string, string>> }>();
  for (const s of signals) {
    if (s.labels) continue;
    const segs = bare(s.name).split(".");
    for (let i = 0; i < segs.length - 1; i++) {
      const m = INSTANCE.exec(segs[i]);
      if (!m) continue;
      const bracket = m[1] !== undefined;
      const base = bracket ? m[1] : m[3];
      const key = [...segs.slice(0, i), `${base}${bracket ? "[#]" : "#"}`].join(".");
      const g = groups.get(key) ?? { base: [...segs.slice(0, i), base].join("."), bracket, copies: new Map() };
      groups.set(key, g);
      const copy = [...segs.slice(0, i + 1)].join(".");
      const fields = g.copies.get(copy) ?? new Map<string, string>();
      g.copies.set(copy, fields);
      fields.set(segs.slice(i + 1).join("."), s.id);
      break;
    }
  }
  const num = (c: string) => Number(/(\d+)\]?$/.exec(c)?.[1] ?? 0);
  const out: CopySet[] = [];
  for (const g of groups.values()) {
    if (g.copies.size < 2) continue;
    const copies = [...g.copies.keys()].sort((a, b) => num(a) - num(b));
    const count = new Map<string, number>();
    for (const f of g.copies.values()) for (const k of f.keys()) if (!COMMON.test(k)) count.set(k, (count.get(k) ?? 0) + 1);
    const shared = [...count].filter(([, n]) => n >= 2).map(([k]) => k);
    if (!shared.length) continue;
    const least = Math.min(...[...g.copies.values()].map((f) => [...f.keys()].filter((k) => !COMMON.test(k)).length || 1));
    if (!g.bracket && (shared.length < 2 || shared.length < 0.6 * least)) continue;
    out.push({ base: g.base, copies, fields: shared.map((field) => ({ field, ids: copies.map((c) => g.copies.get(c)!.get(field)).filter((x): x is string => !!x) })) });
  }
  return out;
}

/* ---- N3: roll / pitch / yaw from a quaternion ------------------------------------------------------- */

/** N3 (owner, 2026-12-08: "no angles - find them from the quaternions"): every group with a whole quaternion (qw..qz,
 *  q0..q3, q[0]..q[3], q_w...) and no roll / pitch / yaw of its own - the names of objectDetect.ts, so the guide and the
 *  map agree. ids: w, x, y, z. */
export function quaternionGroups(run: Pick<RunInfo, "signals">): { prefix: string; ids: [string, string, string, string] }[] {
  const groups = new Map<string, Partial<Record<string, string>>>();
  const withAngles = new Set<string>();
  for (const s of data(run)) {
    const hit = parseName(s.name).hit;
    if (!hit) continue;
    if (ANGLES.has(hit.role)) withAngles.add(hit.prefix);
    if (!QUAT.includes(hit.role)) continue;
    const g = groups.get(hit.prefix) ?? {};
    g[hit.role] ??= s.id;
    groups.set(hit.prefix, g);
  }
  return [...groups].filter(([p, g]) => !withAngles.has(p) && QUAT.every((r) => g[r]))
    .map(([prefix, g]) => ({ prefix, ids: QUAT.map((r) => g[r]!) as [string, string, string, string] }));
}
const ANGLES = new Set<string>(["roll", "pitch", "yaw"]);

/** N9: the guidance signals of a file - under a group with a guidance word (gdn., guidance., wp., mission....) */
export function guidanceSignals(run: Pick<RunInfo, "signals">): string[] {
  const words = new Set(GUIDANCE_WORDS);
  const is = (seg: string) => words.has(seg.toLowerCase().replace(/\[[^\]]*\]$/, "").replace(/_?\d+$/, ""));
  return data(run).filter((s) => s.name.split(/[./]/).slice(0, -1).some(is) || splitPlain(s.name).group.some(is)).map((s) => s.id);
}
/** N9 / N16: which stages of the chain a file has, from its names (the server's plan is the same - chain_names.json):
 *  the 6-DOF (a truth object), sensors, navigation (a solution with a truth or an IMU to check it against), guidance,
 *  control (command / response pairs), actuators, the mixer */
export function gncLayers(run: RunInfo): string[] {
  const out: string[] = [];
  const cands = detectObjects(run).candidates;
  const groups = data(run).map((s) => s.name.split(/[./]/).slice(0, -1).map((g) => g.toLowerCase().replace(/\[[^\]]*\]$/, "").replace(/\d+$/, "")));
  const has = (words: string[]) => groups.some((g) => g.some((w) => words.includes(w)));
  if (cands.some((c) => c.cls === "truth" && addable(c))) out.push("sixdof");
  const sensorWords = Object.entries(CHAIN_WORDS.sensors).filter(([k]) => k !== "gps" && k !== "imu").flatMap(([, ws]) => ws);
  if (has(sensorWords)) out.push("sensors");
  if (navInputs(run) || truthNavPairs(cands).length) out.push("navigation");
  const loops = setpointPairs(data(run).map((s) => s.id)).map((p) => loopLayer(p.measured.slice(p.measured.indexOf("/") + 1)));
  // FI 6: an altitude / speed / course loop is guidance too (ArduPilot's CTUN.DAlt / CTUN.Alt), as the server's plan says
  if (guidanceSignals(run).length || loops.includes("guidance")) out.push("guidance");
  if (loops.length) out.push("control");
  if (effortNames(run).length) out.push("actuators");
  if (has(CHAIN_WORDS.layers.mixer)) out.push("mixer");
  return out;
}
/** A command / response loop's layer from its response's name - the server's chain.layer_of / kind_of on the same
 *  word list: the innermost group word of a layer, else the kind (altitude, speed, course... are guidance). */
function loopLayer(name: string): string {
  const segs = name.replace(/ \[[^\]]*\]$/, "").split(/[./]/).filter(Boolean);
  const norm = (g: string) => g.toLowerCase().replace(/\[[^\]]*\]$/, "").replace(/\d+$/, "").replace(/^_+|_+$/g, "") || g.toLowerCase();
  const group = segs.slice(0, -1).map(norm), leaf = (segs.at(-1) ?? "").toLowerCase();
  const p = splitPlain(name), more = p.group.map(norm);                 // GEN: what the name says in plain words, where as written it says nothing
  for (const gs of [group, more]) for (const g of [...gs].reverse())
    for (const [layer, ws] of Object.entries(CHAIN_WORDS.layers)) if ((ws as string[]).includes(g)) return layer === "mixer" ? "actuators" : layer;
  const kind = loopKind(group, leaf) ?? loopKind(more, p.leaf);
  if (kind && CHAIN_WORDS.guidance_kinds.includes(kind)) return "guidance";
  return kind === "actuator" ? "actuators" : "control";
}

/** A loop's kind (attitude, rate, speed, a servo...) from its group and its leaf - the server's chain.kind_of. */
function loopKind(group: string[], leaf: string): string | undefined {
  const kinds = CHAIN_WORDS.kinds as Record<string, string[]>;
  if (group.some((g) => CHAIN_WORDS.rate_groups.includes(g))) return "rate";
  return Object.keys(kinds).find((k) => kinds[k].includes(leaf))
    ?? leaf.split("_").filter((x) => x.length > 1).map((tok) => Object.keys(kinds).find((k) => kinds[k].includes(tok))).find(Boolean);
}

/** FI 6: a file is checked as a run, *End to end*, with the evidence of a vehicle - every stage it has is judged by itself,
 *  a stage it has not is said (owner, 2026-12-25; the server's chain.is_chain): a guidance stage; a truth with a motion of its
 *  own; a navigation solution with something beside it; loops that hold an attitude or a body rate. Two command / response
 *  loops and an output (a pump's speed and current) are loops, not a chain. */
function isChain(run: RunInfo): boolean {
  if (guidanceSignals(run).length) return true;
  const c = detectObjects(run).candidates.filter((x) => addable(x) && !x.aim), of = (k: string) => c.filter((x) => x.cls === k);
  if (of("truth").some((x) => of("navigation").length || x.picks.vn || x.picks.ve || x.picks.roll)) return true;
  if (of("navigation").length > 1 || of("navigation").length && of("receiver").length) return true;
  return setpointPairs(data(run).map((s) => s.id)).some((p) => {
    const n = p.measured.slice(p.measured.indexOf("/") + 1).replace(/ \[[^\]]*\]$/, ""), segs = n.toLowerCase().split(/[./]/), q = splitPlain(n);
    const kind = loopKind(segs.slice(0, -1).map((g) => g.replace(/\d+$/, "")), segs.at(-1)!) ?? loopKind(q.group, q.leaf) ?? "", layer = loopLayer(n);
    // a speed that is held is a pump's and a motor's as well: alone it says nothing of a vehicle
    return layer === "control" ? ["attitude", "rate"].includes(kind) : layer === "guidance" && kind !== "speed";
  });
}

/** Which of a run's objects its map opens with, and what its navigation is compared with (null: not known, or nothing was said). */
function shownFirst(run: RunInfo, cands: Candidate[], ch: ChainResult | null): { objs: Candidate[]; ref: string | null } {
  const flown = cands.some((c) => c.cls === "truth" || c.cls === "navigation");
  // ... except the receiver the navigation is compared with where there is no truth: what is said over the map is on it
  const ref = (ch?.answer?.said ? ch.answer.ref : null) ?? null;
  // ... and one that the headline accuses: a map that says "gnss is late" shows the gnss
  const named = new Set((ch?.answer?.front?.list?.items ?? []).slice(0, 1).flatMap((q) => q.signals.map((n) => `${run.id}/${n}`)));
  return { objs: cands.filter((c) => !(flown && c.cls === "receiver") || c.name === ref || ch?.answer?.nav.some((n) => n.of === c.name) || [c.picks.lat, c.picks.px].some((p) => p && named.has(p.id))), ref };
}

/** The map can be drawn before the run is checked: every object has a place of its own in the recording. One that hangs on a start
 *  written elsewhere waits for the check, which says how high that start is. */
const placedAlready = (run: RunInfo) => {
  const cands = detectObjects(run).candidates.filter((c) => addable(c) && !onSomeMap(c));
  return cands.length > 0 && !cands.some((c) => c.origin);
};

/** The map in a tab (undefined: the tab was closed, or its map emptied, meanwhile). */
const mapIn = (tabId: string) => useApp.getState().ws.tabs.find((x) => x.id === tabId)?.plots.find((p) => p.objects?.length);
const pairOf = (p: Plot) => JSON.stringify([p.primaryObject, p.relatedObjects]);

type Heights = NonNullable<NonNullable<ChainResult["answer"]>["heights"]>;
/** Is anything in it not above the sea, as it would be drawn by itself? */
const readElsewhere = (h: Heights | null | undefined) => !!h && (h.ref === "home" || h.ref === "ground" || Object.values(h.of ?? {}).includes("home"));
/** An object drawn with its heights as the server read them: each by itself (a receiver above the sea beside a truth from its start). */
export function drawAs(o: MapObject, h: Heights): void {
  const ref = h.of?.[o.lat] ?? h.ref;
  if (ref === "ground") o.alt = null;
  else if (ref === "home") { o.altRef = "home"; if (h.guess) o.altGuess = true; }
}

/** The check's answer on a map that was drawn before it: what the heights are above, the receiver it speaks of, the pair it compares.
 *  `drawn`: the map as it was drawn - what a person changed on it since stays as they left it. */
async function settleRunMap(run: RunInfo, ch: ChainResult, tabId: string, drawn: Plot): Promise<void> {
  const plotNow = () => mapIn(tabId);
  const plot = plotNow();
  if (!plot) return;
  const cands = detectObjects(run).candidates.filter(addable), { objs, ref } = shownFirst(run, cands, ch);
  // only what the answer speaks of and the first picture had not: an object a person took off meanwhile is not put back
  const before = new Set(shownFirst(run, cands, null).objs), more = objs.filter((c) => !before.has(c) && !isAdded(c, plot, derivedSignals()));
  if (more.length) await addFoundObjects(more, plot.id);
  const now = plotNow();
  if (!now) return;
  if (pairOf(now) === pairOf(drawn)) pairRefNav(plot.id, cands, ch.answer?.nav[0]?.of ?? ref, ch.answer?.nav[0]?.name);
  const high = ch.answer?.heights;
  if (readElsewhere(high)) useApp.getState().commit((ws) => {
    for (const o of ws.tabs.find((x) => x.id === tabId)?.plots.find((p) => p.id === plot.id)?.objects ?? []) {
      const was = drawn.objects?.find((x) => x.id === o.id);
      if (!o.lat.startsWith(`${run.id}/`) || (was && (was.alt !== o.alt || was.altRef !== o.altRef))) continue;
      drawAs(o, high!);
    }
    return ws; });
}

/** The map of a run in a tab of its own (null: nothing in it has a place). */
async function drawRunMap(run: RunInfo, ch: ChainResult | null): Promise<string | null> {
  const L = useApp.getState().lang;
  // WA-5 (owner, 2026-12-24): the map first, on its own - the truth, the navigation solutions, the waypoints and the target;
  // a receiver's track (its noise hides the others) is one press away in the map's + Add an object. The truth is the
  // reference and the first navigation solution is measured against it. Then the navigation, then the other stages
  const cands = detectObjects(run).candidates.filter((c) => addable(c) && !onSomeMap(c));
  const high = ch?.answer?.heights;
  // local metres that nothing places: on a plain ground, in metres; and those whose corner's altitude does not fit the ground there stand
  // on it as they are written, above their own corner
  const nowhere = !cands.length && !!ch?.plan.unplacedLocal?.length;
  if (nowhere) cands.push(...detectObjects(run).candidates.filter((c) => (c.pos === "ned" || c.pos === "enu") && !c.origin && !c.badUnit && !onSomeMap(c)).map((c) => ({ ...c, origin: { at: [0, 0, 0] as [number, number, number], via: "", rule: "site" as const } })));
  else if (high?.ref === "home" && high.corner !== undefined) for (const [i, c] of cands.entries()) if (c.origin?.at) cands[i] = { ...c, origin: { ...c.origin, at: [c.origin.at[0], c.origin.at[1], 0] } };
  const { objs, ref } = shownFirst(run, cands, ch);
  let mapTab: string | null = null;
  if (objs.length) {
    if (!isEmptyStart()) actions.addTab();
    const at = activeTab(useApp.getState().ws).id;
    const { plotId } = await addFoundObjects(objs);
    if (plotId) { mapTab = at; actions.renameTab(at, translate(L, "modeGeo")); pairRefNav(plotId, cands, ch?.answer?.nav[0]?.of ?? ref, ch?.answer?.nav[0]?.name); }
    useApp.getState().commit((ws) => { const tb = ws.tabs.find((x) => x.id === mapTab); if (tb) tb.check = "map";
      // WA-7: read in space, and nothing over it but the vehicle and its modes - the boxes are a press away in its bar
      for (const p of tb?.plots ?? []) if (p.id === plotId) Object.assign(p, { relief: true, relHidden: true, showReadout: false });
      // GEN 7: a track is never drawn under the ground - the server says what its heights are above, the object's window changes it
      if (nowhere) for (const p of tb?.plots ?? []) if (p.id === plotId) p.ground = "grid";
      if (readElsewhere(high)) for (const p of tb?.plots ?? []) if (p.id === plotId) for (const o of p.objects ?? [])
        if (o.lat.startsWith(`${run.id}/`) || high!.corner !== undefined) drawAs(o, high!);
      return ws; });
  }
  return mapTab;
}

/** GEN 7: a recording in local metres whose start was typed: its map, first among the tabs of its check. */
export async function placeRun(runId: string): Promise<void> {
  const st = useApp.getState(), run = st.runs.find((r) => r.id === runId);
  if (!run) return;
  const ch = await api.chain(runId, st.lang, chainOpts(st.autoEvents)).catch(() => null);
  // it was drawn somewhere else (or on no place at all): that map goes, and the new one stands where it stood
  const was = st.ws.tabs.findIndex((x) => x.check === "map" && tabRun(x, st.runs) === runId), old = st.ws.tabs[was];
  const made = [...new Set((old?.plots ?? []).flatMap((p) => p.objects ?? []).flatMap((o) => [o.lat, o.lon, o.alt ?? ""]))].filter((i) => i.startsWith("derived/"));
  if (old) useApp.getState().commit((ws) => { const x = ws.tabs.find((q) => q.id === old.id); if (x) for (const p of x.plots) p.objects = []; return ws; });
  const tab = await drawRunMap(run, ch);
  if (old && tab) {
    actions.closeTab(old.id);
    for (const i of made) await api.deleteDerived(i.slice("derived/".length)).then((r) => useApp.setState({ runs: r.runs })).catch(() => { /* another plot has it */ });
  }
  if (tab) actions.moveTab(tab, Math.max(0, was));
  if (ch) useApp.setState((s) => ({ chainOf: { ...s.chainOf, [runId]: { lang: st.lang, version: run.version ?? "", res: ch } } }));
  if (tab) actions.switchTab(tab);
}

/** N16 (owner, 2026-12-08: "an end-to-end solution with automatic built-in plots - the user only sets up his recording"):
 *  the chain checked on the server (/api/chain), then a tab per stage it has (chainTabs.ts: each element a plot titled
 *  with its status, the command dashed, the mode as a lane), after the map (truth, solutions, waypoints, target) and
 *  the navigation's consistency checks; and the events. The toast says what was found and opens the report with the
 *  final table. Without the server's answer: the tabs from the names alone (N9). */
async function endToEnd(run: RunInfo) {
  const st = useApp.getState();
  const L = st.lang;
  // AF2: the kind the map's objects were set to judges the chain, as a report's [[profile X]] does
  // (the answer is put where the line reads it as part of the question itself: whoever waits for the check finds it there)
  const asked = chainAsked(run.id, api.chain(run.id, L, chainOpts(st.autoEvents), undefined, mapProfile(mapKinds(st.ws.tabs))).then((res) => {
    if (useApp.getState().runs.some((r) => r.id === run.id)) useApp.setState((s) => ({ chainOf: { ...s.chainOf, [run.id]: { lang: L, version: run.version ?? "", res } } }));
    return res;
  })).catch(() => null);
  // 2.0: the picture does not wait for the check (seconds on a long run): it is drawn at once, and the answer is put on it when it comes
  const early = placedAlready(run) ? await drawRunMap(run, null) : null;
  const drawn = early ? mapIn(early) : undefined;
  if (early) useApp.setState((s) => (s.starting?.runId === run.id ? { starting: null } : {}));      // there is a picture: nothing is "being prepared"
  const ch: ChainResult | null = await asked;
  if (!useApp.getState().runs.some((r) => r.id === run.id)) return;      // closed meanwhile
  if (early && ch && drawn) await settleRunMap(run, ch, early, drawn);
  // a map drawn early and closed, emptied or undone meanwhile is what the person wanted: it is not drawn again
  const mapTab = early ? (mapIn(early) ? early : null) : await drawRunMap(run, ch);
  // a person who went to another tab meanwhile - of this recording or another - is not brought back: the tabs are made, and stand.
  // Where they are is asked right before tabs are made, not remembered from earlier: they may have gone on from there
  const here = () => activeTab(useApp.getState().ws).id;
  let mine = mapTab ?? here(), moved = false;                               // mine: where the app left them
  const theirs = () => { moved ||= here() !== mine; return moved ? here() : null; };
  let kept: string | null = null, made = false;
  // with a map, its tabs are made behind it: the map is never taken from under the person and built again
  const stay = !!mapTab;
  await navigationCheck(run, ch, () => { made = true; kept = theirs(); }, stay);
  const back = (id: string | null) => { if (id && useApp.getState().ws.tabs.some((x) => x.id === id)) actions.switchTab(id); };
  if (kept) back(kept);
  else if (made) mine = here();
  const tabs = ch ? chainTabs(ch, (k) => { const w = `chkIs_${k}`, s = translate(L, w as TKey); return s === w ? "" : s; }) : [];
  if (ch && tabs.length) await turnsDrawn(tabs, ch);
  const go = theirs() ?? mapTab;
  if (ch && tabs.length) actions.plotTabs(tabs, stay);
  else endToEndByNames(run, stay);
  if (!ch) useApp.getState().toast({ kind: "error", text: translate(L, "gncCheckFailed") });
  back(go);
  // IN1: the site the mission is judged against - its bodies and points to inspect on every map
  if (ch?.site?.places.length) actions.addPlaces(ch.site.places, "session", true);
  if (ch?.site?.error) useApp.getState().toast({ kind: "error", text: translate(L, "gncSiteError", { e: ch.site.error }) });
  // N16b: a recording that ends in the air: its fall to the ground is a prediction nobody recorded - offered, not drawn (Tools, Ctrl+K: fallOffers)
  // IN6: the mission's coverage and clearance as signals - last, so the maps above stay in the chain's own tabs
  if ((ch?.site?.file || ch?.site?.placed?.length) && ch.stages.mission) await missionSignals(run, ch.site, ch.stages.mission.elements);
  void import("./autoEvents").then((m) => m.autoEventsOf(run.id)).then(() => {
    const now = useApp.getState();
    if (!ch) return;                                  // (said above: the check could not be made)
    // what was found is said over the tabs, from one list; counts of another kind here would say something else
    now.toast({ kind: "info", text: translate(L, "gncChainDone"),
      action: { label: translate(L, "gncChainReport"), run: () => { void import("./reportReady").then((m) => m.openAutoReport("chain")); } } });
  });
}

/** The map's pair (nothing asked): what the navigation is compared with (the server's answer) the reference, the solution
 *  that went farthest from it the compared one; without an answer the truth and its first solution. */
function pairRefNav(plotId: string, cands: Candidate[], ref?: string | null, nav?: string) {
  const by = (n?: string | null) => cands.find((c) => n && c.name === n);
  const [r, v] = [by(ref), by(nav)];
  const pair = r && v ? { truth: r, nav: v } : truthNavPairs(cands)[0];
  const plot = useApp.getState().ws.tabs.flatMap((tb) => tb.plots).find((p) => p.id === plotId);
  const idOf = (c: Candidate) => plot?.objects?.find((o) => firstSource(o, derivedSignals()) === candidateSource(c))?.id;
  const P = pair && idOf(pair.truth), S = pair && idOf(pair.nav);
  if (P && S) { actions.setObjectPair(plotId, P, S); useApp.setState({ compareOffer: null }); }
}

/** The navigation is compared with another object now (`name`; null: the usual choice): the map the run opened on shows
 *  it - added when it is not there - and measures from it. */
export async function showReference(runId: string, name: string | null) {
  const st = useApp.getState();
  const run = st.runs.find((r) => r.id === runId);
  const plot = st.ws.tabs.filter((tb) => tb.check === "map" || tb.check === "look").flatMap((tb) => tb.plots)
    .find((p) => (p.mode === "geo" || p.mode === "3d") && p.objects?.some((o) => o.lat.startsWith(`${runId}/`)));
  if (!run || !plot) return;
  const cands = detectObjects(run).candidates.filter(addable);
  const ref = name ? cands.find((c) => c.name === name) : undefined;
  if (ref && !isAdded(ref, plot, derivedSignals())) await addFoundObjects([ref], plot.id);
  const nav = cands.find((c) => c.cls === "navigation" && c !== ref);
  pairRefNav(plot.id, cands, name, nav?.name);
}

/** N9: the layers' tabs from the names alone - Guidance (its signals, its own command / response pairs), Control (each
 *  pair, the command dashed), Actuators (each in a plot of its own). */
function endToEndByNames(run: RunInfo, stay: boolean) {
  const st = useApp.getState();
  const L = st.lang;
  const nameOf = (id: string) => leaf(id);
  const states = run.signals.filter((s) => s.labels).map((s) => s.id);
  const pairs = setpointPairs(data(run).map((s) => s.id));
  const g = guidanceSignals(run);
  const inPairs = new Set(pairs.flatMap((p) => [p.setpoint, p.measured]));
  const tabs: Parameters<typeof actions.plotTabs>[0] = [];
  const gPairs = pairs.filter((p) => g.includes(p.setpoint) || g.includes(p.measured));
  const gPlots = [...gPairs.map((p) => ({ title: `${nameOf(p.setpoint)} → ${nameOf(p.measured)}`, ids: [p.setpoint, p.measured] })),
    ...g.filter((id) => !inPairs.has(id)).map((id) => ({ title: nameOf(id), ids: [id] }))];
  if (gPlots.length) tabs.push({ name: translate(L, "gncGuidance"), plots: gPlots.slice(0, 12), lanes: states.slice(0, 1) });
  const cPairs = pairs.filter((p) => !gPairs.includes(p));
  if (cPairs.length) tabs.push({ name: translate(L, "gncControl"), plots: cPairs.slice(0, 12).map((p) => ({ title: `${nameOf(p.setpoint)} → ${nameOf(p.measured)}`, ids: [p.setpoint, p.measured] })), lanes: states.slice(0, 1) });
  const eff = effortNames(run).map((n) => `${run.id}/${n}`);
  if (eff.length) tabs.push({ name: translate(L, "gncActuators"), plots: eff.slice(0, 12).map((id) => ({ title: nameOf(id), ids: [id] })), lanes: states.slice(0, 1) });
  if (tabs.length) actions.plotTabs(tabs, stay);
}

/** The solution the navigation's answer speaks of, and what it was compared with - the truth, a receiver, or, with neither, the
 *  middle of the other solutions (backend/svcore/reference.py `together`): the screen draws the number the sentence says. */
const accusedNav = (ch: ChainResult): { name: string; refs: string[] } | null => {
  const a = ch.answer, g = a?.together;
  if (a?.ref && a.nav[0]) return { name: a.nav[0].name, refs: [a.nav[0].of ?? a.ref] };
  if (a?.kind !== "none" || !g) return null;
  return g.odd ? { name: g.odd, refs: g.names.filter((n) => n !== g.odd) } : { name: g.pair[0], refs: [g.pair[1]] };
};
/** GEN 8: how far that solution was from what it is compared with, over time (m, on the ground, by the Earth's
 *  own radii there) - the first question about a navigation is not whether it agrees with itself. null: nothing to compare with. */
async function positionError(run: RunInfo, ch: ChainResult): Promise<{ id: string; up?: string; name: string; ref: string | null } | null> {
  const c = detectObjects(run).candidates, of = (n?: string | null) => c.find((x) => n && x.name === n && ((x.pos === "lla" && x.picks.lat && x.picks.lon) || (x.pos === "ned" || x.pos === "enu") && x.picks.px && x.picks.py));
  const who = accusedNav(ch), nav = of(who?.name), refs = (who?.refs ?? []).map(of).filter((x): x is Candidate => !!x);
  if (!who || !nav || !refs.length || refs.length < who.refs.length || refs.some((r) => r === nav || r.pos !== nav.pos)) return null;
  const local = nav.pos !== "lla", [y, x, z] = local ? (["px", "py", "pz"] as const) : (["lat", "lon", "alt"] as const);
  const text = `${nav.name} − ${refs.map((r) => r.name).join(" / ")}`;
  // the middle of what it is compared with: the inputs k, k + step, ... (one: itself)
  const mid = (k: number, step: number) => (refs.length > 1 ? `((${refs.map((_r, i) => `v${k + i * step}`).join(" + ")}) / ${refs.length})` : `v${k}`);
  // the error is a signal of its own: over the ground, and its height with its sign
  const up = async (grp: string) => {
    const a = refs.map((r) => r.picks[z]?.id), b = nav.picks[z]?.id;
    if (!b || a.some((i) => !i)) return undefined;
    const r = await api.createDerived("expr", [b, ...a as string[]], { expr: nav.pos === "ned" ? `${mid(1, 1)} - v0` : `v0 - ${mid(1, 1)}`, text, group: grp }, `${grp}.height`, "m");
    useApp.setState({ runs: r.runs });
    return r.id;
  };
  const la = mid(2, 2), lo = mid(3, 2), e2 = `(1 - 0.00669438 * sin(rad(${la})) * sin(rad(${la})))`;
  const expr = local ? `hypot(v0 - ${la}, v1 - ${lo})` : `hypot(rad(v0 - ${la}) * 6335439.327 / ${e2} ** 1.5, rad(v1 - ${lo}) * 6378137 / sqrt(${e2}) * cos(rad(${la})))`;
  const grp = freeGroup(checkGroup(nav.name), useApp.getState().runs, ["position", "height"]);
  try {
    const r = await api.createDerived("expr", [nav.picks[y]!.id, nav.picks[x]!.id, ...refs.flatMap((q) => [q.picks[y]!.id, q.picks[x]!.id])], { expr, text, group: grp }, `${grp}.position`, "m");
    useApp.setState({ runs: r.runs });
    return { id: r.id, up: await up(grp).catch(() => undefined), name: nav.name, ref: refs.length > 1 ? null : refs[0].name };
  } catch { return null; }                                                      // the tab stands with its other plots
}
/** The group of what the app works out of a solution, in the screen's language. */
const checkGroup = (name: string) => unheld(translate(useApp.getState().lang, "navCheckGroup", { name })).replace(/\//g, "∕");

/** GEN 8: a course or a heading that passes north is drawn as it turns, not from 0 to 360 and back: its command made continuous,
 *  and the response at its nearest turn to it. */
async function turnsDrawn(tabs: ReturnType<typeof chainTabs>, ch: ChainResult): Promise<void> {
  const w = (k: "turnGroup" | "turnCommand" | "turnAnswer", v?: Record<string, string>) => translate(useApp.getState().lang, k, v);
  for (const e of Object.values(ch.stages).flatMap((s) => s?.elements ?? [])) {
    const n = (e.numbers ?? {}) as { turn?: number };
    if (!n.turn || e.ids.length !== 2) continue;
    const plot = tabs.flatMap((x) => x.plots.map((p) => ({ x, p }))).find(({ p }) => p.ids.length === 2 && e.ids.every((i) => p.ids.includes(i)));
    if (!plot) continue;
    const [sp, ms] = e.ids, half = n.turn / 2, grp = freeGroup(w("turnGroup", { name: e.element }).replace(/[./]/g, "∕"), useApp.getState().runs, [w("turnCommand"), w("turnAnswer")]);
    try {
      const a = await api.createDerived("expr", [sp], { expr: `unwrap(v0, ${n.turn})`, text: `unwrap({${leaf(sp)}})`, group: grp }, `${grp}.${w("turnCommand")}`);
      const b = await api.createDerived("expr", [ms, sp], { expr: `unwrap(v1, ${n.turn}) + (v0 - v1 + ${half}) - ${n.turn} * floor((v0 - v1 + ${half}) / ${n.turn}) - ${half}`, text: `{${leaf(ms)}}`, group: grp }, `${grp}.${w("turnAnswer")}`);
      useApp.setState({ runs: b.runs });
      plot.p.ids = [b.id, a.id];
      plot.x.look = { ...plot.x.look, [a.id]: { lineStyle: "dash" } };
    } catch { /* drawn as it is recorded */ }
  }
}

/** N7: the navigation's consistency checks as signals - each residual's size over time (op "navcheck") in a plot of its
 *  own with its threshold (Settings ▸ Events found by themselves) as the plot's limit, in a new tab; the stretches over it
 *  are in the events too. */
async function navigationCheck(run: RunInfo, ch: ChainResult | null = null, before?: () => void, stay = false): Promise<string[]> {
  const nav = navInputs(run, ch && accusedNav(ch)?.name);
  const st = useApp.getState();
  const off = ch ? await positionError(run, ch) : null;      // first how far it was from what it is compared with, then its own soundness
  if (!nav && !off) return [];
  const o = st.autoEvents;
  const grp = freeGroup(checkGroup(nav?.name ?? off!.name), st.runs, (nav?.checks ?? []).map((c) => c.check));
  const made: { id: string; check: "posvel" | "velimu" | "gyroatt" }[] = [];
  for (const c of nav?.checks ?? []) {
    const r = await api.createDerived("navcheck", c.ids, { ...c.params, check: c.check, part: "mag", group: grp }, `${grp}.${c.check}`);
    useApp.setState({ runs: r.runs });
    made.push({ id: r.id, check: c.check });
  }
  if (!made.length && !off) return [];
  // what the answer speaks of is the first plot: the height's error where the height is what left
  const high = ch?.answer?.front?.list?.items.find((q) => q.stage === "navigation")?.id.match(/^(left:up|height):/);
  const errors = (e: NonNullable<typeof off>) => {
    const title = (k: "off" | "high") => (e.ref === null ? translate(st.lang, `navTitle_${k}Mid`, { name: e.name }) : translate(st.lang, `navTitle_${k}`, { name: e.name, ref: e.ref }));
    const own = [{ title: title("off"), ids: [e.id] }, ...(e.up ? [{ title: title("high"), ids: [e.up] }] : [])];
    return high && own[1] ? [own[1], own[0]] : own;
  };
  // only the physics model is recorded: it is checked against itself, and no navigation is said to be there
  const model = !!ch && !ch.plan.stages.includes("navigation");
  // (its mark, as every other stage's tab has one: without it the navigation read as passed)
  const mark = ch ? `${stageMark(ch, model ? "sixdof" : "navigation")} ` : "";
  before?.();
  actions.plotTabs([{ name: mark + translate(st.lang, model ? "fndModelTab" : "fndNavTab"), check: model ? "sixdof" : "navigation", cols: 1, ...(off && made.length > 1 ? { fold: 1 } : {}), plots: [
    ...(off ? errors(off) : []),
    ...made.map((m) => ({ title: translate(st.lang, `navTitle_${m.check}` as TKey), ids: [m.id] }))] }], stay);
  // each residual's threshold as its limit: drawn, and its stretches among the events
  useApp.getState().commit((ws) => {
    for (const tb of ws.tabs) for (const p of tb.plots) for (const s of p.signals) {
      const m = made.find((x) => x.id === s.sig);
      if (m) s.limits = { lo: null, hi: o[m.check] };
    }
    return ws;
  });
  return made.map((m) => m.id);
}

/** IN6: the mission's coverage (% of the site's points seen so far) and clearance (m to the nearest body) as signals
 *  (op "mission": the numbers the check judges, over time) in a Mission tab, each with its limit from the site file. */
async function missionSignals(run: RunInfo, site: NonNullable<ChainResult["site"]>, els: ChainElement[]): Promise<string[]> {
  const st = useApp.getState();
  const grp = freeGroup(unheld(translate(st.lang, "missionGroup")), st.runs, ["coverage", "clearance"]);
  const made: { id: string; lo: number | null; hi: number | null; title: string }[] = [];
  for (const e of els) {
    if ((e.kind !== "coverage" && e.kind !== "clearance") || !e.sources?.ids.length) continue;
    const out = e.kind;
    try {
      const r = await api.createDerived("mission", e.sources.ids, { roles: e.sources.roles, ...(site.file ? { site: site.file } : {}), ...(site.placed?.length ? { models: site.placed } : {}), out, group: grp }, `${grp}.${out}`);
      useApp.setState({ runs: r.runs });
      const n = (e.numbers ?? {}) as { limit?: number };
      made.push({ id: r.id, lo: n.limit ?? null, hi: null, title: `${CHAIN_MARK[e.status] ?? ""} ${translate(st.lang, out === "coverage" ? "fndMissionCov" : "fndMissionClear")}`.trim() });
    } catch { /* the check says it in the report */ }
  }
  if (!made.length) return [];
  actions.plotTabs([{ name: translate(st.lang, "fndMissionTab", { file: fileLabel(st.runs, run.id) }), cols: 1, plots: made.map((m) => ({ title: m.title, ids: [m.id] })) }]);
  useApp.getState().commit((ws) => {
    for (const tb of ws.tabs) for (const p of tb.plots) for (const s of p.signals) {
      const m = made.find((x) => x.id === s.sig);
      if (m && m.lo != null) s.limits = { lo: m.lo, hi: m.hi };
    }
    return ws;
  });
  return made.map((m) => m.id);
}

/** N3: roll / pitch / yaw (degrees, aerospace order) of each quaternion group as formulas (q2roll / q2pitch / q2yaw -
 *  editable, made again with the file), one group per quaternion, in a new tab. */
async function anglesFromQuaternions(run: RunInfo): Promise<string[]> {
  const st = useApp.getState();
  const many = st.runs.filter((r) => r.format !== "derived").length > 1;
  const ref = (id: string) => { const n = id.slice(id.indexOf("/") + 1); return many ? `{${fileLabel(st.runs, run.id)}:${n}}` : `{${n}}`; };
  const made: string[] = [];
  for (const g of quaternionGroups(run)) {
    const grp = freeGroup(unheld(translate(st.lang, "eulerGroup", { name: g.prefix || fileLabel(st.runs, run.id) })).replace(/\//g, "∕"), useApp.getState().runs, ["roll", "pitch", "yaw"]);
    const args = g.ids.map(ref).join(", ");
    for (const a of ["roll", "pitch", "yaw"]) {
      const r = await api.createDerived("expr", [...g.ids], { expr: `q2${a}(v0, v1, v2, v3)`, text: `q2${a}(${args})`, group: grp, ...(many ? { pinned: [0, 1, 2, 3] } : {}) }, `${grp}.${a}`);
      useApp.setState({ runs: r.runs });
      made.push(r.id);
    }
  }
  if (made.length) actions.plotSignalsInNewTab(made, translate(st.lang, "fndAnglesTab"));
  return made;
}

/* ---- everything found in one file ------------------------------------------------------------------ */

const EFFORT_WORD = /effort|actuat|motor|servo|valve|throttle|pwm|duty|torque|rc_?out/i;
/** C4 (student review): a homework step file's lone `u` (or `x.out`) is an input, not news - the *Found* line names
 *  actuators when one says so by its name (motor, servo, throttle...) or when there are several. */
export function effortWorthSaying(names: string[]): boolean {
  return names.length >= 2 || names.some((n) => EFFORT_WORD.test(n.split(/[./]/).pop() ?? n));
}

const MAX_WHY = 12;
const cut = (xs: string[]) => (xs.length > MAX_WHY ? [...xs.slice(0, MAX_WHY), `… +${xs.length - MAX_WHY}`] : xs);
const leaf = (id: string) => bare(id.slice(id.indexOf("/") + 1));

/** What the app can do by itself with this file. `onMap`: whether an object candidate is already on a map (it is
 *  then not offered again); `runs`: every open file (the finds of several files: an envelope). */
export function findIn(run: RunInfo, runs: RunInfo[], onMap: (c: Candidate) => boolean = () => false): Find[] {
  const out: Find[] = [];
  const pairs = setpointPairs(data(run).map((s) => s.id));
  // N9: end to end - every layer it has of guidance, control, actuators, navigation: one click opens them all
  const layers = gncLayers(run);
  // (FI 6) with the evidence of a chain, never two generic loops
  // INS-L: with a site beside it to be judged against, a truth and a navigation are checked as a run too - the map first
  if (isChain(run)) out.push({ id: "gnc", n: layers.length, why: layers });
  if (pairs.length) out.push({ id: "pairs", n: pairs.length, why: cut(pairs.map((p) => `${leaf(p.setpoint)} → ${leaf(p.measured)}`)) });
  const cands = detectObjects(run).candidates.filter(addable);
  const fresh = cands.filter((c) => !onMap(c));
  if (fresh.length) out.push({ id: "objects", n: fresh.length, why: cut(fresh.map((c) => `${c.name} (${[c.picks.lat?.name ?? c.picks.px?.name, c.picks.lon?.name ?? c.picks.py?.name].filter(Boolean).join(", ")})`)) });
  // XY-1: pairs of x and y may be places: offered where nothing with a place of its own is found (the two are on no map together)
  const flat = cands.length ? [] : detectObjects(run).flat.filter((c) => isUnplaced(c) && !onMap(c));
  if (flat.length) out.push({ id: "flat", n: flat.length, why: cut(flat.map((c) => `${c.name} (${c.picks.px!.name}, ${c.picks.py!.name})`)) });
  const tn = truthNavPairs(cands);
  if (tn.length) out.push({ id: "truthnav", n: tn.length, why: tn.map((p) => `${p.truth.name} ↔ ${p.nav.name}`) });
  // N7: a navigation solution with its IMU (or a velocity of its own): its consistency checks
  const nav = navInputs(run);
  if (nav) out.push({ id: "navcheck", n: nav.checks.length, why: nav.checks.map((c) => `${c.check}: ${c.ids.map(leaf).join(", ")}`) });
  const quats = quaternionGroups(run);
  if (quats.length) out.push({ id: "angles", n: quats.length, why: cut(quats.map((g) => `${g.prefix || run.name}: ${g.ids.map(leaf).join(", ")}`)) });
  const states = run.signals.filter((s) => s.labels);
  if (states.length) out.push({ id: "states", n: states.length, why: cut(states.map((s) => bare(s.name))) });
  const copies = copySets(run.signals);
  if (copies.length) out.push({ id: "copies", n: copies.length, why: cut(copies.map((c) => `${c.copies.join(" / ")}: ${c.fields.slice(0, 4).map((f) => f.field).join(", ")}${c.fields.length > 4 ? "…" : ""}`)) });
  const effort = effortNames(run);
  if (effortWorthSaying(effort)) out.push({ id: "effort", n: effort.length, why: cut(effort.map(bare)) });
  const bytes = byteColumns(run);
  if (bytes.length >= 2) out.push({ id: "bytes", n: 1, why: [`${leaf(bytes[0])} … ${leaf(bytes[bytes.length - 1])}`] });
  // UAT: a joined recording counts once ("Envelope of 18 runs" for 3 recordings of 5 files each, joined)
  const inGroup = new Set(runs.flatMap((r) => (r.format === "group" ? r.group?.members ?? [] : [])));
  const files = runs.filter((r) => r.format !== "derived" && !inGroup.has(r.id));
  if (files.length >= ENVELOPE_MIN_RUNS) {
    const shared = sharedNames(files, ENVELOPE_MIN_RUNS);
    if (shared.length) out.push({ id: "envelope", n: files.length, why: cut(shared) });
  }
  return out;
}

/** The byte columns of a file (byte_0 … byte_N): one message per row, for Messages. */
const byteColumns = (run: Pick<RunInfo, "signals">) => data(run).filter((s) => BYTE_COL.test(bare(s.name))).map((s) => s.id);

/* ---- what a click does ------------------------------------------------------------------------------ */

/** The chip's words, by find ({n}: how many). */
export const FIND_LABEL: Record<FindId, TKey> = {
  gnc: "fndGnc",
  pairs: "fndPairs", objects: "fndObjects", truthnav: "fndTruthNav", navcheck: "fndNavCheck", angles: "fndAngles", states: "fndStates", copies: "fndCopies",
  effort: "fndEffort", bytes: "fndBytes", envelope: "fndEnvelope", flat: "fndFlat",
};
export const findLabel = (t: (k: TKey, p?: Record<string, string | number>) => string, f: Pick<Find, "id" | "n">) => (f.id === "gnc" && f.n === 1 ? t("fndGncOne") : f.id === "flat" && f.n === 1 ? t("fndFlatOne") : t(FIND_LABEL[f.id], { n: f.n }));

const derivedSignals = () => useApp.getState().runs.find((r) => r.format === "derived")?.signals ?? [];
/** Every map / 3D plot of every tab. */
const mapPlots = (): Plot[] => useApp.getState().ws.tabs.flatMap((tb) => tb.plots).filter((p) => p.mode === "geo" || p.mode === "3d");
/** The objects not on any map yet (L4: the same first recorded source, through any conversion). */
export const onSomeMap = (c: Candidate) => mapPlots().some((p) => isAdded(c, p, derivedSignals()));
const tabMap = (): Plot | undefined => activeTab(useApp.getState().ws).plots.find((p) => p.mode === "geo" || p.mode === "3d");

/** The list of what was found, on the tab's map (an empty map first when the tab has none). */
export function chooseObjects(why = false) {
  const plotId = tabMap()?.id ?? actions.addObjectsToMaps([]);
  if (plotId) useApp.setState({ objectDialog: { plotId, ...(why ? { why: true } : {}) } });
}

function say(text: string, undo = false) {
  const st = useApp.getState();
  st.toast({ kind: "info", text, ...(undo ? { undoesWs: true, action: { label: translate(st.lang, "undo"), run: () => useApp.getState().undo() } } : {}) });
}

/** N5: objects found on a map - the tab's map, a new one when it has none (P2: no position, no object). */
export async function addFoundObjects(cands: Candidate[], plotId?: string): Promise<{ plotId: string | null; left: boolean }> {
  const st = useApp.getState();
  const into = plotId ? mapPlots().find((p) => p.id === plotId) : undefined;
  const next = objectColors(into ?? tabMap());
  // N1: posx / posy / posz get the frame their values say; a local one with nowhere to place it (no origin) waits for
  // Advanced…, said in the note
  const framed = await resolveFrames(cands);
  const placeless = framed.filter((c) => c.pos !== "lla" && c.pos !== "ecef" && !c.origin);
  const { keep, none, few } = byPosition(framed.filter((c) => !placeless.includes(c)), await positionCounts(framed));
  const note = [positionNote(none, few, st.lang), placeless.length ? translate(st.lang, "objNeedsOriginNote", { list: placeless.map((c) => c.name).join(", ") }) : ""].filter(Boolean).join(" ");
  if (!keep.length) { if (note) say(note); return { plotId: null, left: true }; }
  // MT2: objects of several files on one map - each named with its file ("GPS · flight_b"), as a template does
  const many = new Set(keep.map((c) => c.runId)).size > 1;
  const objs: MapObject[] = [];
  const held = await heldAims(keep);                   // N10: waypoints, targets, impacts held between steps: points
  for (const c of keep) objs.push(asAim(await candidateObject(c, next(), many ? `${c.name} · ${fileLabel(st.runs, c.runId)}` : c.name), c, held));
  let id: string | null;
  if (into) { actions.addObjects(into.id, objs); id = into.id; } else id = actions.addObjectsToMaps(objs);
  if (id) say(addedSummary(keep, st.lang) + (note ? ` ${note}` : ""), true);
  return { plotId: id, left: none.length > 0 };       // left: what stays in the file has no position
}

/** MT2 (owner, 2026-12-08: "when several files are loaded, the map should offer to add all of them as objects"): the
 *  objects of EVERY open file not yet on this map (or, without a map, on any map) - addable ones only. */
export function allFilesFresh(plot?: Plot): Candidate[] {
  const runs = useApp.getState().runs.filter((r) => r.format !== "derived");
  const derived = derivedSignals();
  return runs.flatMap((r) => detectObjects(r).candidates.filter((c) => addable(c) && (plot ? !isAdded(c, plot, derived) : !onSomeMap(c))));
}
/** MT2: offered only when the objects come from more than one file (one file has its own offer) */
export const manyFiles = (cands: Candidate[]) => new Set(cands.map((c) => c.runId)).size > 1;

/** AU2: truth and navigation on a map (added when missing), the truth the reference, the navigation solution the
 *  compared one, and *Compare objects…* opened on them. */
async function compareTruthNav(pair: { truth: Candidate; nav: Candidate }) {
  // the map that has them both already, wherever it is; else a tab of its own - never one more plot in the tab a person stands in
  const both = (p: Plot) => [pair.truth, pair.nav].every((c) => isAdded(c, p, derivedSignals()));
  const here = tabMap();
  let plotId = (here && both(here) ? here : mapPlots().find(both))?.id ?? null;
  if (!plotId) {
    if (!here && !isEmptyStart()) { actions.addTab(); actions.renameTab(activeTab(useApp.getState().ws).id, translate(useApp.getState().lang, "fndTruthNav")); }
    plotId = (await addFoundObjects([pair.truth, pair.nav].filter((c) => !isAdded(c, tabMap(), derivedSignals())))).plotId ?? tabMap()?.id ?? null;
  }
  const plot = plotId ? useApp.getState().ws.tabs.flatMap((tb) => tb.plots).find((p) => p.id === plotId) : null;
  if (!plot) return;
  const idOf = (c: Candidate) => plot.objects?.find((o) => firstSource(o, derivedSignals()) === candidateSource(c))?.id;
  const P = idOf(pair.truth), S = idOf(pair.nav);
  if (!P || !S) return;
  actions.setObjectPair(plot.id, P, S);
  useApp.setState({ compareDialog: { plotId: plot.id }, compareOffer: null });
}

/** Mode signals as lanes: on the tab's time plots when it has some, else a tab of their own. */
function showStates(ids: string[], name: string) {
  const tab = activeTab(useApp.getState().ws);
  if (tab.plots.some((p) => (!p.mode || p.mode === "time") && p.signals.length)) {
    useApp.getState().commit((ws) => {
      const tb = activeTab(ws);
      tb.sharedStates = [...new Set([...(tb.sharedStates ?? []), ...ids])];
      return ws;
    });
  } else actions.plotSignalsInNewTab(ids, name);
}

/** A template from a file's finds: MR8 - that file's recording is preselected when several are open. */
async function template(id: string, runId?: string) { if (!(await openTemplateNow(id, runId))) openTemplates(id); }

/** Do what the find offers, on this file. */
export async function runFind(id: FindId, run: RunInfo) {
  // pressed while an example is still laying out its tabs (a slow computer): drawn after them, not into the view they replace
  await layoutOnItsWay();
  const st = useApp.getState();
  const L = st.lang;
  try {
    if (id === "gnc") await endToEnd(run);
    else if (id === "pairs") {
      await plotPairsAsked(run.id);         // MR8: several recordings with pairs - on which ones, how
      // N4: where they do not go together - in the events (] / [ step to them, the Log panel lists them)
      void import("./autoEvents").then(({ autoEventsOf }) => autoEventsOf(run.id)).then((all) => {
        const evs = all.filter((e) => e.kind === "tracking" && e.level === "warning");
        if (evs.length) useApp.getState().toast({ kind: "info", text: translate(L, "evTrackingFound", { n: evs.length }) });
      });
    }
    else if (id === "objects") await addFoundObjects(detectObjects(run).candidates.filter((c) => addable(c) && !onSomeMap(c)));
    else if (id === "truthnav") { const p = truthNavPairs(detectObjects(run).candidates)[0]; if (p) await compareTruthNav(p); }
    else if (id === "flat") chooseObjects();        // only a person knows whether an x and a y are a place
    else if (id === "angles") await anglesFromQuaternions(run);
    else if (id === "navcheck") await navigationCheck(run);
    else if (id === "states") showStates(run.signals.filter((s) => s.labels).map((s) => s.id), translate(L, "fndStatesTab"));
    else if (id === "copies") {
      const sets = copySets(run.signals);
      actions.plotTabs([{ name: translate(L, "fndCopiesTab"), plots: sets.flatMap((c) => c.fields.map((f) => ({ title: `${c.base} · ${f.field}`, ids: f.ids }))).slice(0, 24) }]);
    }
    else if (id === "effort") await template("bi-effort", run.id);
    else if (id === "envelope") await template("bi-envelope");
    else if (id === "bytes") useApp.setState({ panel: "messages", msgFocus: { ids: byteColumns(run) } });
  } catch (e) { st.toast({ kind: "error", text: String((e as Error).message) }); }
}

/* ---- dismissed and used -------------------------------------------------------------------------- */

const PREF = "sv3.foundHidden";
export const foundHidden = (): string[] => getPrefValue<string[]>(PREF) ?? [];
export function hideFound(run: Pick<RunInfo, "id" | "name">) {
  setPref(PREF, [...new Set([...foundHidden(), run.name])].slice(-200));
  useApp.setState((s) => ({ objSuggestHidden: [...s.objSuggestHidden, run.id] }));
}
/** A find is used: its chip goes for this file (this run of the app). */
export const markFound = (runId: string, id: FindId) => useApp.setState((s) => ({ foundDone: [...s.foundDone, `${runId}:${id}`] }));

