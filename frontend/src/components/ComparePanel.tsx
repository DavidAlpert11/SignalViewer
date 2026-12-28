import { marked } from "../i18n/drawn";
import { quatAngles } from "../quickOps";
import DiffChart from "./DiffChart";
import { momentText } from "../moment";
import { moveFile } from "../sync";
import { useEffect, useMemo, useRef, useState } from "react";
import { api, type CompareAllRow, type CompareRow, type ParamDiff, type TolEntry, type Tolerances } from "../api";
import TolFields from "./TolFields";
import TolPropose from "./TolPropose";
import ComparePairs from "./ComparePairs";
import { appendToDoc } from "../reportDoc";
import { actions, activeTab, colorLines, fileLabel, fileMark, newPlotSignal, fitLayout, pickPath, placePlot, tabFullMessage, TRACE_COLORS, uid, useApp } from "../store";
import { isGolden, openReference, proposeBaseline, rememberTolerances, reportVerdict, runDistances, setGolden, verdicts, verdictText } from "../judge";
import { DATA_EXTS } from "../values";
import { fmtNum, translate, useT } from "../i18n";
import { startJob } from "../files";
import { Icon } from "../icons";
import { bucketOf, noiseText, rankOf, type NoiseBucket, type NoiseVerdict } from "../noise";
import { exactMatch } from "../fuzzy";
import { showSegmentPlot, type SegmentChoice, type SegWindow } from "../segments";
import { signalUnit } from "../units";
import { isSimilarityTab } from "../store/selectors";
import type { Tab } from "../store/model";

/* ---------------------------------------------------------------------------
   Compare panel. Choosing two or more files immediately lists every shared
   signal ranked by similarity. The list is computed in the background:
   debounced, cancelled on the server when the choice changes, cached per choice.
--------------------------------------------------------------------------- */
type Bucket = "all" | NoiseBucket;
const LIST_POINTS = 20_000;          // per signal for the list (the detail view uses full detail)
const PAGE = 120;
// per file choice / settings / data version; IV10: with the files that look like the baseline shifted in time
type Shifts = Record<string, { later: number; uncertainty: number; signals: string[] }>;
const cache = new Map<string, { signals: CompareAllRow[]; shifts: Shifts }>();
/** The backend's reason for a comparison that cannot be made, in the app's language (the one known sentence has its own string). */
const NO_OVERLAP = "The runs do not overlap in time.";
const reasonText = (t: (k: "cmpNoOverlap") => string, msg: string) => (msg.startsWith(NO_OVERLAP) ? t("cmpNoOverlap") : msg);
const hasLimit = (e: TolEntry) => e.abs !== undefined || e.pct !== undefined || e.pct_range !== undefined || !!e.time;

/** Where in time the difference is: the SHAPE of the difference profile. A uniform
 *  difference is a flat line (not a full block that would look like a large error). */
function Spark({ values, bucket }: { values?: (number | null)[] | null; bucket: string }) {
  const vs = (values ?? []).map((v) => v ?? 0);
  if (vs.length < 2) return <svg className="spark" viewBox="0 0 64 14" aria-hidden="true" />;
  const lo = Math.min(...vs), hi = Math.max(...vs);
  const varied = hi > 0 && (hi - lo) / hi > 0.3;
  const y = (v: number) => (varied ? 13 - ((v - lo) / (hi - lo)) * 11 : 9);
  const pts = vs.map((v, i) => `${((i / (vs.length - 1)) * 64).toFixed(1)},${y(v).toFixed(1)}`).join(" ");
  return (
    <svg className={`spark ${bucket}`} viewBox="0 0 64 14" preserveAspectRatio="none" aria-hidden="true">
      <polyline points={pts} />
    </svg>
  );
}

/** D4 (F3): what differs in each file's parameters from the baseline file - the same source as
 *  Checks > Parameters (log parameters, a file's own settings, constant signals, file-name numbers).
 *  Read-only: it follows the panel's files and baseline, so it adds no control. */
