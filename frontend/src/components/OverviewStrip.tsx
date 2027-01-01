import { checksFileCounts, flagText as flagWords, useChecksFile } from "./ChecksView";
import { momentText, stretchText } from "../moment";
import { demoLineUp } from "../demoGuide";
import { memo, useEffect, useMemo, useRef, useState } from "react";
import { api, type GlanceValue, type HealthReport, type LimitResult, type RunOverview } from "../api";
import { actions, activeTab, fileLabel, isHiddenRec, rangeKey, useApp, type StripRow, type MenuItem } from "../store";
import { fmtNum, ltr, useT, type Lang } from "../i18n";
import { getPrefValue, setPref } from "../prefs";
import { openMenu } from "./Overlays";
import { intersect, saveCondition, union } from "../conditions";
import { inkOn, stateColor } from "../values";
import { glanceLabel } from "../templates";
import { gapsSaid, qualityCauses, settleCursors, userPair } from "../quality";
import { dataNotes, quietEvents, useStandouts } from "../standouts";
import { tabRun } from "../tabRun";
import { packSegs, segIndexAt, type Seg } from "../stripSegs";
import { useSize } from "./chartUtil";
import { SIGNAL_MIME } from "./PlotView";
import { addStateRows, droppedIds, rowKey, setOverviewNow, stateChoices as rowChoices } from "../stripRows";

const PHASE_COLORS = ["#7F77DD", "#1D9E75", "#D85A30", "#378ADD", "#BA7517", "#888780", "#D4537E", "#639922"];
const hue = (label: string) => PHASE_COLORS[[...label].reduce((s, c) => (s * 31 + c.charCodeAt(0)) >>> 0, 7) % PHASE_COLORS.length];
const SEL_COLOR = "#E5534B";
/** D7 / D14: how many declared criteria failed (limits, the checks file, the user's profile rules), as ChecksView's `Checks`
 *  counts them; what the app found by itself is one list (standouts.ts).
 *  null until every part has answered. */
function useCheckCounts(runId: string | undefined, isLog: boolean, off: boolean, held = false, later = false): { bad: number; checked: boolean; pending?: boolean } | null {
  const tabs = useApp((s) => s.ws.tabs);
  const q = useApp((s) => (runId ? s.quality[runId] : undefined));
  const dataVersion = useApp((s) => s.dataVersion);
  const items = useMemo(() => {
    const seen = new Map<string, { id: string; lo: number | null; hi: number | null; scale: number; offset: number; tOffset: number }>();
    if (runId) for (const tab of tabs) for (const p of tab.plots) for (const s of p.signals) {
      if (!s.sig.startsWith(`${runId}/`) || !s.limits || (s.limits.lo == null && s.limits.hi == null) || seen.has(s.sig)) continue;
      seen.set(s.sig, { id: s.sig, lo: s.limits.lo ?? null, hi: s.limits.hi ?? null, scale: s.scale, offset: s.offset, tOffset: s.tOffset ?? 0 });
    }
    return [...seen.values()];
  }, [tabs, runId]);
  const [lim, setLim] = useState<Record<string, LimitResult> | null>(null);
  const besideKey = useApp((s) => s.siteModelsKey);                 // a checks file put beside the recording
  const cfile = useChecksFile(off || later ? undefined : runId, `${dataVersion}|${besideKey}`);
  // a big held file: its own requirements wait too - whether it has any is asked, so that they are not passed over in silence
  const [waitsFor, setWaitsFor] = useState("");
  const asks = `${runId}|${besideKey}`;
  useEffect(() => {
    let gone = false;
    if (runId && later) api.besideFiles(runId).then((r) => { if (!gone) setWaitsFor(r.checks.file ? asks : ""); }).catch(() => {});
    return () => { gone = true; };
  }, [runId, later, asks]);
  const [health, setHealth] = useState<HealthReport | null | "none">(null);
  useEffect(() => {
    if (!runId || off || q || !useApp.getState().runs.some((r) => r.id === runId)) return;
    api.runQuality(runId).then((r) => useApp.setState((s) => ({ quality: { ...s.quality, [runId]: r } }))).catch(() => {});
  }, [runId, off, q]);
  useEffect(() => {
    let gone = false;
    if (!runId || off || later || !items.length) { setLim({}); return; }
    api.limits(items, null, null).then((r) => { if (!gone) setLim(r.results); }).catch(() => { if (!gone) setLim({}); });
    return () => { gone = true; };
  }, [items, runId, off, later, dataVersion]);
  useEffect(() => {
    let gone = false;
    if (!runId || off || held || !isLog) { setHealth("none"); return; }
    setHealth(null);
    // (a health check that did not run: Checks says so)
    api.runHealth(runId).then((r) => { if (!gone) setHealth(r ?? "none"); }).catch(() => { if (!gone) setHealth("none"); });
    return () => { gone = true; };
  }, [runId, off, held, isLog, dataVersion]);
  if (!runId || off) return null;
  if (later) return items.length || waitsFor === asks ? { bad: 0, checked: false, pending: true } : null;
  if (lim === null || (!q && !held) || health === null || cfile === null) return null;
  const h = health === "none" ? null : health;
  const cf = checksFileCounts(cfile);
  // RV2: "0 failed" only when something was checked - with no limits it says so (it read as a pass)
  // TM8: failed = declared criteria only (limits, the checks file, the user's own profile rules)
  const rules = h ? h.findings.filter((f) => f.code === "rule") : [];
  const ruleBad = rules.filter((f) => f.level === "error").length;
  return { bad: Object.values(lim).filter((x) => !x.pass).length + ruleBad + cf.bad,
    checked: items.length > 0 || rules.length > 0 || cf.bad + cf.ok + cf.ne > 0 };
}

