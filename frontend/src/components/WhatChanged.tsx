import { joined, marked } from "../i18n/drawn";
import { useEffect, useMemo, useRef, useState } from "react";
import { momentText } from "../moment";
import { changeSign, changeSize, changeWord } from "../changeSaid";
import { api, type ChangeChain, type ChangeCluster, type ComparedChange, type ComparedRecording, type CompareAlign, type FirstChange,
  type LagResult, type RunInfo } from "../api";
import { pathThin } from "../thin";
import { actions, activeTab, colorLines, fileLabel, newPlotSignal, rangeKey, signalName, TRACE_COLORS, uid, useApp, type CaseSnapshot, type Plot, type Tab } from "../store";
import { fmtNum, useT } from "../i18n";
import { Icon } from "../icons";
import { record } from "../investigation";
import { translate, type Lang } from "../i18n";
import { analysisTargets, apart, homeFile, inTarget, recordingOf, signalInRecording, signalInTarget, targetName, targetShort, type Target } from "../recordings";
import { askJoin, joinCandidates, type JoinSet } from "../recGroups";
import TargetSelect from "./TargetSelect";
import { targetOf } from "../parted";
import { caseAnswered, reportItems } from "../cases";
import { openMenu } from "./Overlays";
import { stableKey, wcSignalIds, wcSnapshot, type WcSettings } from "../investigationKinds";
import { CaseNotice } from "./CaseList";
import WcModes from "./WcModes";
import { usePlace } from "../shell/PanelFrame";
import { showPlotsBeside } from "./rail";

/** signals' names (a tab's ids -> the names a case keeps) */
/* The question last asked, kept while its answer is the latest: the section drawn anew (moved beside the plots by
   Open as a tab, Back to the plots) asks nothing again - it asked the server twice and reset what was opened. */
let lastPick: { a: number; b: number; id: string | null; ev: string | null } | null = null;
let lastAsk: { key: string; at: string; p: ReturnType<typeof api.firstChange> } | null = null;
function askOnce(a: number, b: number, q: [string[], string[], string | null], rec: string[]) {
  const key = JSON.stringify([a, b, q, rec]);
  // a file read again, a signal made or changed: asked again
  const at = useApp.getState().runs.map((r) => `${r.id}:${r.version ?? ""}:${r.format === "derived" ? r.signals.map((x) => x.version ?? "").join(",") : ""}`).join("|");
  if (lastAsk && lastAsk.key === key && lastAsk.at === at) return lastAsk.p;
  const p = api.firstChange(a, b, q[0], q[1], [], q[2], { recording: rec });
  lastAsk = { key, at, p };
  p.catch(() => { if (lastAsk?.p === p) lastAsk = null; });
  return p;
}

const namesOf = (ids: string[]) => [...new Set(ids.map((id) => id.slice(id.indexOf("/") + 1)))];

/** The state signals of a recording (texts, or a few whole values) - what *from a state's start* can count from. */
function stateSignals(run: RunInfo | undefined): string[] {
  return (run?.signals ?? []).filter((s) => (s.labels && Object.keys(s.labels).length > 0) || s.discrete).map((s) => s.name);
}

/** Investigation step 4: around the selected span, which signals left their usual range first -
 *  ranked CANDIDATES with a small picture each, grouped when the sample rates cannot tell them apart,
 *  a warning that earlier is not cause, and the lag between two of them.
 *  MR7 (owner, 2026-12-16): one RECORDING at a time - "which came first" means something only inside one flight. By
 *  default the one the event is in (the one whose signal is most unusual in the span), every signal of it - what leads
 *  to it is often not on the plots. Another recording is never mixed into the ranking: *Compare with* runs the same
 *  analysis on it against its own usual level, lined up in time as chosen, as its own column. */