function ParamDiffs({ base, others, name, color }: { base: string; others: string[]; name: (rid: string) => string; color: (rid: string) => string }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const dataVersion = useApp((s) => s.dataVersion);
  const [diffs, setDiffs] = useState<Record<string, ParamDiff | null>>({});
  const key = others.join(",");
  useEffect(() => {
    let gone = false;
    setDiffs({});
    others.forEach((rid) => api.compareParameters(base, rid)
      .then((d) => { if (!gone) setDiffs((cur) => ({ ...cur, [rid]: d })); })
      .catch(() => { if (!gone) setDiffs((cur) => ({ ...cur, [rid]: null })); }));
    return () => { gone = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [base, key, dataVersion]);
  const val = (v: number | string, last?: number) =>
    (typeof v === "number" ? fmtNum(v, lang, 7) : v) + (last !== undefined ? ` → ${fmtNum(last, lang, 7)}` : "");
  const bn = name(base);
  return (
    <section className="checks-sec cmp-params" aria-label={t("cmpParamsHead")}>
      <h3 className="eyebrow">{t("cmpParamsHead")}</h3>
      {others.map((rid) => {
        const d = diffs[rid];
        if (d === undefined) return <p key={rid} className="hint">…</p>;
        if (d === null) return <p key={rid} className="hint err">{t("cmpParamsFail", { name: name(rid) })}</p>;
        const n = d.differ.length, any = n + d.onlyA.length + d.onlyB.length > 0;
        return (
          <div key={rid} className={`card${n ? " info" : ""}`} data-param-diff={rid} data-differ={n}>
            <p className="card-title"><span className="run-dot" style={{ background: color(rid) }} /> <span className="nm">{name(rid)}</span></p>
            <p className="card-meta">
              {!any && !d.same ? t("cmpParamsNone") : n ? t("cmpParamsDiffer", { n, base: bn }) : t("cmpParamsSame", { base: bn, n: d.same })}
              {(d.onlyA.length > 0 || d.onlyB.length > 0) && <> · {t("cmpParamsOnly", { a: d.onlyA.length, b: d.onlyB.length, base: bn })}</>}
            </p>
            {n > 0 && (
              <div className="cmp-params-scroll">
                <table className="data"><thead><tr><th>{t("cmpParamCol")}</th><th className="num" title={bn}>{bn}</th><th className="num" title={name(rid)}>{name(rid)}</th></tr></thead>
                  <tbody>{d.differ.map((x) => (
                    <tr key={x.name} data-diff={x.name}>
                      <td>{x.name}<span className="muted"> · {t(`prmSource_${x.source}` as "prmSource_log")}</span></td>
                      <td className="num" title={x.aLast !== undefined ? t("cmpParamsChanged") : undefined}>{val(x.a, x.aLast)}</td>
                      <td className="num" title={x.bLast !== undefined ? t("cmpParamsChanged") : undefined}>{val(x.b, x.bLast)}</td>
                    </tr>))}
                  </tbody></table>
              </div>
            )}
          </div>
        );
      })}
    </section>
  );
}

const REF_FILE = "\u0000ref-file";          // the baseline menu's "A reference file…" (M2)

export default function ComparePanel() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const allRuns = useApp((s) => s.runs);
  const dataVersion = useApp((s) => s.dataVersion);
  const runs = useMemo(() => allRuns.filter((r) => r.format !== "derived"), [allRuns]);
  // defaults computed on the FIRST render (no flash of "mean" while effects catch up)
  const [chosen, setChosen] = useState<string[]>(() => runs.map((r) => r.id));
  // default baseline: a file, not the mean (two files would each show only half of their real
  // difference) - 26.U4: a golden run, else a file named as the reference, else the first
  const [baseline, setBaseline] = useState(() => proposeBaseline(runs));
  const [alignment, setAlignment] = useState("linear");
  // 26.U5: every signal's tolerance and each signal's own (abs / pct / time - 1.21, SDI - / outside_pct / skip)
  const tols = useApp((s) => s.compareTol);
  const setTols = (x: Tolerances) => useApp.setState({ compareTol: x });
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [sim, setSim] = useState<CompareAllRow[] | null>(null);
  const [shifts, setShifts] = useState<Shifts>({});
  const [simKey, setSimKey] = useState("");          // 26.U4: the choice `sim` was computed for
  const [progress, setProgress] = useState<number | null>(null);
  const [simError, setSimError] = useState("");
  const [sort, setSort] = useState<"worst" | "best">("worst");
  const [bucket, setBucket] = useState<Bucket>("all");
  const [q, setQ] = useState("");
  const [limit, setLimit] = useState(PAGE);
  const [signal, setSignal] = useState("");
  const [rows, setRows] = useState<CompareRow[] | null>(null);
  const [busy, setBusy] = useState(false);
  const jobRef = useRef<{ cancel: () => void } | null>(null);
  // T10b: compare over one segment (e.g. the 2nd AUTO) of every run instead of their common time
  // ANB F9: or between the two cursors - the same screen time in every run (store.signal applies each run's offset)
  const [over, setOver] = useState<"whole" | "segment" | "cursors">(() => (useApp.getState().compareOverSpan ? "cursors" : "whole"));
  const overSpan = useApp((s) => s.compareOverSpan);
  useEffect(() => { if (overSpan) { setOver("cursors"); useApp.setState({ compareOverSpan: false }); } }, [overSpan]);
  // (read as one string: the panel draws again only when the span changes, not on every change of the cursor state)
  const spanKey = useApp((s) => { const c = s.cursor; return c.on && c.dual && c.t1 !== null && c.t2 !== null && c.t1 !== c.t2 ? `${Math.min(c.t1, c.t2)}|${Math.max(c.t1, c.t2)}` : ""; });
  const span = useMemo((): [number, number] | null => (spanKey ? spanKey.split("|").map(Number) as [number, number] : null), [spanKey]);
  const [segState, setSegState] = useState("");
  const [segValues, setSegValues] = useState<{ value: number; label: string | null }[]>([]);
  const [segValue, setSegValue] = useState<number | null>(null);
  const [segOcc, setSegOcc] = useState(1);
  const [segWin, setSegWin] = useState<SegWindow[] | null>(null);

  useEffect(() => {   // keep the selection valid as files open and close
    setChosen((cur) => {
      const ids = runs.map((r) => r.id);
      const kept = cur.filter((c) => ids.includes(c));
      return kept.length >= 2 || ids.length < 2 ? (kept.length ? kept : ids) : ids;
    });
  }, [runs]);
  useEffect(() => { if (baseline !== "mean" && !chosen.includes(baseline)) setBaseline(chosen[0] ?? ""); }, [chosen, baseline]);
  // 26.U4: "judge this run" (the start card, a golden run) - these files, this baseline
  const judge = useApp((s) => s.compareJudge);
  useEffect(() => {
    if (!judge) return;
    setChosen(judge.runs.filter((r) => runs.some((x) => x.id === r)));
    setBaseline(judge.baseline); setOver("whole"); setSignal(""); setRows(null);
    useApp.setState({ compareJudge: null });
  }, [judge, runs]);
  const [, setGoldenTick] = useState(0);
  const basePath = runs.find((r) => r.id === baseline)?.path;
  const golden = isGolden(basePath);

  /* ------------- T10b segment: state signals shared by the chosen files ------------- */
  const stateNames = useMemo(() => {
    const count = new Map<string, number>();
    runs.filter((r) => chosen.includes(r.id)).forEach((r) => r.signals.forEach((x) => {
      if (x.labels || x.discrete) count.set(x.name, (count.get(x.name) ?? 0) + 1);
    }));
    return Array.from(count).filter(([, n]) => n >= 2).map(([nm]) => nm).sort();
  }, [runs, chosen]);
  useEffect(() => { if (over === "segment" && !stateNames.includes(segState)) setSegState(stateNames[0] ?? ""); }, [over, stateNames, segState]);
  useEffect(() => {                         // the values the state takes in any chosen file (with their text)
    if (over !== "segment" || !segState) { setSegValues([]); return; }
    let off = false;
    Promise.all(chosen.filter((rid) => runs.find((r) => r.id === rid)?.signals.some((x) => x.name === segState))
      .map((rid) => api.segments(`${rid}/${segState}`).then((r) => r.byValue).catch(() => [])))
      .then((all) => {
        if (off) return;
        const m = new Map<number, string | null>();
        all.flat().forEach((v) => { if (!m.has(v.value) || (!m.get(v.value) && v.label)) m.set(v.value, v.label); });
        const vals = Array.from(m, ([value, label]) => ({ value, label })).sort((a, b) => a.value - b.value);
        setSegValues(vals);
        setSegValue((cur) => (cur !== null && vals.some((v) => v.value === cur) ? cur : vals[0]?.value ?? null));
      });
    return () => { off = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [over, segState, chosen.join(","), dataVersion]);
  useEffect(() => {
    if (over !== "segment" || !segState || segValue === null) { setSegWin(null); return; }
    let off = false;
    api.segmentsAcross(chosen, segState, segValue, segOcc).then((r) => { if (!off) setSegWin(r.windows); }).catch(() => { if (!off) setSegWin(null); });
    return () => { off = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [over, segState, segValue, segOcc, chosen.join(","), dataVersion]);
  const valueText = (v: number | null) => { const x = segValues.find((s) => s.value === v); return x?.label ?? (v === null ? "" : String(v)); };
  const occText = (k: number) => (k === -1 ? t("occLast") : t("occNth", { n: k }));
  const segment: SegmentChoice | null = over === "segment" && segWin
    ? { title: `${segState} = ${valueText(segValue)} · ${occText(segOcc)}`,
        windows: Object.fromEntries(segWin.filter((w) => w.t0 !== undefined).map((w) => [w.run, [w.t0!, w.t1!] as [number, number]])) }
    : over === "cursors" && span
      ? { title: t("anbOverSpanTitle", { a: momentText(span[0], lang, 4), b: momentText(span[1], lang, 4) }), span: true,
          windows: Object.fromEntries(chosen.map((rid) => [rid, span])) }
      : null;
  // in segment mode only the files where the segment was found take part
  const active = segment ? chosen.filter((rid) => segment.windows[rid]) : chosen;
  const segWaiting = (over === "segment" || over === "cursors") && !segment;
  const tolSet = hasLimit(tols.default) || Object.values(tols.signals).some(hasLimit);
  const tolKey = JSON.stringify(tols);
  // 26.U4: a golden run keeps the tolerances last used against it
  useEffect(() => { if (golden && basePath) rememberTolerances(basePath, tols); /* eslint-disable-next-line react-hooks/exhaustive-deps */ }, [tolKey, golden, basePath]);
  const runName = (rid: string) => fileLabel(allRuns, rid);
  // T46: a file has ONE colour everywhere (it was by position among the checked runs - unchecking
  // one recoloured the others)
  const runColor = (rid: string) => fileMark(runs, rid)?.color ?? TRACE_COLORS[Math.max(0, chosen.indexOf(rid)) % TRACE_COLORS.length];

  /* ------------- similarity list: debounced, cancellable, cached ------------- */
  const key = `${[...active].sort().join(",")}|${baseline}|${alignment}|${tolKey}|${dataVersion}|${segment ? JSON.stringify(segment.windows) : ""}|${segWaiting}`;
  useEffect(() => {
    jobRef.current?.cancel();                // a newer choice replaces any running computation
    jobRef.current = null;
    setSimError("");
    if (active.length < 2 || !baseline || segWaiting) { setSim(null); setShifts({}); setProgress(null); return; }
    const base = baseline === "mean" || active.includes(baseline) ? baseline : "mean";
    const hit = cache.get(key);
    if (hit) { setSim(hit.signals); setShifts(hit.shifts); setSimKey(key); setProgress(null); return; }
    setProgress(0);
    const h = window.setTimeout(() => {
      const job = startJob<{ signals: CompareAllRow[]; shifts?: Shifts }>("compareAll",
        { runs: active, baselineRun: base, alignment, tolerances: tols, points: LIST_POINTS, windows: segment?.windows ?? null },
        (p) => setProgress(p));
      jobRef.current = job;
      job.result.then((r) => {
        if (!r || jobRef.current !== job) return;            // cancelled or superseded
        cache.set(key, { signals: r.signals, shifts: r.shifts ?? {} });
        if (cache.size > 8) cache.delete(cache.keys().next().value!);
        setShifts(r.shifts ?? {});
        setSim(r.signals); setSimKey(key); setProgress(null); setLimit(PAGE);
      }).catch((e) => { if (jobRef.current === job) { setSimError(reasonText(t, String((e as Error).message))); setProgress(null); } });
    }, 350);                                  // wait until the user stops changing the choice
    return () => window.clearTimeout(h);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key]);
  useEffect(() => () => jobRef.current?.cancel(), []);       // leaving the panel stops the work

  const counts = useMemo(() => {
    const c = { all: 0, diff: 0, usual: 0, unsure: 0, same: 0 };
    (sim ?? []).forEach((x) => { if (!x.error) { c.all++; c[bucketOf(x.noise)]++; } });
    return c;
  }, [sim]);
  const list = useMemo(() => {
    const xs = (sim ?? []).filter((x) => !x.error && (bucket === "all" || bucketOf(x.noise) === bucket) && (!q.trim() || exactMatch(x.name, q)));
    return xs.sort((a, b) => (sort === "worst" ? 1 : -1) * (rankOf(a.noise) - rankOf(b.noise) || (a.matchPct ?? 0) - (b.matchPct ?? 0)));
  }, [sim, bucket, q, sort]);

  /* ------------------------------ detail ------------------------------ */
  // C13: the signal of file `rid` in the row `name` (a .mat's "ATT.Roll" is the log's "ATT.Roll [deg]")
  const sidIn = (rid: string, name: string) => `${rid}/${sim?.find((x) => x.name === name)?.sigs?.[rid] ?? name}`;
  // CMP-1: the plot the lines are in - their difference stands under it (none for a segment: its lines are on the segment's own time)
  const shownIn = useRef<string | null>(null);
  const detail = async (name: string, runsOf: string[]) => {
    setSignal(name);
    setBusy(true);
    try {
      const base = baseline !== "mean" && runsOf.includes(baseline) ? sidIn(baseline, name) : "mean";
      const own = !!segment && !segment.span, signals = runsOf.map((c) => sidIn(c, name));
      const r = await api.compare(signals, base, alignment, tols, segment?.windows, own ? 600 : 0);
      setRows(r.rows);
      if (!own && shownIn.current) useApp.setState({ compareDiff: { plotId: shownIn.current, signals, baseline: base, alignment, tolerances: tols, windows: null } });
    } catch (e) { useApp.setState({ compareDiff: null }); useApp.getState().toast({ kind: "error", text: reasonText(t, String((e as Error).message)) }); setRows(null); }
    finally { setBusy(false); }
  };
  const showInPlot = (name: string, runsOf: string[], newPlot: boolean) => {
    shownIn.current = null;
    if (segment && !segment.span) { useApp.setState({ compareDiff: null }); showSegmentPlot(name, runsOf, segment, newPlot, runColor, sim?.find((x) => x.name === name)?.sigs); return; }
    let full = false, made: string | null = null;
    const mine = useApp.getState().comparePlot;
    useApp.getState().commit((ws) => {
      const signals = runsOf.map((rid) => newPlotSignal(sidIn(rid, name), ws));
      colorLines({ id: "", title: name, signals }, useApp.getState().runs, ws);     // MR2: each recording its colour
      // review C4: a click flips through Compare's own plot (26.U4: its title follows) - made by the first click in a tab
      // of its own, found again by its id; it never takes over whichever plot of the user's happens to be active
      // round 2: the id lives in UI state only - after a restart the Similarity tab is found by its mark (or, made before
      // the mark, by its name in either language) and its active plot reused, never a second tab
      const byId = !newPlot && mine ? ws.tabs.find((tb) => tb.plots.some((p) => p.id === mine)) : undefined;
      const home = byId ?? (newPlot ? undefined : ws.tabs.find((tb) => isSimilarityTab(tb) && tb.plots.length));
      if (home) {
        const at = byId ? home.plots.findIndex((p) => p.id === mine) : Math.min(home.active, home.plots.length - 1);
        made = home.plots[at].id;
        home.plots[at] = { ...home.plots[at], signals, title: name };
        home.active = at; ws.activeTab = home.id;
        return ws;
      }
      if (newPlot) {
        const tab = activeTab(ws);
        const at = placePlot(tab, { id: uid("p"), title: name, signals });
        if (at < 0) { full = true; return ws; }
        tab.active = at;
        shownIn.current = tab.plots[at].id;
        return ws;
      }
      // its own tab: the user's tab keeps its plots and their layout (a fifth plot would turn 4 x 1 into 2 x 3)
      const plot = { id: uid("p"), title: name, signals };
      const tab: Tab = { id: uid("t"), name: translate(useApp.getState().lang, "simTabName"), kind: "similarity", rows: 1, cols: 1, plots: [plot], active: 0, linkX: true };
      ws.tabs.push(tab); ws.activeTab = tab.id;
      made = plot.id;
      return ws;
    });
    if (made) { shownIn.current = made; useApp.setState({ comparePlot: made }); }
    if (full) tabFullMessage();
  };
  const pick = (x: CompareAllRow, e: React.MouseEvent) => {
    const rs = x.runs ?? active;
    showInPlot(x.name, rs, e.shiftKey);
    detail(x.name, rs);
  };
  const current = sim?.find((x) => x.name === signal);
  const noiseOf = (r: CompareRow) => current?.diffs?.find((d) => d.run === r.id.split("/")[0])?.noise;
  // from when: where it left its noise (a delay is there all along)
  const since = (v?: NoiseVerdict | null) => (v?.verdict === "different" && v.t !== undefined && !v.delay
    ? ` · ${t(v.why === "brief" ? "cmpAt" : "cmpFrom", { t: marked`\u2066${momentText(v.t, lang, 5)}\u2069` })}` : "");
  const withinText = (r: CompareRow) => [
    r.within === "unknown" ? t("cmpWithinUnknown", { p: fmtNum(r.missingPct ?? 0, lang, 2) }) : r.within === "pass" ? t("cmpWithinYes") : t("cmpWithinNo", { p: fmtNum(r.outsidePct ?? 0, lang, 3) }),
    r.within === "fail" && r.missingPct ? t("cmpAlsoMissing", { p: fmtNum(r.missingPct, lang, 2) }) : "",
    r.within === "fail" && r.brief ? t(r.brief.count === 1 ? "cmpSpike" : "cmpSpikes", { n: r.brief.count, t: marked`\u2066${momentText(r.brief.t, lang, 5)}\u2069` }) : "",
    r.belowNoise ? t("cmpBelowNoise", { x: marked`\u2066±${fmtNum(r.belowNoise, lang, 3)}${detailUnit ? ` ${detailUnit}` : ""}\u2069` }) : "",
  ].filter(Boolean).join(" · ");
  const detailUnit = rows?.length ? signalUnit(allRuns, rows[0].id) : null;
  const detailRuns = current?.runs ?? active;
  // 26.U5: a changed tolerance judges the signal on screen again (after typing stops)
  const firstTol = useRef(true);
  useEffect(() => {
    if (firstTol.current) { firstTol.current = false; return; }
    if (!signal) return;
    const h = window.setTimeout(() => detail(signal, detailRuns), 350);
    return () => window.clearTimeout(h);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tolKey]);
  // this signal's own entry: the key it was found by (a file's "ATT.Roll" for "ATT.Roll [deg]"), else its name
  const ownKey = current?.tolKey ?? signal;
  const own: TolEntry = tols.signals[ownKey] ?? {};
  const setOwn = (e: TolEntry | null) => {
    const signals = { ...tols.signals };
    if (!e || !Object.keys(e).length) delete signals[ownKey]; else signals[ownKey] = e;
    setTols({ ...tols, signals });
  };
  /* ------------------------- 26.U4: the verdict per file ------------------------- */
  // only on a list computed for the current choice (not the previous one while the new one is computed)
  const dist = useMemo(() => (sim && simKey === key && baseline !== "mean" && !tolSet ? runDistances(sim, baseline, active) : null),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [sim, simKey, key, baseline, tolSet, active.join(",")]);
  const vs = useMemo(() => (sim && simKey === key && baseline !== "mean" && tolSet ? verdicts(sim, baseline, active) : null),
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [sim, simKey, key, baseline, tolSet, active.join(",")]);
  const showWorst = () => {
    const worst = vs?.flatMap((v) => v.failed).sort((a, b) => (b.outsidePct ?? 0) - (a.outsidePct ?? 0))[0];
    const x = worst && sim?.find((r) => r.name === worst.name);
    if (!x) return;
    setBucket("all"); setQ("");
    const rs = x.runs ?? active;
    showInPlot(x.name, rs, false);
    scrollTo.current = true;
    detail(x.name, rs);
  };
  // the worst failure's comparison is below the list: bring it into view once it is there
  const scrollTo = useRef(false);
  const blockRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (scrollTo.current && rows && blockRef.current) { scrollTo.current = false; blockRef.current.scrollIntoView({ block: "start", behavior: "smooth" }); }
  }, [rows]);
  const makeReport = () => {
    if (!sim || !vs) return;
    const rl = useApp.getState().ws.report?.lang ?? lang;
    const verdict = reportVerdict(sim, baseline, active, rl);
    // the failing signals, worst first (or the most different when all pass), each a plot of every file
    const failing = Array.from(new Set(vs.flatMap((v) => v.failed.map((f) => f.name))));
    const names = (failing.length ? failing : list.map((x) => x.name)).slice(0, 6);
    const tabName = `${translate(rl, "judgeReportTab")} · ${active.filter((r) => r !== baseline).map(runName).join(", ")}`.slice(0, 60);
    useApp.getState().commit((ws) => {
      const tab = { id: uid("t"), name: tabName, rows: 1, cols: 1, active: 0, linkX: true,
        plots: names.map((nm) => {
          const rs = sim.find((x) => x.name === nm)?.runs ?? active;
          const p = { id: uid("p"), title: nm, signals: rs.map((rid) => newPlotSignal(sidIn(rid, nm), ws)) };
          colorLines(p, useApp.getState().runs, ws);
          return p;
        }) };
      fitLayout(tab);
      ws.tabs.push(tab);
      ws.activeTab = tab.id;
      const r = { intro: "", summary: "", lang: rl, theme: "light" as const, ...(ws.report ?? {}) };
      ws.report = { ...r, title: r.title || verdict.title, scope: "tab", verdict, includeVerdict: true };
      // RE1: a report already written gets the verdict at its end (the default one has it by itself)
      if (ws.report.doc && !/\[\[\s*verdict\s*\]\]/i.test(ws.report.doc.text)) appendToDoc(ws, rl, "[[verdict]]");
      return ws;
    });
    actions.openReport();
    useApp.getState().toast({ kind: "info", text: translate(lang, "judgeReportReady", { tab: tabName }) });
  };
  const openTols = async () => {
    const path = await pickPath({ mode: "open", title: t("tolOpen"), exts: [".json"] });
    if (!path) return;
    try {
      const r = await api.loadTolerances(path);
      setTols(r.tolerances);
      useApp.getState().toast({ kind: "info", text: translate(lang, "tolOpened", { n: Object.keys(r.tolerances.signals).length, path: r.path }) });
    } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
  };
  const saveTols = async () => {
    const path = await pickPath({ mode: "save", title: t("tolSave"), exts: [".json"], defaultName: "tolerances.json" });
    if (!path) return;
    try {
      const r = await api.saveTolerances(path, tols);
      useApp.getState().toast({ kind: "info", text: translate(lang, "tolSaved", { path: r.path }) });
    } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
  };

  const align = async (sid: string) => {
    if (baseline === "mean") return;
    const { shift } = await api.shift(sidIn(baseline, signal), sid);
    await moveRun(sid.split("/")[0], shift);
  };
  // a file's time moved by `shift` s (one notice with Undo): *Align* on a signal, or IV10's shift found by itself
  const moveRun = async (rid: string, shift: number) => {
    const info = runs.find((r) => r.id === rid);
    if (!info) return;
    const undo = await moveFile(rid, (info.timeOffset ?? 0) + shift);
    if (!undo) return;
    useApp.getState().toast({
      kind: "info", text: translate(lang, "shiftedBy", { name: info.name, s: fmtNum(shift, lang, 4) }),
      action: { label: t("undo"), run: async () => { await undo(); if (signal) detail(signal, detailRuns); } },
    });
    if (signal) detail(signal, detailRuns);
  };
  const plotDiffs = async () => {
    setBusy(true);
    try {
      const ids = detailRuns.map((r) => sidIn(r, signal));
      let base = baseline !== "mean" && detailRuns.includes(baseline) ? sidIn(baseline, signal) : "mean";
      if (base === "mean") base = (await api.createDerived("mean", ids, { alignment }, `mean(${signal})`)).id;
      const made: string[] = [];
      for (const id of ids) {
        if (id === base) continue;
        // Q91: the baseline is kept - this difference belongs to its run, and a new run gets its own
        const r = await api.createDerived("sub", [id, base], { alignment, pinned: [1] }, `Δ ${signal} ${runName(id.split("/")[0])}`);
        made.push(r.id);
        useApp.setState({ runs: r.runs });
      }
      let full = false;
      useApp.getState().commit((ws) => {
        const tab = activeTab(ws);
        const p = { id: uid("p"), title: `Δ ${signal}`, signals: made.map((sig) => newPlotSignal(sig, ws)) };
        colorLines(p, useApp.getState().runs, ws);            // MR1: the one colour rule
        const at = placePlot(tab, p);
        if (at < 0) { full = true; return ws; }
        tab.active = at;
        return ws;
      });
      if (full) tabFullMessage();
    } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
    finally { setBusy(false); }
  };
  const exportList = async () => {
    const path = await pickPath({ mode: "save", title: t("exportResults"), exts: [".csv"], defaultName: "similarity.csv" });
    if (!path) return;
    const lines = ["signal,files,against_its_noise,match_pct,error_pct,rms_diff,max_abs_diff,min_correlation,pass"]
      .concat(list.map((x) => [`"${x.name}"`, x.runs?.length ?? "", `"${noiseText(t, lang, x.noise)}"`, x.matchPct, x.worstRmsPct, x.worstRmsDiff, x.worstMaxAbs, x.minCorrelation, x.pass ?? ""].join(",")));
    const r = await api.saveText(path, lines.join("\n"));
    useApp.getState().toast({ kind: "info", text: translate(lang, "savedTo", { path: r.path }) });
  };

  // one file (or none): not a dead end - open another one, or compare inside this file (nav1 / nav2, the IMUs…)
  if (runs.length < 2) {
    const only = runs.find((r) => r.format !== "derived");
    return (
      <aside className="side"><div className="side-head"><h2>{t("compare")}</h2></div>
        <div className="empty-state compare-empty">
          <p>{t("compareNeedsTwo")}</p>
          <button className="btn primary sm" onClick={() => useApp.setState({ browserOpen: true })}>{t("compareOpenAnother")}</button>
          {only && <>
            <p>{t("compareInsideHint")}</p>
            <button className="btn outline sm compare-similar" onClick={() => useApp.setState({ similarDialog: { runId: only.id, ids: [] } })}>{t("simCmd")}</button>
          </>}
        </div>
      </aside>
    );
  }

  return (
    <aside className="side" aria-label={t("compare")}>
      <div className="side-head"><h2>{t("compare")}</h2></div>
      <div className="tree analysis cmp-panel">
        <div className="afield"><span>{t("runsToCompare")}</span>
          {runs.map((r) => (
            <label key={r.id} className="acheck">
              <input type="checkbox" checked={chosen.includes(r.id)}
                onChange={(e) => setChosen((c) => (e.target.checked ? [...c, r.id] : c.filter((x) => x !== r.id)))} />
              <span className="run-dot" style={{ background: chosen.includes(r.id) ? runColor(r.id) : "transparent" }} />
              <span className="nm">{runName(r.id)}</span>
            </label>
          ))}
        </div>
        <label className="afield"><span>{t("baseline")}</span>
          <select value={baseline} onChange={async (e) => {
            if (e.target.value !== REF_FILE) { setBaseline(e.target.value); return; }
            // M2 (lecturer's review): a reference that is not open - the instructor's solution - as the baseline
            const p = await pickPath({ mode: "open", title: t("cmpRefTitle"), exts: DATA_EXTS });
            if (p) await openReference(p, chosen);
          }}>
            <option value="mean">{t("meanOfRuns")}</option>
            {runs.filter((r) => chosen.includes(r.id)).map((r) => <option key={r.id} value={r.id}>{isGolden(r.path) ? "★ " : ""}{runName(r.id)}</option>)}
            <option value={REF_FILE}>{t("cmpRefFile")}</option>
          </select></label>
        {/* 26.U4: a golden run is proposed for later recordings that have its signals, with its tolerances */}
        {baseline !== "mean" && basePath && (
          <label className="acheck golden-mark" title={t("goldenMarkHint")}>
            <input type="checkbox" checked={golden} onChange={(e) => {
              setGolden(basePath, e.target.checked, tols); setGoldenTick((n) => n + 1);
              useApp.getState().toast({ kind: "info", text: translate(lang, e.target.checked ? "goldenOn" : "goldenOff", { name: runName(baseline) }) });
            }} /> ★ {t("goldenMark")}</label>
        )}

        {/* ---------------- T10b: over the whole runs, or the same segment of each ---------------- */}
        <div className="afield"><span>{t("compareOver")}</span>
          <div className="seg wide small" role="group" aria-label={t("compareOver")}>
            {/* RW-1.4: one word each - at the panel's 280 px "Between the cursors" was cut; the full words are the tooltips */}
            <button className={`cmp-over-whole${over === "whole" ? " on" : ""}`} onClick={() => setOver("whole")} title={t("overWhole")}>{t("overWholeShort")}</button>
            <button className={over === "segment" ? "on" : ""} onClick={() => setOver("segment")} disabled={!stateNames.length}
              title={stateNames.length ? t("overSegmentHint") : t("overSegmentNone")}>{t("overSegmentShort")}</button>
            <button className={`cmp-over-span${over === "cursors" ? " on" : ""}`} onClick={() => setOver("cursors")} title={`${t("anbOverSpan")} - ${t("anbOverSpanHint")}`}>{t("overCursorsShort")}</button>
          </div></div>
        {over === "cursors" && !span && <p className="hint cmp-span-none">{t("anbOverSpanNone")}</p>}
        {over === "segment" && <div className="seg-pick">
          <label className="afield"><span>{t("segState")}</span>
            <select value={segState} onChange={(e) => setSegState(e.target.value)}>
              {stateNames.map((n) => <option key={n} value={n}>{n}</option>)}
            </select></label>
          <div className="arow">
            <label className="afield"><span>{t("segValue")}</span>
              <select value={segValue ?? ""} onChange={(e) => setSegValue(Number(e.target.value))}>
                {segValues.map((v) => <option key={v.value} value={v.value}>{v.label ?? fmtNum(v.value, lang, 6)}</option>)}
              </select></label>
            <label className="afield"><span>{t("segOccurrence")}</span>
              <select value={segOcc} onChange={(e) => setSegOcc(Number(e.target.value))}>
                {[1, 2, 3, 4, 5].map((k) => <option key={k} value={k}>{occText(k)}</option>)}
                <option value={-1}>{occText(-1)}</option>
              </select></label>
          </div>
          {segWin && <ul className="seg-wins">
            {segWin.map((w) => (
              <li key={w.run} className={w.t0 === undefined ? "missing" : ""}>
                <span className="run-dot" style={{ background: runColor(w.run) }} /><span className="nm">{runName(w.run)}</span>
                <span className="when">{w.t0 !== undefined
                  ? t("segAt", { t0: momentText(w.t0, lang, 4), d: fmtNum(w.t1! - w.t0, lang, 3) })
                  : w.missing === "signal" ? t("segNoSignal") : t("segNotFound", { n: w.count ?? 0 })}</span>
              </li>))}
          </ul>}
          <p className="hint">{t("segCompareHint")}</p>
        </div>}

        {/* ---------------- 26.U4: the verdict - per file, pass / fail against the baseline ---------------- */}
        {sim && baseline !== "mean" && active.length >= 2 && (simKey === key || !tolSet) && (
          <section className={`card judge-verdict${vs ? (vs.some((v) => v.failed.length) ? " fail bad" : vs.some((v) => v.unknown) ? " unsure" : " pass ok") : ""}`} aria-label={t("judgeHead", { base: runName(baseline) })}>
            <h3 className="card-title">{t("judgeHead", { base: runName(baseline) })}</h3>
            {vs ? <>
              <ul className="card-list">{vs.map((v) => (
                <li key={v.run} className={v.failed.length ? "fail" : v.unknown ? "unsure" : "pass"}>
                  <span className={v.failed.length ? "sim-fail" : v.unknown ? "sim-unsure" : "sim-pass"} aria-hidden="true">{v.failed.length ? "✗" : v.unknown ? "?" : "✓"}</span>
                  <span className="run-dot" style={{ background: runColor(v.run) }} />
                  <b className="nm">{runName(v.run)}</b>
                  <span className="jv-text">{verdictText(t, v)}</span>
                </li>))}
              </ul>
              <div className="card-next">
                {vs.some((v) => v.failed.length > 0) && <button className="btn primary" onClick={showWorst}>{t("judgeWorst")}</button>}
                <button className="btn outline" onClick={makeReport}>{t("judgeReport")}</button>
              </div>
            </> : <>
              {/* M2: without tolerances each run's distance from the reference, the farthest first */}
              {dist && dist.length > 0 && <ul className="card-list run-distance">{dist.map((d) => (
                <li key={d.run}>
                  <span className="run-dot" style={{ background: runColor(d.run) }} />
                  <b className="nm">{runName(d.run)}</b>
                  <span className="jv-text">{d.differ ? t("cmpRunDist", { n: d.differ, m: d.signals, pct: fmtNum(d.rmsPct, lang, 3), sig: d.worst }) : t("cmpRunNear")}</span>
                </li>))}
              </ul>}
              <p className="card-meta">{t("judgeNoTol", { base: runName(baseline) })}{" "}
              <button className="linklike" onClick={() => { setSettingsOpen(true); requestAnimationFrame(() => document.querySelector(".tol-head")?.scrollIntoView({ block: "center" })); }}>{t("judgeSetTol")}</button></p></>}
          </section>
        )}

        {/* ---------------- similarity list ---------------- */}
        <div className="sim-head">
          <h3 className="eyebrow">{t("similarity")}</h3>
          <button className="linklike" onClick={() => setSort(sort === "worst" ? "best" : "worst")} title={t("sortToggle")}>
            {sort === "worst" ? t("leastSimilarFirst") : t("mostSimilarFirst")} ⇅</button>
        </div>
        {/* US-1: the next question after "how different" - in what order - is one link here (the files' message used to
            send a first comparison straight into the Investigate screen) */}
        {sim && baseline !== "mean" && active.length >= 2 && !segment && (
          <p className="hint cmp-parted"><button className="linklike cmp-parted-link" title={t("cmpPartedHint")}
            onClick={() => { void import("../compareRuns").then((m) => m.openWhereTheyParted([baseline], active.filter((x) => x !== baseline))); }}>{t("cmpPartedLink")}</button></p>
        )}
        {(chosen.length < 2 || (segment && active.length < 2)) && <p className="hint">{t(segment ? "segNeedTwo" : "pickTwo")}</p>}
        {progress !== null && (
          <div className="sim-progress" role="progressbar" aria-valuenow={Math.round(progress * 100)} aria-label={t("similarity")}>
            <span style={{ width: `${Math.max(3, progress * 100)}%` }} />
          </div>
        )}
        {simError && <p className="hint err">{simError}</p>}
        {/* US-1: files that share no time at all (two runs, each from its own start) - said, with the one action that
            puts them on one time: their starts together (the file's time shift; Undo in the notice) */}
        {baseline !== "mean" && active.filter((rid) => rid !== baseline).map((rid) => {
          const a = runs.find((r) => r.id === baseline), b = runs.find((r) => r.id === rid);
          if (!a || !b || (b.start <= a.end && b.end >= a.start)) return null;
          return (
            <p key={rid} className="hint cmp-apart" data-run={rid}>
              {t("cmpApart", { name: marked`\u2068${runName(rid)}\u2069`, base: marked`\u2068${runName(baseline)}\u2069` })}{" "}
              <button className="btn outline sm cmp-apart-align" title={t("cmpShiftAlignHint")} onClick={() => void moveRun(rid, a.start - b.start)}>{t("cmpApartAlign")}</button>
            </p>);
        })}
        {sim && (
          <>
            {/* IV10: a file that is the baseline shifted in time - said, with the action that lines it up */}
            {Object.entries(shifts).filter(([rid]) => active.includes(rid)).map(([rid, x]) => (
              <p key={rid} className="hint cmp-shift" data-run={rid}>
                {t("cmpShift", { name: marked`\u2068${runName(rid)}\u2069`, base: marked`\u2068${runName(baseline)}\u2069`,
                  s: fmtNum(Number(Math.abs(x.later).toPrecision(3)), lang, 6), u: String(Number(x.uncertainty.toPrecision(2))), n: x.signals.length,
                  when: t(x.later > 0 ? "cmpShiftLater" : "cmpShiftEarlier") })}{" "}
                <button className="btn outline sm cmp-shift-align" title={t("cmpShiftAlignHint")} onClick={() => void moveRun(rid, -x.later)}>
                  {t("cmpShiftAlign")}</button>
              </p>
            ))}
            <div className="sim-pills" role="group">
              {(["all", "diff", "usual", "unsure", "same"] as Bucket[]).filter((b) => !["usual", "unsure"].includes(b) || counts[b] > 0).map((b) => (
                <button key={b} className={`pill ${b}${bucket === b ? " on" : ""}`} onClick={() => { setBucket(b); setLimit(PAGE); }}
                  title={t(`bucketHint_${b}` as never)}>{t(`bucket_${b}` as never)} <b>{counts[b]}</b></button>
              ))}
            </div>
            {counts.all > 12 && (
              <label className="filter sim-filter"><Icon.Search />
                <input value={q} onChange={(e) => { setQ(e.target.value); setLimit(PAGE); }} placeholder={t("searchSignals")} aria-label={t("searchSignals")} /></label>
            )}
            <p className="hint sim-click-hint">{t("simClickHint")}</p>
            <div className="sim-list" role="list">
              {list.slice(0, limit).map((x) => {
                const b = bucketOf(x.noise);
                return (
                  <button key={x.name} role="listitem" data-verdict={b} data-match={x.matchPct ?? 0} className={`sim-row${signal === x.name ? " on" : ""}`} onClick={(e) => pick(x, e)}
                    title={`${x.name}\n${t("simMatch", { p: fmtNum(x.matchPct ?? 0, lang, 3) })}\n${t("errorPct")}: ${fmtNum(x.worstRmsPct ?? null, lang, 3)}% · RMS Δ ${fmtNum(x.worstRmsDiff ?? null, lang, 4)} · max |Δ| ${fmtNum(x.worstMaxAbs ?? null, lang, 4)} · ${t("corr")} ${fmtNum(x.minCorrelation ?? null, lang, 4)}\n${t("simRowHint")}`}>
                    <span className="sim-name">{x.name}
                      {/* U5: with a tolerance, every row says pass / fail */}
                      {x.pass === false && <span className="sim-fail" aria-label={t("fail")} title={t("fail")}>✗</span>}
                      {x.pass === true && <span className="sim-pass" aria-label={t("pass")} title={t("pass")}>✓</span>}
                      {x.within === "unknown" && <span className="sim-unsure" aria-label={t("cmpWithinUnknownShort")} title={t("cmpWithinUnknownShort")}>?</span>}
                      {x.skipped && <span className="sim-skip">{t("tolSkipped")}</span>}
                      {x.tolKey && !x.skipped && <span className="sim-own" title={t("tolOwn")} aria-label={t("tolOwn")}>±</span>}</span>
                    <span className={`sim-pct ${b}`} title={`${noiseText(t, lang, x.noise, true)}\n${t("simNoiseHint")}`}>{noiseText(t, lang, x.noise)}</span>
                    <span className="sim-bar"><span className={b} style={{ width: `${Math.max(2, x.matchPct ?? 0)}%` }} /></span>
                    <Spark values={x.profile} bucket={b} />
                  </button>
                );
              })}
              {!list.length && (() => {
                // nothing searched and every row failed: say why (the comparison table's own reason), not "no match for “”"
                const why = !q.trim() && bucket === "all" && !counts.all ? reasonText(t, (sim ?? []).find((x) => x.error)?.error ?? "") || undefined : undefined;
                return <p className="hint">{why ?? t("noMatches", { q })}</p>;
              })()}
              {list.length > limit && <button className="btn outline sm" onClick={() => setLimit(limit + PAGE)}>{t("showMore", { n: list.length - limit })}</button>}
            </div>
            <div className="arow wrap">
              <button className="btn outline" onClick={() => sim && useApp.setState({ compareTable: { rows: sim, baseline, fileCount: active.length, tol: tolSet, segment: segment ?? undefined } })}>{t("compareTableBtn")}</button>
              <button className="btn outline" onClick={exportList} disabled={!list.length}>{t("exportResults")}</button>
            </div>
          </>
        )}

        {/* ---------------- selected signal ---------------- */}
        {signal && rows && (
          <div className="cmp-block" ref={blockRef}>
            <h3 className="card-title">{signal} <span className="muted">· {baseline === "mean" ? t("meanOfRuns") : runName(baseline)}</span></h3>
            <table className="data cmp2">
              {/* review C8: the differences in the signal's own unit (the % - of its range - in the RMS cell's tooltip) */}
              <thead><tr><th className="num">{t("rmsDiff")}{detailUnit && <span className="th-unit"> [{detailUnit}]</span>}</th>
                <th className="num">{t("maxDiff")}{detailUnit && <span className="th-unit"> [{detailUnit}]</span>}</th>
                <th className="num" title={t("corr")}>{t("corrShort")}</th>{tolSet && <th className="num">{t("inTol")}</th>}</tr></thead>
              {rows.map((r) => (
                <tbody key={r.id}>
                  <tr className="name-row"><td colSpan={tolSet ? 4 : 3}>
                    <span className="run-dot" style={{ background: runColor(r.id.split("/")[0]) }} />
                    <span className="nm">{runName(r.id.split("/")[0])}</span>
                    {baseline !== "mean" && !segment && <button className="iconbtn sm act" title={t("alignInTime")} aria-label={t("alignInTime")} onClick={() => align(r.id)}><Icon.Link /></button>}
                  </td></tr>
                  <tr>
                    <td className="num" title={r.rmsPct === null ? t("cmpNoPercent") : r.rmsPct !== undefined ? t("rmsPctOfRange", { p: fmtNum(r.rmsPct, lang, 3) }) : undefined}>
                      {fmtNum(r.rmsDiff, lang, 3)}</td>
                    <td className="num">{fmtNum(r.maxAbsDiff, lang, 3)}</td>
                    <td className="num">{fmtNum(r.correlation, lang, 4)}</td>
                    {tolSet && <td className="num">{r.within === "unknown" ? <span className="pf unsure">?</span> : r.pass === undefined ? <span className="muted">—</span>
                      : <span className={`pf ${r.pass ? "ok" : "bad"}`} title={r.outsidePct ? t("outsideShare", { pct: fmtNum(r.outsidePct, lang, 3) }) : undefined}>{fmtNum(r.withinPct, lang, 3)}%</span>}</td>}
                  </tr>
                  {/* CMP-1 (f): two answers, always both - the same or not (its own noise, its written digits), and within the
                      tolerance or not: a tolerance never hides a difference */}
                  <tr className="cmp-said"><td colSpan={tolSet ? 4 : 3}>
                    <p className="noise-said"><span className="muted">{t("cmpSameQ")}</span> {noiseText(t, lang, noiseOf(r), true)}{since(noiseOf(r))}</p>
                    {r.within && <p className="within-said"><span className="muted">{t("cmpWithinQ")}</span> {withinText(r)}</p>}
                  </td></tr>
                </tbody>
              ))}
            </table>
            {/* U5: where and why it fails - the difference over time with the tolerance band: under the plot (CompareBand), here
                only for a segment, whose lines are on the segment's own time */}
            <DiffChart segment={!!segment} unit={detailUnit} traces={rows.filter((r) => r.trace).map((r) => ({ id: r.id, color: runColor(r.id.split("/")[0]),
              name: runName(r.id.split("/")[0]), trace: r.trace! }))} />
            {(() => {
              const go = segment || baseline === "mean" ? null : quatAngles(detailRuns.filter((r) => r !== baseline).map((r) => [sidIn(baseline, signal), sidIn(r, signal)]));
              return go && <p className="hint cmp-quat">{t("ancQuatAngleWhy")}{" "}
                <button className="btn outline sm cmp-quat-angle" onClick={() => { go().catch((e) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) })); }}>{t("ancQuatAngleShow")}</button></p>;
            })()}
            <div className="arow wrap">
              {!segment && <button className="btn outline" disabled={busy} onClick={plotDiffs}>{t("plotDiffs")}</button>}
            </div>
            {/* 26.U5: this signal's own tolerance (empty fields: every signal's, greyed) */}
            <div className="tol-signal">
              <h4 title={t("tolSignalHint")}>{t("tolSignalHead")}
                {tols.signals[ownKey] && <button className="linklike" onClick={() => setOwn(null)}>{t("tolUseDefault")}</button>}</h4>
              <TolFields entry={own} inherited={tols.default} onChange={(e) => setOwn(e)} />
              <label className="acheck"><input type="checkbox" checked={!!own.skip}
                onChange={(e) => { const x = { ...own }; if (e.target.checked) x.skip = true; else delete x.skip; setOwn(x); }} /> {t("tolSkip")}</label>
            </div>
          </div>
        )}

        {/* D4: what differs in the files' parameters - context for the list above, so after it */}
        {baseline !== "mean" && active.length >= 2 && (
          <ParamDiffs base={baseline} others={active.filter((r) => r !== baseline)} name={runName} color={runColor} />
        )}

        {/* M2: signals named differently in the files, paired by hand (kept in the tolerances) */}
        {baseline !== "mean" && active.length >= 2 && (
          <ComparePairs runs={runs} base={baseline} others={active.filter((r) => r !== baseline)} tols={tols} setTols={setTols} />
        )}

        {/* ---------------- settings ---------------- */}
        <button className="sim-settings-toggle" aria-expanded={settingsOpen} onClick={() => setSettingsOpen(!settingsOpen)}>
          <Icon.Chevron className="chev" /> {t("compareSettings")}
          {(tolSet || alignment !== "linear") && <span className="tag">•</span>}
        </button>
        {settingsOpen && <>
          <h4 className="tol-head">{t("tolDefaultHead")}</h4>
          <TolFields entry={tols.default} onChange={(e) => setTols({ ...tols, default: e })} />
          <div className="arow wrap">
            <button className="btn outline sm" onClick={openTols}>{t("tolOpen")}</button>
            <button className="btn outline sm" onClick={saveTols} disabled={!tolSet && !Object.keys(tols.signals).length}>{t("tolSave")}</button>
            {(tolSet || Object.keys(tols.signals).length > 0) && <button className="linklike" onClick={() => setTols({ default: {}, signals: {} })}>{t("tolClear")}</button>}
          </div>
          {sim && simKey === key && <TolPropose key={`${active.join()}|${JSON.stringify(segment?.windows ?? null)}`} runs={active} rows={sim} windows={segment?.windows ?? null} tols={tols} setTols={setTols} />}
          <label className="afield"><span>{t("alignment")}</span>
            <select value={alignment} onChange={(e) => setAlignment(e.target.value)}>
              <option value="linear">{t("alignLinear")}</option><option value="nearest">{t("alignNearest")}</option>
            </select></label>
        </>}
      </div>
    </aside>
  );
}