const keyOf = rowKey;
/** A held file up to this many samples has its timeline at once (under a second). */
const LIGHT_SAMPLES = 2_000_000;
type TrackProps = {
  segs: Seg[]; start: number; end: number; name: string; isState: boolean; color?: string; theme: "light" | "dark"; lang: Lang;
  at: string; picked: string; rowPicked: boolean; manyWord: string;
  onPick: (label: string, add: boolean) => void; onGo: (a: number, b: number) => void;
};
/** One row's stretches - drawn again only when they, the selection or the stretch under the cursor change (not at
 *  every zoom step, cursor move or pointer move over a plot). */
const SegTrack = memo(function SegTrack(p: TrackProps) {
  const span = Math.max(p.end - p.start, 1e-9);
  const pct = (x: number) => `${Math.max(0, Math.min(100, ((x - p.start) / span) * 100))}%`;
  const width = (a: number, b: number) => `${Math.max(0.2, ((Math.min(b, p.end) - Math.max(a, p.start)) / span) * 100)}%`;
  const at = new Set(p.at ? p.at.split(",").map(Number) : []);
  const picked = new Set(p.picked ? p.picked.split("\u0000") : []);
  return <>{p.segs.map((s, k) => {
    if (s.many) return (
      <button key={k} className={`ov-phase many${at.has(k) ? " at" : ""}`} style={{ left: pct(s.a), width: width(s.a, s.b) }}
        title={`${p.name}: ${p.manyWord.replace("{n}", s.many.toLocaleString())} · ${stretchText(s.a, s.b, p.lang)}`}
        onClick={() => p.onGo(s.a, s.b)} onDoubleClick={() => p.onGo(s.a, s.b)}><span /></button>);
    // the same colour as the state's lane on the plots (by its code)
    const bg = p.color ?? (s.v !== undefined ? stateColor(s.v, p.theme) : hue(s.label));
    return (
      <button key={k} className={`ov-phase${picked.has(s.label) ? " picked" : p.rowPicked ? " dim" : ""}${at.has(k) ? " at" : ""}`}
        style={{ left: pct(s.a), width: width(s.a, s.b), background: bg, color: inkOn(bg) }}
        title={`${p.name}${p.isState ? `: ${s.label}` : ""} · ${stretchText(s.a, s.b, p.lang)}`}
        onClick={(e) => p.onPick(s.label, e.ctrlKey || e.metaKey || e.shiftKey)} onDoubleClick={() => p.onGo(s.a, s.b)}>
        <span>{p.isState ? s.label : ""}</span>
      </button>
    );
  })}</>;
});

/** Investigation step 7: the whole run at a glance - automatic flags, then one row per state signal
 *  or named condition (the user's; by default the run's phase signal), and where the plots are
 *  zoomed. A click picks a stretch (and every stretch with the same value); Ctrl+click adds one -
 *  "or" in the same row, "and" in another - and the selection can be saved as a condition. A
 *  double-click zooms to a stretch; a flag click goes to it. */