export default function WhatChanged() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);
  const span = useApp((s) => s.whatChanged)!;
  const ws = useApp((s) => s.ws);
  // IV6: a case opened again starts from its settings (else the defaults, and a *Compare with* kept on purpose)
  const [init] = useState(() => span.init);
  const [scope, setScope] = useState<"file" | "tab" | "all">(init?.scope ?? "file");
  const [recId, setRecId] = useState<string | null>(null);
  const [eventRec, setEventRec] = useState<string | null>(null);   // the file the event is in (the default)
  const [follow, setFollow] = useState(false);                     // Join clicked here: follow the file into its recording
  // IV2: *Compare with* is kept for a new span only when the user chose it while What changed is open (wcKeep)
  const [keep] = useState(() => (init ? { cmp: init.cmp?.length ? targetOf(analysisTargets(runs), init.cmp)?.id ?? "" : "",
    align: init.align ?? null, state: init.state ?? "" } : useApp.getState().wcKeep));
  const [cmp, setCmp] = useState(keep?.cmp ?? "");
  const [alignPick, setAlignPick] = useState<CompareAlign | null>(keep?.align ?? null);
  const [statePick, setStatePick] = useState(keep?.state ?? "");
  const [compared, setCompared] = useState<ComparedRecording | null>(null);
  const [joinSets, setJoinSets] = useState<JoinSet[]>([]);
  // a long list (a flight log has hundreds of signals): a filter, rows and groups hidden, groups closed
  const [filter, setFilter] = useState("");
  const [hidden, setHidden] = useState<string[]>([]);
  const [opened, setOpened] = useState<string[]>([]);
  const [items, setItems] = useState<FirstChange[] | null>(null);
  // the answer's snapshot, stamped with what it was asked for (a stale one never meets newer settings)
  const [snap, setSnap] = useState<{ s: CaseSnapshot; stamp: string } | null>(null);
  const journalText = useRef("");
  const [base, setBase] = useState<[number, number] | null>(null);
  const [noRoom, setNoRoom] = useState(false);       // nothing before the span to learn the usual level
  const [err, setErr] = useState("");
  const [picked, setPicked] = useState<string[]>([]);
  const [showSame, setShowSame] = useState(false);
  const [lag, setLag] = useState<(LagResult & { a: string; b: string }) | null>(null);
  // Q130-Q133: clusters of changes, the likeliest first, what cannot tell anything left out
  const [clusters, setClusters] = useState<ChangeCluster[]>([]);
  const [chain, setChain] = useState<ChangeChain | null>(null);
  const [eventId, setEventId] = useState<string | null>(null);
  const [skipped, setSkipped] = useState<Record<string, number>>({});
  const [showSkipped, setShowSkipped] = useState(false);
  const [order, setOrder] = useState<"likely" | "time">("likely");
  const [openC, setOpenC] = useState<string[]>([]);            // opened clusters (by their first id)
  const [openP, setOpenP] = useState<string[]>([]);            // opened name groups (cluster|prefix)
  const listRef = useRef<HTMLOListElement>(null);

  // IV2: the recordings, and under a joined one each of its files - chosen here only (never the links or the groups)
  const targets = useMemo(() => analysisTargets(runs), [runs]);
  const tabSigs = useMemo(() => {
    const tb = activeTab(ws);
    return [...new Set(tb.plots.filter((p) => (p.mode ?? "time") === "time").flatMap((p) => p.signals.map((s) => s.sig)))]
      .filter((id) => !id.startsWith("derived/") || runs.some((r) => r.signals.some((s) => s.id === id)));
  }, [ws, runs]);
  // what is looked at: the one chosen (a recording or one file of a joined one); after Join in the hint here, the file
  // is followed into its recording; one gone (a split) falls back to the recording its file is now
  const want = recId && follow ? recordingOf(runs, recId) ?? recId : recId;
  const rec: Target | undefined = targets.find((r) => r.id === want) ?? (recId ? targets.find((r) => r.id === recordingOf(runs, recId)) : undefined);
  const recRun = runs.find((r) => r.id === rec?.id);
  // IV1: the tab's made signals of it too (homeRecording / IV2 homeFile); a file's own ids when one file is looked at
  const recSigs = useMemo(() => (rec ? [...new Set(tabSigs.filter((id) => inTarget(runs, rec, id))
    .map((id) => (id.startsWith("derived/") ? id : signalInTarget(runs, rec, id) ?? id)))] : []), [tabSigs, runs, rec]);
  // "every signal": its own and the new signals made from it alone (Create signals)
  const derivedOf = useMemo(() => (rec ? (runs.find((r) => r.format === "derived")?.signals ?? [])
    .filter((s) => inTarget(runs, rec, s.id)).map((s) => s.id) : []), [runs, rec]);
  const nRec = recRun?.signals.length ?? 0;
  // IV2: another file of the same joined recording may be compared with; never one that shares a file with it
  const cmpRec = rec ? targets.find((r) => r.id === cmp && apart(r, rec)) : undefined;
  const cmpRun = runs.find((r) => r.id === cmpRec?.id);
  // *as aligned* only when the files were aligned (a time offset on either); by default then, else *from the start*
  const alignedToo = !!cmpRec && [...(rec?.runIds ?? []), ...cmpRec.runIds].some((id) => (runs.find((r) => r.id === id)?.timeOffset ?? 0) !== 0);
  const states = stateSignals(recRun).filter((n) => cmpRun?.signals.some((s) => s.name === n));
  const align: CompareAlign = alignPick === "aligned" && !alignedToo ? "start" : alignPick === "state" && !states.length ? "start"
    : alignPick ?? (alignedToo ? "aligned" : "start");
  const stateName = states.includes(statePick) ? statePick : states.find((n) => /mode|state|phase/i.test(n)) ?? states[0] ?? "";
  // the user's own choice of the comparison, on purpose: kept for the next span while What changed stays open
  const chooseCmp = (p: Partial<{ cmp: string; align: CompareAlign | null; state: string }>) => {
    const next = { cmp, align: alignPick, state: statePick, ...p };
    setCmp(next.cmp); setAlignPick(next.align); setStatePick(next.state);
    useApp.setState({ wcKeep: next.cmp ? next : null });
  };
  useEffect(() => () => { if (!useApp.getState().whatChanged) { useApp.setState({ wcKeep: null }); lastPick = null; } }, []);

  // the file the event is in (IV2: a file of a joined recording, not the whole one): the one whose signal is most
  // unusual inside the span
  useEffect(() => {
    let gone = false;
    const own = homeFile(runs, tabSigs.find((id) => homeFile(runs, id)) ?? "");
    const first = own ?? targets[0]?.id ?? null;
    // IV6: a case's own recording / file when it is opened again (the event's file still marked in the list)
    const asked = init ? targetOf(targets, init.rec)?.id : undefined;
    const done = (id: string | null, ev: string | null) => {
      if (gone) return;
      setRecId(asked ?? id); setEventRec(id); setEventId(ev);
      lastPick = { a: span.a, b: span.b, id, ev };
    };
    // IV7b: ... with the event it was asked with - the same question, whatever the tab shows now
    if (asked) { done(init?.ev ? homeFile(runs, init.ev) ?? asked : asked, init?.ev ?? null); return; }
    // the same span drawn anew (Open as a tab moved the section beside the plots): the same event and file - the tab
    // shown now is the one just made from the answer, and choosing from it changed the question and its answer
    if (lastPick && lastPick.a === span.a && lastPick.b === span.b && targets.some((x) => x.id === lastPick!.id)) { done(lastPick.id, lastPick.ev); return; }
    if (!tabSigs.length) { done(first, null); return; }
    api.suggestCondition(span.a, span.b, tabSigs)
      .then((s) => done((s.id && homeFile(runs, s.id)) || first, s.id ?? null))
      .catch(() => done(first, null));
    return () => { gone = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [span.a, span.b]);
  // two open files that look like one flight but are not joined: a split flight gives a partial answer - say so
  const members = rec?.members.join("|") ?? "";
  useEffect(() => {
    let gone = false;
    setJoinSets([]);
    if (!rec) return;
    joinCandidates(rec.members).then((sets) => { if (!gone) setJoinSets(sets); });
    return () => { gone = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [members, runs.length]);

  // IV7b: a case of the tab's signals opened again reads the signals it NAMED then (by name), not what the tab shows
  // now - else "differs from the snapshot" would compare two questions; the ones gone are said
  const pinned = useMemo(() => (init?.scope === "tab" && init.signals && rec ? wcSignalIds(runs, rec.runIds, init.signals) : null),
    [init, runs, rec?.runIds.join("|")]);   // eslint-disable-line react-hooks/exhaustive-deps
  const tabIds = pinned ? pinned.ids : recSigs;
  const stampOf = () => `${span.a}|${span.b}|${scope}|${rec?.runIds.join("|") ?? ""}|${eventId ?? ""}`;
  const request = (): [string[], string[], string | null] | null => {
    if (!rec) return null;
    const sigs = scope === "tab" ? tabIds : scope === "all" ? derivedOf : [];
    // the event's own signal when it is of what is looked at - named as it names it: a file's signal as the joined
    // recording names it, a joined recording's link as its file (else the server picks the most unusual)
    const ev = !eventId ? null : sigs.includes(eventId) ? eventId : signalInTarget(runs, rec, eventId);
    return [sigs, scope === "tab" ? [] : [rec.id], ev];
  };
  useEffect(() => {
    const q = request();
    if (!q || !rec) return;
    let gone = false;
    setItems(null); setSnap(null); setErr(""); setPicked([]); setLag(null);
    const stamp = stampOf();
    askOnce(span.a, span.b, q, rec.runIds)
      .then((r) => {
        if (gone) return;
        setItems(r.items); setBase(r.base); setNoRoom(!!r.noRoom);
        setClusters(r.clusters ?? []); setSkipped(r.skipped ?? {}); setChain(r.chain ?? null);
        setOpenC((r.clusters ?? []).slice(0, 1).map((c) => c.first));     // the likeliest cluster open
        const top = r.items.filter((x) => x.status === "changed").slice(0, 4).map((x) => `${x.name} (${(x.rel! >= 0 ? "+" : "") + x.rel!.toFixed(2)} s)`);
        // IV6: the answer's snapshot - its case is found / made below (with the settings as they are then)
        journalText.current = translate(useApp.getState().lang, "jChanged", { a: momentText(span.a, useApp.getState().lang), b: momentText(span.b, useApp.getState().lang), list: top.join(", ") || "–" });
        setSnap({ stamp, s: wcSnapshot(r.items, scope === "tab" ? namesOf(q[0]) : undefined) });
      })
      .catch((e) => { if (!gone) setErr(String((e as Error).message)); });
    return () => { gone = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [span.a, span.b, scope, rec?.id, rec?.runIds.join("|"), eventId]);
  // the compared recording: its own call, so choosing it does not redraw the list
  useEffect(() => {
    const q = request();
    setCompared(null);
    if (!q || !rec || !cmpRec) return;
    let gone = false;
    api.firstChange(span.a, span.b, q[0], q[1], [], q[2], { recording: rec.runIds, compare: cmpRec.runIds, align, state: align === "state" ? stateName : null })
      .then((r) => { if (!gone) setCompared(r.compared ?? null); })
      .catch((e) => { if (!gone) setErr(String((e as Error).message)); });
    return () => { gone = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [span.a, span.b, scope, rec?.id, rec?.runIds.join("|"), cmpRec?.id, cmpRec?.runIds.join("|"), align, stateName]);
  useEffect(() => () => useApp.setState({ changeMarks: null }), []);      // the dashed lines go with the section
  // IV6: the answer is a case (cases.ts: a new question makes one, the same question compares with its snapshot); the
  // settings as they are now - choosing *Compare with* afterwards is the same answer's question, refined
  const asked = request();
  const settings: WcSettings | null = rec && asked ? { a: span.a, b: span.b, rec: rec.runIds, scope,
    ...(scope === "tab" ? { signals: pinned ? init!.signals! : namesOf(asked[0]) } : {}), ...(asked[2] ? { ev: asked[2] } : {}),
    ...(cmpRec ? { cmp: cmpRec.runIds, align, ...(align === "state" ? { state: stateName } : {}) } : {}) } : null;
  const settingsKey = settings ? stableKey(settings) : "";
  useEffect(() => {
    if (!snap || !settings || snap.stamp !== stampOf()) return;
    const id = caseAnswered("whatChanged", settings, snap.s);
    // the same answer shown again (the section moved beside the plots and was drawn anew): no second journal line
    const j = useApp.getState().journal;
    if (journalText.current && j[j.length - 1]?.text !== journalText.current) record(journalText.current, true, "changed", id ?? undefined);
    journalText.current = "";
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [snap, settingsKey]);

  const caseOpen = useApp((s) => s.caseOpen);
  const close = () => useApp.setState({ whatChanged: null, changeMarks: null });
  const place = usePlace();
  // review C5: four groups that do not overlap and add up to every signal asked about - what tells nothing (constant, a
  // counter, a heartbeat) is left out whatever its status, so it is counted there only
  const changed = (items ?? []).filter((x) => x.status === "changed" && !x.skip);
  const same = (items ?? []).filter((x) => x.status === "same" && !x.skip);
  const unsure = (items ?? []).filter((x) => x.status === "unsure" && !x.skip);
  const nodata = (items ?? []).filter((x) => x.status === "nodata" && !x.skip);
  // the filter: every word in the name (or the file's), in any case
  const words = filter.toLowerCase().split(/\s+/).filter(Boolean);
  const visible = (x: FirstChange) => !hidden.includes(x.id) && words.every((w) => signalName(runs, x.id).toLowerCase().includes(w));
  const byId = useMemo(() => new Map((items ?? []).map((x) => [x.id, x])), [items]);
  // Q133: what cannot tell anything (constant, a counter or clock, a heartbeat) - out unless asked
  const leftOut = (items ?? []).filter((x) => x.skip);
  const nSkipped = Object.values(skipped).reduce((a, b) => a + b, 0);
  // the clusters as shown: their members filtered; by likelihood (the server's order) or by time
  const shownClusters = useMemo(() => {
    const cs = clusters.map((c) => ({ ...c, ids: c.ids.filter((id) => { const x = byId.get(id); return !!x && visible(x); }) })).filter((c) => c.ids.length);
    if (order === "time") {
      cs.sort((p, q) => p.t0 - q.t0);
      for (const c of cs) c.ids = [...c.ids].sort((p, q) => byId.get(p)!.t! - byId.get(q)!.t!);
    }
    return cs;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [clusters, byId, hidden.join("|"), filter, order]);
  const shown = shownClusters.flatMap((c) => c.ids.map((id) => byId.get(id)!));
  // the dashed lines on the plots: the rows in the list (IV2: one file looked at - also on its joined recording's lines)
  useEffect(() => {
    const link = (id: string) => (rec?.of ? signalInRecording(runs, rec.of, id) : null);
    if (items) useApp.setState({ changeMarks: Object.fromEntries(shown.flatMap((x) => [[x.id, x.t!], ...(link(x.id) ? [[link(x.id)!, x.t!]] : [])])) });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [items, shown.map((x) => x.id).join("|")]);
  const hide = (ids: string[]) => { setHidden((h) => [...h, ...ids]); setPicked((p) => p.filter((x) => !ids.includes(x))); };
  const toggleC = (k: string, on?: boolean) => setOpenC((c) => ((on ?? !c.includes(k)) ? [...c.filter((x) => x !== k), k] : c.filter((x) => x !== k)));
  const toggleP = (k: string) => setOpenP((c) => (c.includes(k) ? c.filter((x) => x !== k) : [...c, k]));
  const LIMIT = 5;
  const rates = changed.map((x) => x.rate ?? 0).filter((r) => r > 0);
  const coarse = rates.length ? 1 / Math.min(...rates) : 0;
  const togglePick = (id: string) => setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id].slice(-6)));
  const stacked = (only?: string[]) => {
    const ids = only ?? (picked.length ? picked : shown.slice(0, 4).map((x) => x.id));
    if (!ids.length) return;
    useApp.getState().commit((w) => {
      const plots: Plot[] = ids.map((id) => ({ id: uid("p"), title: signalName(runs, id), signals: [newPlotSignal(id, w)] }));
      for (const p of plots) colorLines(p, runs, w);
      const tab: Tab = { id: uid("t"), name: t("wcTabName"), rows: plots.length, cols: 1, plots, active: 0, linkX: true };
      w.tabs.push(tab); w.activeTab = tab.id;
      return w;
    });
    // the span between the cursors, and in view from before the earliest change of these signals
    const L = span.b - span.a;
    const from = Math.min(span.a - L, ...ids.map((id) => byId.get(id)?.t ?? span.a));
    actions.showSpan(span.a, span.b);
    const st = useApp.getState(), tb = activeTab(st.ws), pad = Math.max(L / 4, 0.2);
    useApp.setState({ ranges: { ...st.ranges, ...Object.fromEntries(tb.plots.map((p) => [rangeKey(tb, p), [from - pad, span.b + L / 2] as [number, number]])) } });
  };
  const keepCluster = (c: ChangeCluster) => {
    const names = c.ids.slice(0, 6).map((id) => byId.get(id)?.name ?? id);
    record(translate(useApp.getState().lang, "jCluster", { t: (c.t0 - span.a >= 0 ? "+" : "") + (c.t0 - span.a).toFixed(2), n: c.ids.length,
      list: names.join(", ") + (c.ids.length > 6 ? ", …" : "") }), true, "changed");
    useApp.getState().toast({ kind: "info", text: t("wcKept") });
  };
  // ↑ ↓ through the clusters, → opens, ← closes, Enter plots it
  const onListKey = (e: React.KeyboardEvent) => {
    const heads = [...(listRef.current?.querySelectorAll<HTMLButtonElement>(".wc-chead") ?? [])];
    const i = heads.indexOf(document.activeElement as HTMLButtonElement);
    if (i < 0) return;
    const c = shownClusters[i];
    if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); heads[Math.max(0, Math.min(heads.length - 1, i + (e.key === "ArrowDown" ? 1 : -1)))]?.focus(); }
    else if (e.key === "ArrowRight" || e.key === "ArrowLeft") { e.preventDefault(); toggleC(c.first, (e.key === "ArrowRight") !== (lang === "he")); }
    else if (e.key === "Enter") { e.preventDefault(); stacked(c.ids); }
  };
  const runLag = async () => {
    if (picked.length !== 2) return;
    const [a, b] = [...picked].sort((p, q) => (items!.find((x) => x.id === p)?.t ?? 0) - (items!.find((x) => x.id === q)?.t ?? 0));
    const L = span.b - span.a;
    try {
      const res = await api.lag(a, b, span.a - 2 * L, span.b + 2 * L);
      setLag({ ...res, a, b });
      if (res.status === "ok" && !res.weak) record(translate(useApp.getState().lang, "jLag", { a: signalName(runs, a), b: signalName(runs, b), ms: Math.round(res.lag! * 1000), r: res.r!.toFixed(2) }), true, "lag");
    }
    catch (e) { setErr(String((e as Error).message)); }
  };
  const showAligned = () => {
    if (!lag || lag.status !== "ok") return;
    const tb = activeTab(useApp.getState().ws);
    const p = tb.plots[tb.active];
    if (!p) return;
    useApp.getState().commit((w) => {
      const plot = w.tabs.find((x) => x.id === tb.id)?.plots.find((x) => x.id === p.id);
      if (!plot) return w;
      const own = plot.signals.find((s) => s.sig === lag.b);
      if (own) own.tOffset = -lag.lag!;
      else plot.signals.push({ ...newPlotSignal(lag.b, w), tOffset: -lag.lag! });
      if (!plot.signals.some((s) => s.sig === lag.a)) plot.signals.push(newPlotSignal(lag.a, w));
      colorLines(plot, runs, w);
      return w;
    });
  };

  const ROW = (x: FirstChange) => (
                  <div key={x.id} className={`wc-row${picked.includes(x.id) ? " picked" : ""}${x.inRef?.length ? " inref" : ""}`}>
                    <input type="checkbox" checked={picked.includes(x.id)} onChange={() => togglePick(x.id)} aria-label={signalName(runs, x.id)} />
                    <Spark v={x.spark ?? []} up={!!x.up} />
                    <button className="linklike wc-name" dir="ltr" title={`${signalName(runs, x.id)} - ${t("occDifferAdd")}`}
                      onClick={(e) => (e.ctrlKey || e.metaKey ? actions.addSignals([x.id]) : actions.addSignalsToOneNewPlot([x.id]))}>{x.name}</button>
                    <span className={`wc-what ${changeTone(x)}`} data-kind={x.kind} title={x.kind === "slope" && x.slopes ? t("wcSlopes", { a: fmtNum(x.slopes[0], lang, 3), b: fmtNum(x.slopes[1], lang, 3) }) : undefined}>
                      {changeSign(x)} {changeWord(t, x)} {changeSize(t, lang, x)}</span>
                    <span className="wc-rel"><bdi dir="ltr">{(x.rel! >= 0 ? "+" : "") + fmtNum(x.rel!, lang, 3)}</bdi> {t("seconds")}</span>
                    <span className="muted wc-rate"><bdi>{multiRun ? `${fileLabel(runs, x.id.slice(0, x.id.indexOf("/")))} · ` : ""}</bdi>{x.rate ? <bdi dir="ltr">{fmtNum(x.rate, lang, 3)} Hz</bdi> : ""}</span>
                    <Why t={t} x={x} lang={lang} />
                    {compared && compared.shift !== null && cmpRec && <CmpCell t={t} lang={lang} who={targetName(cmpRec)} c={compared.items[x.name]} />}
                    <button className="iconbtn sm wc-hide" aria-label={t("wcHide")} title={t("wcHide")} onClick={() => hide([x.id])}><Icon.X /></button>
                  </div>
                );
  const analysed = rec ? [...rec.members, ...(cmpRec && compared ? cmpRec.members : [])] : [];
  const multiRun = new Set((items ?? []).map((x) => x.id.slice(0, x.id.indexOf("/")))).size > 1;
  const summary = shown.length ? onsetSummary(t, lang, runs, shown, span, changed.length) : null;
  const tally = items ? ([[changed.length, "wcTallyChanged"], [same.length, "wcTallySame"], [unsure.length, "wcTallyUnsure"], [leftOut.length, "wcTallyLeftOut"], [nodata.length, "wcTallyNoData"]] as const)
    .filter(([n]) => n > 0).map(([n, k]) => t(k, { n })).join(" · ") : "";
  return (
    <section className="wc-section">
      <div className="wc-head">
        <h3>{t("wcTitleSpan", { a: momentText(span.a, lang), b: momentText(span.b, lang) })}</h3>
        {/* IV2: on the whole stage the plots and their cursors are hidden - back to them, the answer kept beside */}
        {place === "stage" && <button className="btn outline sm wc-back" title={t("wcBackHint")} onClick={showPlotsBeside}>{t("wcBackToPlots")}</button>}
        <button className="iconbtn wc-close" aria-label={t("close")} onClick={close}><Icon.X /></button>
      </div>
      {/* IV5: the two modes of What changed - this one, and where two runs parted */}
      <WcModes mode="span" />
      <CaseNotice />
      <p className="hint">{t("wcSpan", { a: momentText(span.a, lang), b: momentText(span.b, lang) })}
        {base && base[1] > base[0] ? ` ${t("wcBase", { a: momentText(base[0], lang), b: momentText(base[1], lang) })}` : ""}</p>
      {targets.length > 1 && (
        <TargetSelect className="wc-rec" targets={targets} value={rec?.id ?? ""} label={t("mrwRecording")} event={eventRec}
          onChange={(id) => { setRecId(id); setFollow(false); }} />
      )}
      <select className="wc-scope" value={scope} onChange={(e) => setScope(e.target.value as "file" | "tab" | "all")} aria-label={t("wcScope")}>
        {rec && <option value="file">{t(rec.of ? "mrwScopeFile" : "mrwScopeRec", { n: nRec })}</option>}
        <option value="tab">{t(rec?.of ? "mrwScopeTabFile" : "mrwScopeTab", { n: tabIds.length })}</option>
        <option value="all">{t(rec?.of ? "mrwScopeAllFile" : "mrwScopeAll", { n: nRec + derivedOf.length })}</option>
      </select>
      {scope === "tab" && pinned?.missing.length ? <p className="hint warn wc-gone">{t("csSignalsGone", { list: joined(pinned.missing.map((n) => marked`\u2068${n}\u2069`), ", ") })}</p> : null}
      {rec && targets.some((r) => apart(r, rec)) && (
        <div className="wc-cmp-row">
          <TargetSelect className="wc-cmp" targets={targets.filter((r) => apart(r, rec))} value={cmpRec?.id ?? ""} label={t("mrwCompare")}
            none={t("mrwCompareNone")} word={(n) => t("mrwCompareWith", { rec: n })} onChange={(id) => chooseCmp({ cmp: id })} />
          {cmpRec && (
            <select className="wc-lineup" value={align} aria-label={t("mrwLineUp")} onChange={(e) => chooseCmp({ align: e.target.value as CompareAlign })}>
              <option value="start">{t("mrwAlignStart")}</option>
              {alignedToo && <option value="aligned">{t("mrwAlignAligned")}</option>}
              {states.length > 0 && <option value="state">{t("mrwAlignState")}</option>}
            </select>
          )}
          {cmpRec && align === "state" && (
            <select className="wc-state" value={stateName} aria-label={t("mrwState")} onChange={(e) => chooseCmp({ state: e.target.value })} dir="ltr">
              {states.map((n) => <option key={n} value={n}>{n}</option>)}
            </select>
          )}
        </div>
      )}
      {joinSets.length > 0 && (
        <p className="hint wc-join">{t("mrwJoinHint", { files: joined(joinSets.flatMap((j) => j.ids).map((id) => marked`\u2068${fileLabel(runs, id)}\u2069`), ", ") })}{" "}
          <button className="btn outline sm wc-join-btn" onClick={() => { askJoin(joinSets); setJoinSets([]); setFollow(true); }}>{t("mrwJoin")}</button></p>
      )}
      {items && rec && (
        <p className="hint wc-header" data-rec={rec.id} data-cmp={cmpRec?.id ?? ""}>
          {t(items.length === 1 ? "mrwHeaderOne" : "mrwHeader", { n: items.length, rec: marked`\u2068${targetShort(rec)}\u2069` })}
          {cmpRec && compared && ` · ${t("mrwHeaderCmp", { rec: marked`\u2068${targetShort(cmpRec)}\u2069`, how: compared.align === "state"
            ? t("mrwHowState", { state: compared.state?.text ?? compared.state?.name ?? stateName })
            : t(compared.align === "aligned" ? "mrwAlignAligned" : "mrwAlignStart") })}`}
          {/* IV2: exactly which files are read - a joined recording's every file, or the one file chosen */}
          <span className="wc-files" data-files={analysed.join("|")}>{` · ${t("mrwFiles", { files: joined(analysed.map((id) => marked`\u2068${fileLabel(runs, id)}\u2069`), ", ") })}`}</span>
        </p>
      )}
      {/* the sceptical pass: a file with none of these signals (a joined recording's other part) - its column said
          nothing at all; say why */}
      {cmpRec && compared && compared.shift !== null && items && items.length > 0 && !items.some((x) => compared.items[x.name]?.status && compared.items[x.name].status !== "missing") && (
        <p className="hint wc-cmp-none wc-cmp-noshared">{t("mrwCmpNoShared", { rec: marked`\u2068${targetShort(cmpRec)}\u2069` })}</p>
      )}
      {cmpRec && compared && compared.shift === null && (
        <p className="hint wc-cmp-none">{t(compared.why === "nostate" ? "mrwNoState" : "mrwNoStart", { rec: marked`\u2068${targetShort(cmpRec)}\u2069`, state: stateName })}</p>
      )}
      {err && <p className="hint err">{err}</p>}
      {!items && !err && <p className="hint">{t("loading")}</p>}
      {items && (
        <>
          {/* review (2026-11-13): the how-to-read notes folded under one line that keeps the caveat in sight */}
          {/* D5: the verdict first, as one tinted card; the caveat stays in it, the how-to-read folded */}
          <div className={`card wc-verdict${summary ? " warn" : ""}`}>
            {summary && <p className="card-title wc-sum">{summary}</p>}
            {tally && !noRoom && <p className="card-meta wc-tally" data-total={items.length} data-changed={changed.length} data-same={same.length}
              data-left={leftOut.length} data-nodata={nodata.length} data-unsure={unsure.length}>{t(items.length === 1 ? "wcTallyOne" : "wcTally", { n: items.length, list: tally })}</p>}
            <details className="wc-how">
              <summary>{t("wcHowRead")}</summary>
              <p className="wc-warn">{t(order === "likely" ? "wcNotCauseLikely" : "wcNotCause")}{coarse > 0.02 ? ` ${t("wcResolution", { ms: fmtNum(coarse * 1000, lang, 3) })}` : ""}</p>
              {cmpRec && <p className="hint wc-cmp-hint">{t("mrwCmpHint", { rec: marked`\u2068${targetShort(cmpRec)}\u2069` })}</p>}
            </details>
          </div>
          {noRoom ? <p className="hint wc-noroom">{t("wcNoRoom")}</p> : !changed.length && <p className="hint">{t("wcNone")}</p>}
          {changed.length > 0 && (
            <div className="wc-tools">
              <input className="wc-filter" type="search" value={filter} placeholder={t("wcFilter")} aria-label={t("wcFilter")}
                onChange={(e) => setFilter(e.target.value)} onKeyDown={(e) => { if (e.key === "Escape" && filter) { e.stopPropagation(); setFilter(""); } }} />
              <span className="muted wc-count">{t("wcShown", { n: shown.length, m: changed.length })}</span>
              <select className="wc-order" aria-label={t("wcOrder")} value={order} onChange={(e) => setOrder(e.target.value as "likely" | "time")}>
                <option value="likely">{t("wcOrderLikely")}</option><option value="time">{t("wcOrderTime")}</option>
              </select>
            </div>
          )}
          {hidden.length > 0 && <button className="linklike wc-unhide" onClick={() => setHidden([])}>{t("wcHidden", { n: hidden.length })}</button>}
          {shown.length > 0 && <Onsets t={t} lang={lang} xs={shown} base={base} span={span} order={order}
            onRow={(id) => { const c = shownClusters.find((x) => x.ids.includes(id)); if (c) { toggleC(c.first, true);
              window.setTimeout(() => listRef.current?.querySelector<HTMLElement>(`[data-first="${CSS.escape(c.first)}"] .wc-chead`)?.focus(), 0); } }} />}
          {chain && chain.edges.length > 0 && <Chain t={t} lang={lang} chain={chain} byId={byId} span={span}
            onNode={(c) => { toggleC(c, true); window.setTimeout(() => listRef.current?.querySelector<HTMLElement>(`[data-first="${CSS.escape(c)}"] .wc-chead`)?.focus(), 0); }} />}
          <ol className="wc-list wc-clusters" ref={listRef} onKeyDown={onListKey}>
            {shownClusters.map((c) => {
              const k = c.first, open = openC.includes(k);
              const xs = c.ids.map((id) => byId.get(id)!);
              const rel = (v: number) => (v - span.a >= 0 ? "+" : "") + fmtNum(v - span.a, lang, 3);
              // the event's own signal alone in its cluster: named, not "…"
              const top = (xs.some((x) => !x.isEvent) ? xs.filter((x) => !x.isEvent) : xs).slice(0, 3).map((x) => x.name);
              // Q133: names grouped by their message / prefix (ATT.Roll, ATT.Pitch...) when two or more share it
              const pre = (x: FirstChange) => (x.name.includes(".") ? x.name.slice(0, x.name.indexOf(".")) : "");
              const counts = new Map<string, number>();
              for (const x of xs) counts.set(pre(x), (counts.get(pre(x)) ?? 0) + 1);
              const parts: (FirstChange | { prefix: string; members: FirstChange[] })[] = [];
              for (const x of xs) {
                const p = pre(x);
                if (!p || counts.get(p)! < 2) { parts.push(x); continue; }
                const g = parts.find((q): q is { prefix: string; members: FirstChange[] } => "prefix" in q && q.prefix === p);
                if (g) g.members.push(x); else parts.push({ prefix: p, members: [x] });
              }
              const rows = opened.includes(k) ? parts : parts.slice(0, LIMIT);
              return (
              <li key={k} className={`wc-cluster${open ? " open" : ""}${k === "skipped" ? " skipped" : ""}`} data-n={xs.length} data-first={k}>
                <div className="wc-ghead">
                  <button className="linklike wc-chead fold" aria-expanded={open} onClick={() => toggleC(k)}
                    title={c.t1 > c.t0 ? t("wcClusterSpan", { a: rel(c.t0), b: rel(c.t1) }) : undefined}>
                    <bdi dir="ltr">{rel(c.t0)}</bdi> {t("seconds")} · {k === "skipped" ? t("wcLeftOutGroup", { n: xs.length }) : t(xs.length === 1 ? "wcClusterOne" : "wcClusterN", { n: xs.length })}
                    {k !== "skipped" && <>{" "}<span className="wc-ctop" dir="ltr">{top.join(", ")}{xs.length > top.length ? " …" : ""}</span></>}
                  </button>
                  {k !== "skipped" && <span className="wc-score" title={t("wcScoreHint")}>{Math.round(c.best * 100)}</span>}
                  <button className="iconbtn sm wc-ghide" aria-label={t("wcHideGroup")} title={t("wcHideGroup")} onClick={() => hide(c.ids)}><Icon.X /></button>
                </div>
                {open && <>
                  <ClusterPlot xs={xs} base={base} span={span} lang={lang} t={t} />
                  <div className="wc-cactions">
                    <button className="btn outline sm wc-open-tab" onClick={() => stacked(c.ids)}>{t("wcOpenTab")}</button>
                    <button className="btn outline sm wc-keep" onClick={() => keepCluster(c)}>{t("wcKeep")}</button>
                  </div>
                  {rows.map((part) => "prefix" in part ? (
                    <div key={part.prefix} className="wc-prefix">
                      <button className="linklike wc-ptoggle fold" aria-expanded={openP.includes(`${k}|${part.prefix}`)} onClick={() => toggleP(`${k}|${part.prefix}`)}>
                        <bdi dir="ltr">{part.prefix}.*</bdi> · {t(part.members.length === 1 ? "wcClusterOne" : "wcClusterN", { n: part.members.length })}
                        <span className="wc-score">{Math.round(Math.max(...part.members.map((m) => m.score ?? 0)) * 100)}</span>
                      </button>
                      {openP.includes(`${k}|${part.prefix}`) && part.members.map(ROW)}
                    </div>
                  ) : ROW(part))}
                  {rows.length < parts.length && (
                    <button className="linklike wc-more" onClick={() => setOpened((o) => [...o, k])}>{t("wcMore", { n: parts.length - rows.length })}</button>
                  )}
                </>}
              </li>
              );
            })}
          </ol>
          {nSkipped > 0 && (
            <button className="linklike wc-skipped" aria-expanded={showSkipped} onClick={() => setShowSkipped(!showSkipped)}>
              {showSkipped ? t("wcSkippedHide") : t("wcSkippedShow", { n: nSkipped, kinds: Object.entries(skipped).map(([kk, n]) => `${t(`wcSkip_${kk}` as "wcSkip_constant")} ${n}`).join(", ") })}
            </button>
          )}
          {showSkipped && <ul className="wc-skiplist">{leftOut.map((x) => (
            <li key={x.id}><button className="linklike wc-name" dir="ltr" onClick={() => actions.addSignalsToOneNewPlot([x.id])}>{x.name}</button>
              <span className="muted"> · {t(`wcSkip_${x.skip}` as "wcSkip_constant")}</span></li>))}</ul>}
          {changed.length > 0 && !shown.length && <p className="hint">{t("wcNoMatch")}</p>}
          {same.length > 0 && (
            <button className="linklike wc-same fold" aria-expanded={showSame} onClick={() => setShowSame(!showSame)}>{t("wcSame", { n: same.length })}</button>
          )}
          {showSame && <p className="hint">{same.map((x) => signalName(runs, x.id)).join(", ")}</p>}
          {nodata.length > 0 && !noRoom && <p className="hint">{t("wcNoData", { names: nodata.map((x) => signalName(runs, x.id)).join(", ") })}</p>}
          <div className="occ-actions">
            <button className="btn primary sm wc-stack" disabled={!shown.length} onClick={() => stacked()}>
              {picked.length ? t("wcStackPicked", { n: picked.length }) : t("wcStackTop")}</button>
            <button className="btn outline sm wc-lag" disabled={picked.length !== 2} onClick={runLag}>{t("wcLag")}</button>
            {/* IV7b: the answer is a case - into the report as it is now, or computed again each time (cases.ts) */}
            <button className="btn outline sm wc-report caret" disabled={!caseOpen} onClick={(e) => { if (caseOpen) openMenu(e, reportItems(caseOpen)); }}>{t("rdAddResult")}</button>
          </div>
          {lag && <LagBox r={lag} names={[signalName(runs, lag.a), signalName(runs, lag.b)]} onAlign={showAligned} />}
        </>
      )}
    </section>
  );
}

/** its colour: a level that rose or fell; the other kinds have no up */
const changeTone = (x: FirstChange) => (x.kind === "scatter" || x.kind === "frozen" ? "other" : x.up ? "up" : "down");

/** MR7: the compared recording's answer for one row - its own column (↑ 18× · +0.2 s / no change / not there). */
function CmpCell({ t, lang, who, c }: { t: ReturnType<typeof useT>; lang: Lang; who: string; c: ComparedChange | undefined }) {
  const st = c?.status ?? "missing";
  return (
    // (no dir="ltr" on the cell: in Hebrew it put "no change" before the name)
    <span className={`wc-cmpcol ${st === "changed" ? "changed" : "same"}`} data-status={st}>
      <bdi>{who}</bdi>: {st === "changed" && c
        ? <><span>{changeSign(c)} {changeWord(t, c)} {changeSize(t, lang, c)}</span> · <bdi dir="ltr">{(c.rel! >= 0 ? "+" : "") + fmtNum(c.rel!, lang, 3)}</bdi> {t("seconds")}</>
        : st === "same" ? t("wcOtherSame") : st === "unsure" ? t("nzUnknown") : st === "nodata" ? t("mrwNoData") : t("mrwMissing")}
    </span>
  );
}

/** Owner (2026-11-13): the answer at a glance, before any list - a sentence, then one row per signal (the most
 *  telling first, at most ONSET_ROWS): a dot where it left its usual range, a bar to the end of the span (red:
 *  it rose, blue: it fell), fainter when it is less likely to matter; the span shaded, 0 = its start. A click
 *  on a row opens its group in the list below. */
const ONSET_ROWS = 18;
/** The signals with an onset time and how to name them: two files open, the same name comes twice - each
 *  row says its file (its tag, as on the legend). */
function onsetLabels(runs: RunInfo[], xs: FirstChange[]) {
  // (the event's own signal is what the others are measured against - unless it alone changed: then it is the answer)
  const all = xs.filter((x) => x.t !== undefined), others = all.filter((x) => !x.isEvent), timed = others.length ? others : all;
  const ridOf = (x: FirstChange) => x.id.slice(0, x.id.indexOf("/"));
  const multi = new Set(timed.map(ridOf)).size > 1;
  const label = (x: FirstChange) => {
    if (!multi) return x.name;
    const r = runs.find((y) => y.id === ridOf(x));
    return `${r?.tag || fileLabel(runs, ridOf(x))} · ${x.name}`;
  };
  return { timed, label };
}

/** D5: the answer in one sentence - the verdict card's title (the first change, the most likely one). */
function onsetSummary(t: ReturnType<typeof useT>, lang: Lang, runs: RunInfo[], xs: FirstChange[], span: { a: number }, n: number) {
  const { timed, label } = onsetLabels(runs, xs);
  if (!timed.length) return null;
  const first = [...timed].sort((a, b) => a.t! - b.t!)[0];
  const likely = [...timed].sort((a, b) => (b.score ?? 0) - (a.score ?? 0))[0];
  const at = (first.t! - span.a >= 0 ? "+" : "") + fmtNum(first.t! - span.a, lang, 3);
  // n: every signal that changed (the event's own too), as the tally and the filter count them (review C5); the time
  // both on the plots' clock and from the span's start
  return t(n === 1 ? "wcSummaryOne" : "wcSummary", { n, first: label(first), abs: momentText(first.t!, lang), at, likely: label(likely) });
}

function Onsets({ t, lang, xs, span, order, onRow }: { t: ReturnType<typeof useT>; lang: Lang; xs: FirstChange[];
  base: [number, number] | null; span: { a: number; b: number }; order: "likely" | "time"; onRow: (id: string) => void }) {
  const runs = useApp((st) => st.runs);
  const { timed, label } = onsetLabels(runs, xs);
  const top = (order === "likely" ? [...timed].sort((a, b) => (b.score ?? 0) - (a.score ?? 0)) : timed).slice(0, ONSET_ROWS)
    .sort((a, b) => (a.t! - b.t!));
  if (!top.length) return null;
  // the time axis spans where the changes are (and the span's start), not the quiet baseline before them
  const lo0 = Math.min(span.a, ...top.map((x) => x.t!)), hi = span.b;
  const lo = lo0 - (hi - lo0) * 0.04;
  const pct = (v: number) => `${(100 * (v - lo)) / (hi - lo || 1)}%`;
  const rel = (v: number) => (v - span.a >= 0 ? "+" : "") + fmtNum(v - span.a, lang, 3);
  return (
    <figure className="wc-onsets" aria-label={t("wcOnsets")} data-rows={top.length}>
      <figcaption className="wc-ohead eyebrow">{t("wcOnsets")}</figcaption>
      <ol className="wc-orows">
        {top.map((x) => {
          const a = 0.35 + 0.65 * Math.max(0, Math.min(1, x.score ?? 0.5));
          return (
            <li key={x.id}>
              <button className="wc-orow" onClick={() => onRow(x.id)}
                title={`${label(x)} · ${rel(x.t!)} s · ${changeWord(t, x)}${x.score !== undefined ? ` · ${Math.round(x.score * 100)}` : ""}`}>
                <bdi className="wc-oname" dir="ltr">{label(x)}</bdi>
                <span className="wc-otrack">
                  <i className="wc-ospan" style={{ insetInlineStart: pct(span.a), width: `calc(100% - ${pct(span.a)})` }} />
                  <i className={`wc-obar ${changeTone(x)}`} style={{ insetInlineStart: pct(x.t!), width: `calc(100% - ${pct(x.t!)})`, opacity: a }} />
                  <i className={`wc-odot ${changeTone(x)}`} style={{ insetInlineStart: pct(x.t!), opacity: a }} />
                </span>
                <span className="wc-ot num">{rel(x.t!)}</span>
              </button>
            </li>
          );
        })}
      </ol>
      {/* the rows' own three columns: its times stand under the bars in Hebrew too */}
      <div className="wc-orow wc-oaxis"><span /><span className="wc-otrack num"><span style={{ left: pct(span.a) }}>0</span><span style={{ left: "100%" }}>{rel(hi)} s</span></span><span /></div>
      {timed.length > top.length && <p className="hint">{t("wcOnsetsMore", { n: top.length, m: timed.length })}</p>}
      {/* round 2: the headline counts the event's own signal too - say why it has no bar here */}
      {xs.some((x) => x.isEvent) && <p className="hint wc-onsets-event">{t("wcOnsetsEvent", { name: xs.filter((x) => x.isEvent).map((x) => x.name).join(", ") })}</p>}
    </figure>
  );
}

/** Q131: the score and, on hover, its parts - no black box. */
function Why({ t, x, lang }: { t: ReturnType<typeof useT>; x: FirstChange; lang: Lang }) {
  if (x.score === undefined || !x.parts) return null;
  const lines = Object.entries(x.parts).map(([k, v]) => `${t(`wcPart_${k}` as "wcPart_strength")}: ${Math.round(v * 100)}`);
  if (x.inRef?.length) lines.push(t("wcInRef"));
  if (x.leadsEvent !== undefined) lines.push(t("wcLeadsEvent", { ms: fmtNum(x.leadsEvent * 1000, lang, 3) }));
  if (x.isEvent) lines.push(t("wcIsEvent"));
  return <span className={`wc-why${x.inRef?.length ? " inref" : ""}`} title={lines.join("\n")} aria-label={lines.join("; ")}>
    {x.isEvent ? "◆" : x.inRef?.length ? "≈" : ""}{Math.round(x.score * 100)}</span>;
}

/** Q134: the chain - the clusters' best members in time order, an arrow where one clearly leads the
 *  next (lag, match); a click opens that member's cluster. Leads, never causes. */
function Chain({ t, lang, chain, byId, span, onNode }: { t: ReturnType<typeof useT>; lang: Lang; chain: ChangeChain;
  byId: Map<string, FirstChange>; span: { a: number; b: number }; onNode: (cluster: string) => void }) {
  const n = chain.nodes.length;
  const W = 300, H = 60 + 14 * Math.min(chain.edges.length, 6), R = 5;
  const X = (i: number) => 14 + (i / Math.max(1, n - 1)) * (W - 28);
  const at = new Map(chain.nodes.map((x, i) => [x.id, i]));
  const name = (id: string) => byId.get(id)?.name ?? id.slice(id.indexOf("/") + 1);
  return (
    <figure className="wc-chain" aria-label={t("wcChain")}>
      <figcaption className="hint">{t("wcChainHint")}</figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t("wcChain")}>
        <defs><marker id="wcArrow" viewBox="0 0 6 6" refX="5" refY="3" markerWidth="6" markerHeight="6" orient="auto"><path d="M0,0 L6,3 L0,6 z" className="wc-chain-head" /></marker></defs>
        {chain.edges.map((e, k) => {
          const x1 = X(at.get(e.a)!), x2 = X(at.get(e.b)!), y = H - 30, h = 8 + 10 * (k % 4);
          return <path key={k} d={`M${x1},${y - R} C${x1},${y - R - h} ${x2},${y - R - h} ${x2 - 1},${y - R}`} className="wc-chain-edge" markerEnd="url(#wcArrow)" fill="none" />;
        })}
        {chain.nodes.map((x, i) => (
          <g key={x.id} className="wc-chain-node" role="button" tabIndex={0} onClick={() => x.cluster && onNode(x.cluster)}
            onKeyDown={(e) => { if (e.key === "Enter" && x.cluster) onNode(x.cluster); }}>
            <circle cx={X(i)} cy={H - 30} r={R} className={byId.get(x.id)?.isEvent ? "event" : ""} />
            {/* each dot named (it was dots and arrows only); every other name lower, so neighbours do not collide */}
            <text x={X(i)} y={H - 30 + R + 10 + (i % 2) * 11} textAnchor="middle" fontSize={9} className="wc-chain-label">{name(x.id).length > 12 ? name(x.id).slice(0, 11) + "…" : name(x.id)}</text>
            <title>{`${name(x.id)} · ${(x.t - span.a >= 0 ? "+" : "") + fmtNum(x.t - span.a, lang, 3)} s`}</title>
          </g>
        ))}
      </svg>
      <ul className="wc-chain-list">
        {chain.edges.slice(0, 6).map((e, k) => (
          <li key={k}>{t("wcChainEdge", { a: `\u2068${name(e.a)}\u2069`, b: `\u2068${name(e.b)}\u2069`, s: fmtNum(e.lag, lang, 3), r: fmtNum(e.r, lang, 2) })}</li>
        ))}
      </ul>
    </figure>
  );
}

const LINE_COLORS = TRACE_COLORS;                  // 26.U2: the one colour-blind-safe palette

/** Q132: a cluster's signals on one axis - each as (value - its usual level) / its usual noise - from
 *  the baseline to the end of the span; the span shaded, a tick at each one's change; the pointer
 *  shows the names and real values at that moment. */
function ClusterPlot({ xs, base, span, lang, t }: { xs: FirstChange[]; base: [number, number] | null; span: { a: number; b: number };
  lang: Lang; t: ReturnType<typeof useT> }) {
  const [hover, setHover] = useState<number | null>(null);
  const lo = base ? base[0] : span.a, hi = span.b;
  const n = Math.max(...xs.map((x) => x.spark?.length ?? 0), 2);
  const norm = xs.map((x) => (x.spark ?? []).map((v) => (v === null || !Number.isFinite(v) ? null
    : Math.max(-50, Math.min(50, (v - (x.level ?? 0)) / (x.noise || 1))))));
  const all = norm.flat().filter((v): v is number => v !== null);
  const ymin = Math.min(-5, ...all), ymax = Math.max(5, ...all);
  const W = 300, H = 120, P = 4;
  const X = (i: number) => P + (i / (n - 1)) * (W - 2 * P);
  const T = (tt: number) => P + ((tt - lo) / (hi - lo || 1)) * (W - 2 * P);
  const Y = (v: number) => H - P - ((v - ymin) / (ymax - ymin || 1)) * (H - 2 * P);
  const at = hover === null ? null : lo + (hover / (n - 1)) * (hi - lo);
  return (
    <figure className="wc-cplot">
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={t("wcPlotOf", { n: xs.length })} data-lines={xs.length}
        onMouseMove={(e) => { const r = (e.currentTarget as SVGSVGElement).getBoundingClientRect(); setHover(Math.round(((e.clientX - r.left) / r.width * W - P) / (W - 2 * P) * (n - 1))); }}
        onMouseLeave={() => setHover(null)}>
        <rect x={T(span.a)} y={0} width={Math.max(1, T(span.b) - T(span.a))} height={H} className="wc-cspan" />
        <line x1={P} x2={W - P} y1={Y(0)} y2={Y(0)} className="wc-czero" />
        {norm.map((v, i) => (
          <polyline key={xs[i].id} className="wc-cline" fill="none" stroke={LINE_COLORS[i % LINE_COLORS.length]} strokeWidth={1.3}
            points={v.map((y, j) => (y === null ? "" : `${X(j)},${Y(y)}`)).filter(Boolean).join(" ")}><title>{xs[i].name}</title></polyline>
        ))}
        {xs.map((x, i) => x.t !== undefined && <line key={`t${x.id}`} x1={T(x.t)} x2={T(x.t)} y1={H - P - 8} y2={H - P} stroke={LINE_COLORS[i % LINE_COLORS.length]} strokeWidth={2} />)}
        {hover !== null && hover >= 0 && hover < n && <line x1={X(hover)} x2={X(hover)} y1={0} y2={H} className="wc-chover" />}
      </svg>
      <figcaption className="hint">{at === null ? t("wcPlotHint")
        : <><bdi dir="ltr">{fmtNum(at - span.a, lang, 3)}</bdi> {t("seconds")}: {xs.slice(0, 8).map((x, i) => {
          const v = x.spark?.[hover!];
          return <span key={x.id} style={{ color: LINE_COLORS[i % LINE_COLORS.length] }}> <bdi dir="ltr">{x.name} {v === null || v === undefined ? "–" : fmtNum(v, lang, 4)}</bdi></span>;
        })}</>}</figcaption>
    </figure>
  );
}

function Spark({ v: all, up }: { v: (number | null)[]; up: boolean }) {
  // a small picture, every rise and fall kept (CLAUDE.md: no point left out of a picture)
  const v = all.length > 40 ? pathThin([all.map((x) => x ?? NaN)], all.length, 40).map((i) => all[i]) : all;
  const ok = v.filter((x): x is number => x !== null);
  if (ok.length < 2) return <svg className="wc-spark" width={56} height={16} aria-hidden="true" />;
  const lo = Math.min(...ok), hi = Math.max(...ok), sp = hi - lo || 1;
  const pts = v.map((x, i) => (x === null ? null : `${(i / (v.length - 1)) * 56},${15 - ((x - lo) / sp) * 14}`)).filter(Boolean).join(" ");
  return <svg className="wc-spark" width={56} height={16} aria-hidden="true"><polyline points={pts} fill="none" stroke={up ? "var(--danger)" : "var(--focus)"} strokeWidth={1.2} /></svg>;
}

/** The lag between two signals, said as a sentence - or why there is no one number. */
function LagBox({ r, names, onAlign }: { r: LagResult; names: [string, string]; onAlign: () => void }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  if (r.status !== "ok") return <p className="hint wc-lag-out">{t("wcLagNone")}</p>;
  const ms = fmtNum(Math.abs(r.lag!) * 1000, lang, 3);
  const text = r.weak ? t("wcLagWeak", { a: names[0], b: names[1], r: fmtNum(r.r!, lang, 2) })
    : r.lag! >= 0 ? t("wcLagFollows", { a: names[0], b: names[1], ms, r: fmtNum(r.r!, lang, 2) })
      : t("wcLagLeads", { a: names[0], b: names[1], ms, r: fmtNum(r.r!, lang, 2) });
  const c = r.curve!;
  const w = 220, h = 40, lo = c.lags[0], hi = c.lags[c.lags.length - 1] || 1;
  const pts = c.lags.map((L, i) => `${((L - lo) / (hi - lo || 1)) * w},${h / 2 - c.r[i] * (h / 2 - 2)}`).join(" ");
  return (
    <div className="wc-lag-out">
      <p>{text}{!r.weak && r.r! < 0 ? ` ${t("wcLagInverse")}` : ""}{r.ambiguous ? ` ${t("wcLagAmbiguous")}` : ""}
        {r.resolution ? ` ${t("wcLagRes", { ms: fmtNum(r.resolution * 1000, lang, 3) })}` : ""}</p>
      <svg width={w} height={h} className="wc-lag-curve" aria-hidden="true">
        <line x1={0} x2={w} y1={h / 2} y2={h / 2} stroke="var(--line)" />
        <line x1={((0 - lo) / (hi - lo || 1)) * w} x2={((0 - lo) / (hi - lo || 1)) * w} y1={0} y2={h} stroke="var(--line)" />
        <polyline points={pts} fill="none" stroke="var(--amber)" strokeWidth={1.5} />
      </svg>
      {!r.weak && <button className="btn outline sm wc-align" onClick={onAlign}>{t("wcShowAligned")}</button>}
    </div>
  );
}