export default function OverviewStrip() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);
  const ws = useApp((s) => s.ws);
  const ranges = useApp((s) => s.ranges);
  const dataVersion = useApp((s) => s.dataVersion);
  const condResults = useApp((s) => s.condResults);
  const sel = useApp((s) => s.stripSel);
  const demoUp = useApp(demoLineUp);
  const theme = useApp((s) => s.theme);
  // U3 (owner): the plots' cursors - and the pointer over a plot - on the strip too, so it is clear
  // which part of the run is being looked at
  const cursor = useApp((s) => s.cursor);
  const hoverT = useApp((s) => s.hover?.t ?? null);
  // the strip's time axis under the plots' own: its tracks start and end where the plotting area of
  // the first time plot does (when that plot is about as wide as the strip; else its own layout)
  const rowsRef = useRef<HTMLDivElement>(null);
  const [align, setAlign] = useState<{ lab: number; end: number } | null>(null);
  useEffect(() => {
    const measure = () => {
      const rows = rowsRef.current;
      const over = document.querySelector(".plot-canvas .u-over");
      if (!rows || !over) { setAlign((a) => (a ? null : a)); return; }
      const r = rows.getBoundingClientRect(), o = over.getBoundingClientRect();
      const lab = Math.round(o.left - r.left - 8), end = Math.round(r.right - o.right);
      const ok = o.width > r.width * 0.6 && lab >= 28 && end >= 0;
      setAlign((a) => (!ok ? (a ? null : a) : a && a.lab === lab && a.end === end ? a : { lab, end }));
    };
    measure();
    const id = window.setInterval(measure, 500);
    window.addEventListener("resize", measure);
    return () => { window.clearInterval(id); window.removeEventListener("resize", measure); };
  }, []);
  const hidden = useApp((s) => s.ovHidden ?? !!getPrefValue<boolean>("overviewOff"));
  const setHidden = (v: boolean) => { setPref("overviewOff", v); useApp.setState({ ovHidden: v }); };
  const hiddenRecs = useApp((s) => s.hiddenRecs);          // LY4: a hidden recording is not the strip's either
  const files = runs.filter((r) => r.format !== "derived" && !isHiddenRec(runs, hiddenRecs, r.id));
  const tab = activeTab(ws);
  const plot = tab.plots[tab.active];
  const fromPlot = plot?.signals.map((s) => s.sig.slice(0, s.sig.indexOf("/"))).find((rid) => files.some((f) => f.id === rid));
  const [chosen, setChosen] = useState<string | null>(null);
  // the strip is of the recording the tab in front is of; another one is chosen only over a tab that is of none in particular
  const ofTab = tab.check ? tabRun(tab, runs) : null;
  const rid = (ofTab && files.some((f) => f.id === ofTab) ? ofTab : null) ?? (chosen && files.some((f) => f.id === chosen) ? chosen : null) ?? fromPlot ?? files[0]?.id;
  const run = files.find((f) => f.id === rid);
  useEffect(() => { useApp.setState({ stripRun: rid ?? null }); }, [rid]);
  const [ov, setOv] = useState<RunOverview | null>(null);
  const conds = ws.conditions ?? [];
  const rows: StripRow[] = ws.overviewRows ?? (ov?.phaseSignal ? [{ kind: "state", name: ov.phaseSignal }] : []);
  setOverviewNow(rid ?? null, rows);                 // MR5: an add from Ctrl+K or a drop keeps the rows shown
  // D14: the profile's run-at-a-glance numbers (≤ 4), asked again when the run, its data or the list changes
  const glance = ws.glance ?? [];
  const glanceKey = glance.map((g) => `${g.stat}|${g.name}`).join(",");
  const [gl, setGl] = useState<GlanceValue[] | null>(null);
  useEffect(() => {
    if (!rid || hidden || !glance.length) { setGl(null); return; }
    let gone = false;
    api.glance(rid, glance).then((r) => { if (!gone) setGl(r.items); }).catch(() => { if (!gone) setGl(null); });
    return () => { gone = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rid, dataVersion, hidden, glanceKey]);
  // opened on the empty plot and not asked about yet: nothing is checked, so nothing is counted or said (held.ts)
  const held = useApp((s) => !!rid && s.held.includes(rid));
  // ... and a big file's timeline reads the whole of it (13 s for 2 M rows x 6): it comes with the rest
  const later = held && (run?.signals.reduce((n, s) => n + (s.n ?? 0), 0) ?? 0) > LIGHT_SAMPLES;
  // OR-N1 / OR-D6: counted even with the strip folded away - the Checks button's mark (shell/panels Rail) reads them
  const checks = useCheckCounts(rid, !!run?.log, false, held, later);
  // GEN: one list of what stands out (app/departures.py) is what is counted and marked, here and in every other place; what
  // else was seen has its own name: short events that are not unusual, notes on the data itself
  const list = useStandouts(rid, held);
  const quality = useApp((s) => (rid ? s.quality[rid] : undefined));
  const nFound = list?.n ?? 0;
  const { quiet, notes } = useMemo(() => {
    const causes = qualityCauses(quality, lang), off = run?.timeOffset ?? 0;
    return { quiet: list === undefined ? [] : quietEvents(list, ov?.flags, gapsSaid(causes, ov?.flags, off)), notes: list === undefined ? [] : dataNotes(list, causes, off) };
  }, [quality, ov, lang, run?.timeOffset, list]);
  const others = [quiet.length ? t(quiet.length === 1 ? "quietOne" : "quietN", { n: quiet.length }) : "", notes.length ? t(notes.length === 1 ? "dataNoteOne" : "dataNoteN", { n: notes.length }) : ""].filter(Boolean);
  useEffect(() => {
    // the rail's mark, the pill and the panel's verdict say one number - and what failed or was found is still being read: none yet
    const mark = checks && (checks.bad || nFound || checks.pending) ? { bad: checks.bad, warn: nFound, ...(checks.pending ? { pending: true } : {}) } : null;
    const was = useApp.getState().checksMark;
    if ((was?.bad ?? 0) !== (mark?.bad ?? 0) || (was?.warn ?? 0) !== (mark?.warn ?? 0) || !was?.pending !== !mark?.pending) useApp.setState({ checksMark: mark });
  }, [checks, nFound]);
  useEffect(() => () => useApp.setState({ checksMark: null }), []);
  const stateNames = rows.filter((r): r is { kind: "state"; name: string } => r.kind === "state").map((r) => r.name);

  useEffect(() => {
    if (!rid || hidden || later) { setOv(null); return; }
    let gone = false;
    api.overview(rid, ws.overviewRows ? stateNames : []).then((r) => { if (!gone) setOv(r); }).catch(() => { if (!gone) setOv(null); });
    return () => { gone = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rid, dataVersion, hidden, later, stateNames.join("|")]);

  const segsOf = (r: StripRow): Seg[] => {
    if (r.kind === "cond") return (condResults[r.id]?.[rid ?? ""]?.intervals ?? []).map(([a, b]) => ({ a, b, label: "in" }));
    return ov?.rows?.[r.name] ?? (ov?.phaseSignal === r.name ? ov.phases : []);
  };
  // 1.40: each row's stretches packed for the screen once per answer (not at every zoom step), and handlers that stay
  // the same from one draw to the next - so a row is drawn again only when what it shows changes
  const rowsKey = rows.map(keyOf).join("|");
  const packedRows = useMemo(() => new Map(rows.map((r) => [keyOf(r), ov ? packSegs(segsOf(r), ov.start, ov.end) : []])),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [ov, condResults, rid, rowsKey]);
  const cbs = useRef<{ pick: (k: string, label: string, add: boolean) => void; go: (a: number, b: number) => void }>({ pick: () => {}, go: () => {} });
  const handlers = useRef(new Map<string, { pick: (label: string, add: boolean) => void; go: (a: number, b: number) => void }>());
  const rowHandlers = (k: string) => {
    let h = handlers.current.get(k);
    if (!h) handlers.current.set(k, h = { pick: (label, add) => cbs.current.pick(k, label, add), go: (a, b) => cbs.current.go(a, b) });
    return h;
  };
  // flags close together are one marker (the list on hover)
  // OR-D3: flags closer than a marker's width on screen are one marker with their count ("(C(C(O)" was three markers
  // piled into each other): measured on the track's width, not as a share of the time
  const { w: rowsW } = useSize(rowsRef);
  const clusters = useMemo(() => {
    if (!ov) return [];
    const span = Math.max(ov.end - ov.start, 1e-9);
    const trackPx = Math.max(200, rowsW - 110);              // the rows less their labels' column
    const near = span * 22 / trackPx;                         // a marker (12 - 18 px) and air between
    type Mark = { a: number; b: number; text: string; id: string | null };
    const marks: Mark[] = [
      ...(list?.items ?? []).flatMap((q) => q.spans.map(([a, b]) => ({ a, b, text: q.short + (q.also.length ? ` + ${q.also.join(", ")}` : ""), id: q.id }))),
      ...quiet.map(({ f, with: w }) => ({ a: f.a, b: f.b, text: flagWords(t, lang, f) + (w.length ? ` +${w.length}` : ""), id: null }))];
    const out: { a: number; b: number; items: Mark[]; n: number }[] = [];
    for (const f of marks.sort((x, y) => x.a - y.a)) {
      const last = out[out.length - 1];
      if (last && f.a - last.a < near) { last.items.push(f); last.b = Math.max(last.b, f.b); }
      else out.push({ a: f.a, b: f.b, items: [f], n: 0 });
    }
    for (const c of out) c.n = new Set(c.items.flatMap((x) => (x.id ? [x.id] : []))).size;      // (the number on a mark is of the list's items)
    return out;
  }, [ov, rowsW, list, quiet, lang, t]);
  // US-1: the how-to line (click / Ctrl+click / double-click on a row's stretches) is the head's tooltip only - in
  // the stage bar it explained clicks on something a first file does not have
  // the selection's stretches: "or" within a row, "and" across rows
  const computeIv = (picks: Record<string, string[]>): [number, number][] => {
    let acc: [number, number][] | null = null;
    for (const r of rows) {
      const vals = picks[keyOf(r)];
      if (!vals?.length) continue;
      const iv = segsOf(r).filter((s) => vals.includes(s.label)).map((s) => [s.a, s.b] as [number, number])
        .reduce<[number, number][]>((u, x) => union(u, [x]), []);
      acc = acc === null ? iv : intersect(acc, iv);
    }
    return acc ?? [];
  };
  const pick = (r: StripRow, label: string, add: boolean) => {
    const k = keyOf(r);
    let picks: Record<string, string[]> = add && sel?.rid === rid ? { ...sel.picks } : {};
    const cur = picks[k] ?? [];
    picks[k] = add ? (cur.includes(label) ? cur.filter((x) => x !== label) : [...cur, label]) : [label];
    if (!picks[k].length) delete picks[k];
    if (!add && sel?.rid === rid && Object.keys(sel.picks).length === 1 && sel.picks[k]?.length === 1 && sel.picks[k][0] === label) picks = {};
    useApp.setState({ stripSel: Object.keys(picks).length ? { rid: rid!, picks, iv: computeIv(picks) } : null });
  };
  // a row's stretches changed (data, a condition edited): the selection follows
  useEffect(() => {
    if (sel && sel.rid === rid) useApp.setState({ stripSel: { ...sel, iv: computeIv(sel.picks) } });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [ov, condResults]);
  useEffect(() => {
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape" && useApp.getState().stripSel) useApp.setState({ stripSel: null }); };
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, []);

  // U3 fix: the state rows the strip shows (signal ids) - the tab band leaves them out, so the
  // flight mode is drawn once (owner, 2026-11-07: two mode rows on top looked like a mistake)
  const shownLanes = hidden || !rid ? "" : rows.filter((r): r is { kind: "state"; name: string } => r.kind === "state").map((r) => `${rid}/${r.name}`).join("|");
  useEffect(() => {
    useApp.setState({ stripLanes: shownLanes ? shownLanes.split("|") : [] });
    return () => useApp.setState({ stripLanes: [] });
  }, [shownLanes]);

  if (!files.length || later) return null;
  if (hidden) return <button className="ov-show linklike fold" aria-expanded={false} onClick={() => setHidden(false)}>{t("ovShow")}</button>;

  const setRows = (next: StripRow[]) => useApp.getState().commit((w) => { w.overviewRows = next; return w; });
  // what can be a row: the run's state signals (texts first, then a few whole numbers) and the named conditions
  const stateChoices = rowChoices(ws, run?.signals ?? []).map((x) => x.sig.name);
  const choices: { row: StripRow; label: string }[] = [
    ...stateChoices.map((n) => ({ row: { kind: "state", name: n } as StripRow, label: n })),
    ...conds.map((c) => ({ row: { kind: "cond", id: c.id } as StripRow, label: `⧉ ${c.name}` })),
  ].filter((c) => !rows.some((r) => keyOf(r) === keyOf(c.row)));
  // MR5: several at once - the picker (ticks), not a menu that closes after one pick
  const addMenu = () => useApp.setState({ stripPick: "overview" });
  const onDragOver = (e: React.DragEvent) => {
    if (e.dataTransfer.types.includes(SIGNAL_MIME)) { e.preventDefault(); e.dataTransfer.dropEffect = "copy"; e.currentTarget.classList.add("drop"); }
  };
  const onDragLeave = (e: React.DragEvent) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) e.currentTarget.classList.remove("drop"); };
  const onDrop = (e: React.DragEvent) => {
    e.currentTarget.classList.remove("drop");
    const id = e.dataTransfer.getData(SIGNAL_MIME);
    if (!id) return;
    e.preventDefault();
    void addStateRows("overview", droppedIds(id));
  };
  const rowMenu = (e: React.MouseEvent, i: number) => {
    e.preventDefault();
    const items: MenuItem[] = [
      ...choices.map((c) => ({ label: t("ovReplace", { name: c.label }), run: () => setRows(rows.map((r, k) => (k === i ? c.row : r))) })),
      ...(choices.length ? [{ label: "", run: () => {}, sep: true }] : []),
      ...(i > 0 ? [{ label: t("ovUp"), run: () => { const n = [...rows]; [n[i - 1], n[i]] = [n[i], n[i - 1]]; setRows(n); } }] : []),
      ...(i < rows.length - 1 ? [{ label: t("ovDown"), run: () => { const n = [...rows]; [n[i + 1], n[i]] = [n[i], n[i + 1]]; setRows(n); } }] : []),
      { label: t("ovRemove"), run: () => setRows(rows.filter((_, k) => k !== i)) },
    ];
    openMenu(e, items);
  };
  const rowName = (r: StripRow) => (r.kind === "state" ? r.name : conds.find((c) => c.id === r.id)?.name ?? "?");

  const span = ov ? Math.max(ov.end - ov.start, 1e-9) : 1;
  const pct = (x: number) => `${Math.max(0, Math.min(100, ((x - (ov?.start ?? 0)) / span) * 100))}%`;
  const width = (a: number, b: number) => `${Math.max(0.2, ((Math.min(b, ov!.end) - Math.max(a, ov!.start)) / span) * 100)}%`;
  const view = plot ? ranges[rangeKey(tab, plot)] : null;
  const go = (a: number, b: number, keepPair = false) => {
    // US-1: a finding's marker zooms to its place; two cursors the user put (around something else) stay there
    const keep = keepPair ? userPair() : null;
    actions.showSpan(a, b);
    useApp.setState({ cursor: { ...useApp.getState().cursor, on: true, dual: b > a, t1: a, t2: b > a ? b : null, active: 1 } });
    if (keepPair) settleCursors(keep);
  };
  cbs.current = {
    pick: (k, label, add) => { const r = rows.find((x) => keyOf(x) === k); if (r) { pick(r, label, add); } },
    go,
  };
  const inRun = (x: number | null): x is number => x !== null && !!ov && x >= ov.start && x <= ov.end;
  const curLines = [
    ...(cursor.on && inRun(cursor.t1) ? [{ x: cursor.t1, cls: "c1" }] : []),
    ...(cursor.on && cursor.dual && inRun(cursor.t2) ? [{ x: cursor.t2, cls: "c2" }] : []),
    ...(!cursor.on && inRun(hoverT) ? [{ x: hoverT, cls: "hover" }] : []),
  ];
  const curMarks = curLines.map((l) => <span key={l.cls} className={`ov-cur ${l.cls}`} style={{ left: pct(l.x) }} />);
  // U3 fix (owner, 2026-11-07): on a row, each line names the state under it ("1 · AUTO")
  const segAt = (segs: Seg[], x: number) => segs.find((p) => x >= p.a && x < p.b);
  const rowMarks = (r: StripRow) => curLines.map((l) => {
    const seg = r.kind === "state" ? segAt(segsOf(r), l.x) : undefined;
    const tag = l.cls === "c1" ? "1" : l.cls === "c2" ? "2" : "";
    // RW-1.8: the tag goes to the side of the line where its own stretch has more room (it was always drawn to the
    // right, over the next stretch's name); the strip's two ends keep it inside. The stretch's own name is hidden
    // while a line names it (CSS .ov-phase.at) - "CR▮1 · CRUISE" was both at once
    const rel = ov ? (l.x - ov.start) / span : 0;
    // two cursors: each tag on the outer side of its line (as the plots' flags), so the two never meet
    const other = l.cls === "c1" ? curLines.find((o) => o.cls === "c2") : l.cls === "c2" ? curLines.find((o) => o.cls === "c1") : undefined;
    const flip = other ? (l.x < other.x || (l.x === other.x && l.cls === "c1") ? rel > 0.12 : rel > 0.8)
      : rel > 0.8 || (rel > 0.2 && !!seg && l.x - seg.a > seg.b - l.x);
    return (
      <span key={l.cls} className={`ov-cur ${l.cls}${flip ? " flip" : ""}`} style={{ left: pct(l.x) }}>
        {seg && <span className="ov-cur-tag" dir="auto">{tag ? `${tag} · ` : ""}{seg.label}</span>}
      </span>
    );
  });
  const selText = sel && sel.rid === rid ? rows.filter((r) => sel.picks[keyOf(r)]?.length).map((r) => {
    const vals = sel.picks[keyOf(r)];
    return r.kind === "cond" ? rowName(r) : `${r.name} = ${vals.join(" ∨ ")}`;
  }).join(" ∧ ") : "";

  // the selection as a named condition: state rows as {Name} == "TEXT" (or the number), conditions
  // inlined when they are plain (no exit / length options), else combined with the rest
  const saveSel = () => {
    if (!sel) return;
    const parts: string[] = [];
    const combineWith: string[] = [];
    for (const r of rows) {
      const vals = sel.picks[keyOf(r)];
      if (!vals?.length) continue;
      if (r.kind === "state") {
        const sig = run?.signals.find((s) => s.name === r.name);
        const ref = /^[A-Za-z_][\w.]*$/.test(r.name) ? r.name : `{${r.name}}`;
        const one = (v: string) => (sig?.labels ? `${ref} == "${v}"` : `${ref} == ${v}`);
        parts.push(vals.length > 1 ? `(${vals.map(one).join(" or ")})` : one(vals[0]));
      } else {
        const c = conds.find((x) => x.id === r.id);
        if (c && !c.combine && !c.exit && !c.minDur && !c.mergeGap) parts.push(`(${c.text})`); else if (c) combineWith.push(c.id);
      }
    }
    const name = selText.length > 60 ? selText.slice(0, 57) + "…" : selText;
    if (!combineWith.length) { saveCondition({ name, text: parts.join(" and ") }); }
    else if (!parts.length && combineWith.length === 1) { /* already a condition */ }
    else {
      // the plain part as its own condition, then all of them combined ("and")
      if (parts.length) saveCondition({ name: `${name} (1)`, text: parts.join(" and ") });
      const st = useApp.getState();
      const plainId = parts.length ? st.ws.conditions?.[st.ws.conditions.length - 1]?.id : undefined;
      saveCondition({ name, text: "", combine: { op: "and", ids: [...(plainId ? [plainId] : []), ...combineWith] } });
    }
    useApp.setState({ stripSel: null, panel: "investigate" });
  };

  // FR2: the automatic flags have no row of their own once the strip shows a lane - they are drawn on the first
  // lane (one track above the plots, not two); a file with no lane keeps the flags' row
  const flagsOver = rows.length > 0;
  const flagsTrack = (
    <div className={`ov-track ov-flags${flagsOver ? " over" : ""}`}>
      {view && ov && <div className="ov-view" style={{ left: pct(view[0]), width: width(view[0], view[1]) }} title={t("ovView")} />}
      {!flagsOver && curMarks}
      {clusters.map((c, i) => (
        <button key={i} className={`ov-flag${c.n ? " bad" : " quiet"}${c.n > 9 ? " wide" : ""}`} data-n={c.n} style={{ left: pct(c.a) }}
          title={[...(c.n ? [t("ovFlagPrefix"), ...new Set(c.items.filter((x) => x.id).map((x) => x.text))] : []),
            ...(c.items.some((x) => !x.id) ? [t("ovQuietPrefix"), ...c.items.filter((x) => !x.id).map((x) => x.text)] : [])].join("\n")}
          aria-label={c.items.map((x) => x.text).join("; ")} onClick={() => go(c.a, c.b, true)}>
          {c.n > 1 ? c.n : ""}
        </button>
      ))}
    </div>
  );

  // LEAP C: under the answer's headline (AnswerBar) its file and "2 failed" are said already: the strip stands there only with more to show
  if (tab.plots.some((p) => p.answer) && files.length < 2 && !rows.length && !glance.length && !clusters.length && !nFound) return null;
  return (
    <div className={`ov-strip${demoUp ? " with-demo" : ""}`} role="region" aria-label={t("ovTitle")} onDragOver={onDragOver} onDragLeave={onDragLeave} onDrop={onDrop}>
      {/* FR2: while a demo's line is up it is the row above the track - the run at a glance comes back when it goes */}
      {!demoUp && <div className="ov-head" title={clusters.length > 0 || rows.length > 0 ? t("ovPickHint") : undefined}>
        {files.length > 1 ? (
          <select className="ov-file" value={rid} onChange={(e) => { const id = e.target.value; setChosen(id); useApp.setState({ stripSel: null }); if (tab.check) void import("../showRecording").then((m) => m.showRecording(id, true)); }} aria-label={t("ovFile")} title={t("ovFileWhich")}>
            {files.map((f) => <option key={f.id} value={f.id}>{ltr(fileLabel(runs, f.id), lang)}</option>)}
          </select>
        ) : <bdi className="ov-name">{fileLabel(runs, rid!)}</bdi>}
        {/* N6 (student review): with several files the length is this file's, not the time bar's (a 10 s CSV beside a
            246 s log read as "the" length) - said so */}
        {ov && <span className="muted ov-sum">{t(files.length > 1 ? "ovSummaryFile" : "ovSummary2", { d: fmtNum(ov.end - ov.start, lang, 4), f: ov.flags.length })}
          {ov.partial ? ` ${t("ovPartial", { n: ov.scanned })}` : ""}</span>}
        {/* U7: the how-to line until the strip is first used; then only in the tooltip */}
        {/* ... and only when there is something to click: over a file with no flags and no state rows
            the line explained clicks on an empty band (a plain CSV's first screen) */}
        {glance.length > 0 && (
          <span className="ov-glance" role="group" aria-label={t("ovGlance")}>
            {glance.map((g, i) => {
              const v = gl?.[i], label = glanceLabel(g, lang);
              const more = (e: React.MouseEvent) => { e.preventDefault(); openMenu(e, [{ label: t("ovGlUnpin"), run: () => actions.unpinGlance(i) }]); };
              const tip = [label, g.stat === "mean" ? t("glMeanNote") : "", v?.t != null ? t("ovGlGo", { t: momentText(v.t, lang) }) : ""].filter(Boolean).join("\n");
              return <span key={`${g.stat}|${g.name}`} className="ov-gl" data-glance={g.name} onContextMenu={more}>
                {v && v.sig === null
                  // the file has no such signal: said, never dropped silently
                  ? <span className="ov-gl-none muted" title={t("glNotInFile", { label, name: g.name })}>{label} –</span>
                  : <button className="linklike ov-gl-go" title={tip} disabled={v?.t == null} onClick={() => v?.t != null && go(v.t, v.t)}>
                      <span className="ov-gl-label">{label}</span>{" "}
                      <span className="ov-gl-val">{v?.value != null ? fmtNum(v.value, lang, 4) : "…"}</span>
                      {v?.unit ? <span className="ov-gl-unit"> {v.unit}</span> : null}</button>}
                <button className="iconbtn sm ov-gl-more" aria-label={t("ovGlMore", { label })} title={t("ovGlUnpin")} onClick={more}>⋯</button>
              </span>;
            })}
          </span>
        )}
        {/* review R2 (round 2): the same parts as the Checks panel's verdict - the automatic flags counted too */}
        {/* US-1: with nothing declared the pill is what was found ("2 findings"); "Checks:" only once something of the
            user's was judged - "no limits set" on a first file read as a fault */}
        {checks && (list !== undefined ? checks.bad > 0 || nFound > 0 || others.length > 0 : held && (checks.bad > 0 || checks.checked)) && (() => {
          const found = [...(nFound ? [nFound === 1 ? t("findingsOne") : t("findingsN", { n: nFound })] : []), ...others.slice(0, 1)];      // what the small grey ticks are, too
          return (
          <button className={`chipbtn ov-checks ${checks.bad ? "bad" : nFound ? "warn" : "quiet"}`} data-bad={checks.bad} data-found={nFound} data-quiet={quiet.length} data-notes={notes.length}
            title={`${held ? `${t("chkNotSearched")}\n` : ""}${t("ovChecksHint")}${others.length ? `\n${t("alsoSeen", { list: others.join(" · ") })}` : ""}\n${t("chkCovers", { n: ov?.scanned ?? 0 })}`} onClick={() => useApp.setState({ panel: "log", checksRun: rid ?? null })}>
            {checks.bad || checks.checked
              ? t("ovChecksLine", { list: [checks.bad ? t("chkBad", { n: checks.bad }) : t("ovNoneFailed"), ...found].join(" · ") })
              : found.join(" · ")}</button>);
        })()}
        <button className="iconbtn sm ov-add" aria-label={t("ovAdd")} title={t("ovAdd")} onClick={addMenu}>+</button>
        <button className="iconbtn sm ov-hide" aria-label={t("ovHide")} title={t("ovHide")} onClick={() => setHidden(true)}>×</button>
      </div>}
      <div className="ov-rows" ref={rowsRef}
        style={align ? { gridTemplateColumns: `${align.lab}px 1fr`, paddingRight: align.end } : undefined}>
        {/* UR9: the flags' row only with flags, its name short enough for the label column (the hint says the rest) */}
        {!flagsOver && clusters.length > 0 && <span className="ov-label ov-flags-label muted" title={t("ovFlagsHint")}>{t("ovFlags")}</span>}
        {!flagsOver && clusters.length > 0 && flagsTrack}
        {rows.map((r, i) => {
          const cond = r.kind === "cond" ? conds.find((c) => c.id === r.id) : undefined;
          return [
            <button key={`l${i}`} className="ov-label linklike" dir="auto" title={`${rowName(r)} · ${t("ovRowMenu")}`} onContextMenu={(e) => rowMenu(e, i)} onClick={(e) => rowMenu(e, i)}>
              {r.kind === "cond" ? "⧉ " : ""}{rowName(r)}</button>,
            <div key={`t${i}`} className="ov-track ov-row" data-row={keyOf(r)}>
              {ov && (() => {
                const segs = packedRows.get(keyOf(r)) ?? [];
                const h = rowHandlers(keyOf(r));
                const at = curLines.map((l) => segIndexAt(segs, l.x)).filter((k) => k >= 0).join(",");
                return <SegTrack segs={segs} start={ov.start} end={ov.end} name={rowName(r)} isState={r.kind === "state"}
                  color={cond?.color} theme={theme} lang={lang} at={at} manyWord={t("ovMany", { n: "{n}" })}
                  picked={sel?.rid === rid ? (sel.picks[keyOf(r)] ?? []).join("\u0000") : ""}
                  rowPicked={sel?.rid === rid && !!sel.picks[keyOf(r)]?.length}
                  onPick={h.pick} onGo={h.go} />;
              })()}
              {rowMarks(r)}
              {flagsOver && i === 0 && flagsTrack}
            </div>,
          ];
        })}
        {sel && sel.rid === rid && <>
          <span className="ov-label ov-sel-label">{t("ovSelection")}</span>
          <div className="ov-track ov-sel">
            {sel.iv.map(([a, b], k) => (
              <button key={k} className="ov-phase picked" style={{ left: pct(a), width: width(a, b), background: SEL_COLOR }}
                title={stretchText(a, b, lang)} onClick={() => go(a, b)} />
            ))}
          </div>
        </>}
      </div>
      {sel && sel.rid === rid && (
        <div className="ov-selbar">
          <span className="ov-seltext">{selText} · {t(sel.iv.length === 1 ? "condCountOne" : "condCount", { n: sel.iv.length })}
            {sel.iv.length > 0 && <> · {t("ovSelTotal", { s: fmtNum(sel.iv.reduce((n, [a, b]) => n + (b - a), 0), lang, 4) })}</>}</span>
          <button className="btn outline sm ov-save" disabled={!sel.iv.length} onClick={saveSel}>{t("ovSave")}</button>
          <button className="iconbtn sm" aria-label={t("close")} onClick={() => useApp.setState({ stripSel: null })}>×</button>
        </div>
      )}
    </div>
  );
}
