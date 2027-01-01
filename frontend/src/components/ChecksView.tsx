/* D7: one *Checks* view for any file (plan §3.6) - the user's limits, the file's data quality and, for a
   log, its health check, as tinted cards under one verdict - plus F1 *The file* (its structure) and F3 the
   run's parameters for files that are not flight logs. Shown in the Log panel's place. */
import { useEffect, useMemo, useState } from "react";
import { momentText } from "../moment";
import { api, type ChecksFile, type FileStructure, type HealthReport, type LimitResult, type ParamDiff, type RunOverview, type RunParam, type Standouts } from "../api";
import { actions, activeTab as tabInFront, useApp, type Tab } from "../store";
import { fmtNum, useT, type Lang, type TFn } from "../i18n";
import { Icon } from "../icons";
import { runLabels } from "../names";
import { isolateUnits } from "../bidi";
import { judgeFile, openAnswer, shownAnswer } from "../answer";
import { beforeAfter } from "../beforeAfter";
import { causeNames, gapsSaid, goToFinding, qualityCauses, type Cause, type FlagEvent } from "../quality";
import { dataNotes, holeOf, quietEvents, useStandouts } from "../standouts";
import HealthRow from "./HealthRow";
import { ChecksBeside } from "./ChecksBeside";
import { ChecksNames } from "./ChecksNames";
import { ChecksThresholds } from "./ChecksThresholds";
import { ChecksHistory } from "./ChecksHistory";
import { flushPrefs } from "../prefs";

const fmtTime = (t: number, lang: "en" | "he") => momentText(t, lang, Math.abs(t) >= 1000 ? 7 : 5);
const fmtVal = (v: number | string, lang: "en" | "he") => (typeof v === "number" ? fmtNum(v, lang, 7) : v);
const QUALITY_CARDS = 8;

type LimitItem = { id: string; lo: number | null; hi: number | null; scale: number; offset: number; tOffset: number };

/** The limits set on this run's signals in any tab (one entry per signal: the first plot that sets them). */
function useLimitItems(runId: string): LimitItem[] {
  const tabs = useApp((s) => s.ws.tabs);
  return useMemo(() => {
    const seen = new Map<string, LimitItem>();
    for (const tab of tabs) for (const p of tab.plots) for (const s of p.signals) {
      if (!s.sig.startsWith(`${runId}/`) || !s.limits || (s.limits.lo == null && s.limits.hi == null) || seen.has(s.sig)) continue;
      seen.set(s.sig, { id: s.sig, lo: s.limits.lo ?? null, hi: s.limits.hi ?? null, scale: s.scale, offset: s.offset, tOffset: s.tOffset ?? 0 });
    }
    return [...seen.values()];
  }, [tabs, runId]);
}

/** A signal of this run plotted on the active tab - what the Inspector can be opened on (R48-G4). */
function firstPlotted(tabs: Tab[], activeTab: string, runId: string) {
  for (const p of tabs.find((x) => x.id === activeTab)?.plots ?? []) for (const ps of p.signals) if (ps.sig.startsWith(`${runId}/`)) return { plotId: p.id, sig: ps.sig };
  return null;
}

/** RV2: the checks file kept with the recording (`<name>.checks.json` or the folder's `checks.json`), run on it -
 *  the window's verdict is CI's. null while asked; {file: null} when there is none. */
export function useChecksFile(runId: string | undefined, key: unknown): ChecksFile | null {
  const [res, setRes] = useState<ChecksFile | null>(null);
  const lang = useApp((s) => s.lang);                   // FI 13: a requirement's name in the app's language, when the file has it
  useEffect(() => {
    if (!runId) { setRes({ file: null, results: [] }); return; }
    let gone = false;
    setRes(null);
    judgeFile(runId, lang).then((r) => { if (!gone) setRes(r); }).catch(() => { if (!gone) setRes({ file: null, results: [] }); });
    return () => { gone = true; };
  }, [runId, key, lang]);
  return res;
}
/** How many checks of a checks file failed / passed / could not be evaluated (an error or a skip: TM8 "not evaluated"). */
export const checksFileCounts = (cf: ChecksFile | null) => ({
  bad: cf?.results.filter((r) => r.status === "fail").length ?? 0, ok: cf?.results.filter((r) => r.status === "pass").length ?? 0,
  ne: cf?.results.filter((r) => r.status === "error" || r.status === "skipped").length ?? 0 });

/** An automatic flag (svcore/overview.py: stuck, saturated, gap, spike) in words - the strip's tooltip and the
 *  Checks list say it the same way. */
export const flagText = (t: TFn, lang: Lang, f: RunOverview["flags"][0]) => t((f.kind === "stuck" && f.period ? "ovFlag_repeats"
  : f.kind === "stuck" && f.end ? "ovFlag_froze" : `ovFlag_${f.kind}`) as "ovFlag_stuck", {
  signal: f.signal, a: fmtTime(f.a, lang), b: fmtTime(f.b, lang), s: fmtNum(f.b - f.a, lang, 3), v: f.value !== undefined ? fmtNum(f.value, lang, 5) : "" });

/** The Checks tab: a verdict, then Limits · Data quality · Health check (logs only). */
export function Checks({ runId, isLog, runKey }: { runId: string; isLog: boolean; runKey: string }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const q = useApp((s) => s.quality[runId]);
  const items = useLimitItems(runId);
  const tabs = useApp((s) => s.ws.tabs), activeTab = useApp((s) => s.ws.activeTab);
  const plotted = useMemo(() => firstPlotted(tabs, activeTab, runId), [tabs, activeTab, runId]);
  const [lim, setLim] = useState<Record<string, LimitResult> | null>(null);
  // CC12: every file has an automatic research (the "any data" profile); a log adds its health check
  const [health, setHealth] = useState<HealthReport | null | "none">(null);
  const [healthFailed, setHealthFailed] = useState(false);
  const [healthTry, setHealthTry] = useState(0);
  // review 2026-11-25 (C1): the automatic flags the strip shows (Motor3 flat at its limit) are findings too - a
  // verdict that left them out read "no problems" above a saturated motor
  const [flags, setFlags] = useState<RunOverview["flags"] | null>(null);
  const [allNotes, setNotes] = useState<NonNullable<RunOverview["notes"]>>([]);
  // 1.50: the findings are judged by the thresholds in force - asked again when the Settings' thresholds change or
  // the recording's thresholds file is kept / removed
  const auto = useApp((s) => s.autoEvents);
  const [thrKey, setThrKey] = useState(0);
  const marks = useApp((s) => s.findingMarks[runId]?.length ?? 0), marksOn = useApp((s) => s.findingMarksOn);

  useEffect(() => {
    if (q) return;
    api.runQuality(runId).then((r) => useApp.setState((s) => ({ quality: { ...s.quality, [runId]: r } }))).catch(() => {});
  }, [runId, q]);
  useEffect(() => {
    let gone = false;
    if (!items.length) { setLim({}); return; }
    api.limits(items, null, null).then((r) => { if (!gone) setLim(r.results); }).catch(() => { if (!gone) setLim({}); });
    return () => { gone = true; };
  }, [items, runKey]);
  useEffect(() => {
    let gone = false;
    // OR-S3: a check that did not run is not "nothing to check" - it is said, in amber, with Try again
    void flushPrefs().then(() => api.runHealth(runId)).then((r) => { if (!gone) { setHealth(r ?? "none"); setHealthFailed(false); } })
      .catch(() => { if (!gone) { setHealth("none"); setHealthFailed(true); } });
    return () => { gone = true; };
  }, [runId, runKey, auto, thrKey, healthTry]);

  useEffect(() => {
    let gone = false;
    setFlags(null);
    api.overview(runId).then((r) => { if (!gone) { setFlags(r.flags); setNotes(r.notes ?? []); } }).catch(() => { if (!gone) setFlags([]); });
    return () => { gone = true; };
  }, [runId, runKey]);

  const cfile = useChecksFile(runId, `${runKey}|${thrKey}`);
  const cf = checksFileCounts(cfile);
  // (a name with no Hebrew in it is held whole by translate(): cut at its values it reads backwards in a Hebrew line)
  const held = (line: string, name: string) => (/[\u0590-\u05ff]/.test(name) ? isolateUnits(line) : line);
  // the picture in front: its card says its name alone - the number is on the plot
  const inFront = useApp((s) => { const p = tabInFront(s.ws)?.plots.find((x) => x.answer); return p ? shownAnswer(p, s.checksOf)?.page.checks.join(",") ?? "" : ""; }).split(",");
  const fileName = (p: string) => p.slice(Math.max(p.lastIndexOf("/"), p.lastIndexOf("\\")) + 1);
  const name = (id: string) => id.slice(id.indexOf("/") + 1);
  const range = (it: LimitItem) => `${it.lo ?? "−∞"} … ${it.hi ?? "∞"}`;
  // CC7: a failed limit in plain words - "above 85", "below 2", "outside 2 … 85" - not "outside −∞ … 85"
  const limitBad = (n: string, lo: number | null, hi: number | null, k: number, first: number | null) => {
    const at = first === null ? "–" : fmtTime(first, lang);
    return lo == null ? t("chkLimitBadHi", { name: n, hi: fmtVal(hi!, lang), n: k, t: at })
      : hi == null ? t("chkLimitBadLo", { name: n, lo: fmtVal(lo, lang), n: k, t: at })
      : t("chkLimitBad", { name: n, range: `${fmtVal(lo, lang)} … ${fmtVal(hi, lang)}`, n: k, t: at });
  };
  const limRows = items.map((it) => ({ it, r: lim?.[it.id] })).filter((x) => x.r);
  const badLim = limRows.filter((x) => !x.r!.pass).length;
  // US-1: one card per cause (a hole in the rows is one finding, whatever the number of columns), and the gap flag
  // of the same hole is that finding too
  const tOff = useApp((s) => s.runs.find((r) => r.id === runId)?.timeOffset ?? 0);
  const qIssues = useMemo(() => qualityCauses(q, lang), [q, lang]);
  const said = useMemo(() => gapsSaid(qIssues, flags, tOff), [qIssues, flags, tOff]);
  const list = useStandouts(runId);
  const notes = allNotes.filter((x) => !list?.named?.includes(x.signal));      // what stands out is not also "no fault"
  const quiet = useMemo(() => quietEvents(list, flags, said), [list, flags, said]);
  const dataOwn = useMemo(() => dataNotes(list, qIssues, tOff), [list, qIssues, tOff]);
  const run = useApp((s) => s.runs.find((r) => r.id === runId));
  const names = useMemo(() => new Set((run?.signals ?? []).map((x) => x.name)), [run]);
  const hRep = health !== null && health !== "none" ? health : null;
  // TM8 (spec ★ A1 / A2): one vocabulary with the report and `check` - a Fail only against a declared criterion (a
  // limit set in the Inspector, a checks file, a rule of the user's own check profile); what the app finds by itself
  // (the log's health findings, data quality, the automatic flags) is an observation: counted apart, never a Fail
  const rules = hRep ? hRep.findings.filter((f) => f.code === "rule") : [];
  const ruleBad = rules.filter((f) => f.level === "error").length;
  const bad = badLim + cf.bad + ruleBad;
  const nFound = list?.n ?? 0;
  const declared = limRows.length + cf.bad + cf.ok + cf.ne + rules.length;
  const notEval = cf.ne;
  const ready = lim !== null && !!q && health !== null && cfile !== null && flags !== null && list !== undefined;
  // green only means "checked and fine": with no declared criterion nothing was judged - the verdict says so (data
  // quality and the app's own findings alone are not a pass)
  const judged = declared > 0;
  const tone = bad ? "error" : nFound || healthFailed ? "warning" : judged ? "ok" : "none";
  // GEN: one list of what the app found by itself (standouts.ts) - the number the strip, the rail and the line say too;
  // "checks" are what the user declared. With nothing declared the line is "3 findings"
  // (the tooltip says nothing was judged); beside a PASS / FAIL the findings are named as never a Fail
  const found = nFound === 1 ? t("findingsOne") : t("findingsN", { n: nFound });
  const obsOnly = !bad && !judged;
  const head = bad ? t("chkVFail", { n: bad, of: declared }) : judged ? t("chkVPass", { n: declared - notEval })
    : nFound ? found : healthFailed ? t("chkVObsOnly") : t("chkVerdictNone");
  const verdict = [head, ...(notEval ? [t("chkVNotEval", { n: notEval })] : []),
    ...(nFound && !obsOnly ? [t("chkVObs", { list: found })] : []), ...(healthFailed ? [t("healthFailed")] : [])].join(" · ");

  const flagCard = ({ f, with: others }: FlagEvent, k: number) => (
    <li key={`f${k}`} className="card" data-flag={f.kind} data-flag-signal={f.signal}>
      <p className="card-title"><button className="linklike chk-go" title={t("chkGoHint")}
        onClick={() => goToFinding(f.a, f.b, f.signal ? `${runId}/${f.signal}` : undefined)}>{flagText(t, lang, f)}</button></p>
      {also(others)}{places([[f.a, f.b]], f.signal)}
    </li>
  );
  const also = (names: string[]) => names.length > 0 && <p className="card-meta chk-with">{t("chkWith", { list: names.slice(0, 4).join(", ") + (names.length > 4 ? ` +${names.length - 4}` : "") })}</p>;
  const places = (spans: [number, number][], signal?: string) => spans.length > 0 && (
    <div className="card-next">{spans.slice(0, 4).map(([a, b], k) => <button key={k} className="pchange span" title={t("healthSpan")} onClick={() => actions.showSpan(a, b)}>
      <bdi dir="ltr">{b > a ? `${fmtTime(a, lang)}–${fmtTime(b, lang)}` : fmtTime(a, lang)}</bdi></button>)}
      {signal && <button className="pchange chk-ba" title={t("baHint")} onClick={() => { goToFinding(spans[0][0], spans[0][1], `${runId}/${signal}`); beforeAfter({ a: spans[0][0], b: spans[0][1], whole: true }); }}>{t("baShort")}</button>}</div>);
  // an item of the one list: its sentence, what was off with it, where; a hole in the data says which signals it is in
  const itemCard = (x: Standouts["items"][0]) => {
    const hole = qIssues.find((c) => holeOf(list, c, tOff) === x), sig = x.signals.find((n) => names.has(n));
    return (
      <li key={x.id} className="card warn" data-finding={x.id} data-flag={x.kind} data-flag-signal={sig ?? ""} {...(hole ? { "data-quality": hole.names[0], "data-quality-n": hole.names.length } : {})}>
        <p className="card-title"><button className="linklike chk-go" title={t("chkGoHint")}
          onClick={() => goToFinding(x.t0, x.t1, sig ? `${runId}/${sig}` : hole ? `${runId}/${hole.names[0]}` : undefined)}>{x.text}</button></p>
        {also(x.also)}
        {hole && <p className="card-meta chk-who" title={hole.names.join(", ")}>{causeNames(hole, q?.checked ?? 0, lang)}</p>}
        {places(x.spans, sig)}
      </li>
    );
  };
  const causeCard = (c: Cause) => (
    <li key={c.names[0]} className="card" data-quality={c.names[0]} data-quality-n={c.names.length}>
      <p className="card-title"><button className="linklike chk-go" title={t(c.at === null ? "chkGoShowHint" : "chkGoHint")}
        onClick={() => goToFinding(c.at === null ? null : c.at + tOff, c.end === null ? null : c.end + tOff, `${runId}/${c.names[0]}`)}>{c.lines[0]}</button></p>
      {c.lines.slice(1).map((l, i) => <p key={i} className="card-meta">{l}</p>)}
      <p className="card-meta chk-who" title={c.names.join(", ")}>{causeNames(c, q?.checked ?? 0, lang)}</p>
    </li>
  );
  // GEN: what stands out (the one list), then - each under a name of its own - notes on the data itself, what it holds that is no
  // fault, and the short events that are not unusual here, folded
  // LEAP C: beside a requirement that was not met, "nothing stands out" is a second voice: it waits folded, under a name of its own
  const quietFound = ready && bad > 0 && !nFound;
  const foundSec = (
    <section className="checks-sec" aria-label={t(bad ? "chkElse" : "chkFindings")} data-found="both">
      {!quietFound && <h3 className="eyebrow" title={t("chkFindingsHint")}>{t(bad ? "chkElse" : "chkFindings")}</h3>}
      {!ready ? <p className="hint">…</p> : (
        <ul className="card-list">
          {!nFound && <li className="card chk-looked"><p className="hint">{t("chkNothing")} {t(qIssues.length ? "chkCovers" : "chkQualityOk", { n: q!.checked })}</p></li>}
          {(list?.items ?? []).map(itemCard)}
          {/* NC-3: a number of findings is read as "all that is wrong": what it covers is said with it */}
          {nFound > 0 && <li className="card-meta chk-covers">{t("chkCovers", { n: q?.checked ?? 0 })}</li>}
          {dataOwn.length > 0 && <li className="chk-data" data-notes-data={dataOwn.length}><h4 className="eyebrow">{t("chkData")}</h4>
            <ul className="card-list">{dataOwn.slice(0, QUALITY_CARDS).map(causeCard)}</ul></li>}
          {dataOwn.length > QUALITY_CARDS && (
            <li><button className="linklike" onClick={() => useApp.setState({ qualityFor: runId })}>
              {t("chkQualityMore", { n: dataOwn.length - QUALITY_CARDS })}</button></li>
          )}
          {notes.length > 0 && <li className="chk-notes" data-notes={notes.length}><h4 className="eyebrow">{t("chkNotes")}</h4>
            {notes.map((x, k) => <p key={k} className="card-meta" data-note={x.kind}>{x.kind === "units"
              ? t("noteUnits", { a: x.signal, ua: x.unitA ?? "", b: x.other ?? "", ub: x.unitB ?? "" })
              : <button className="linklike chk-note-go" title={t("chkGoHint")} onClick={() => goToFinding(x.a, null, `${runId}/${x.signal}`)}>
                  {t(x.kind === "between" ? "noteBetween" : x.about ? "noteSlowAbout" : x.until !== undefined ? "noteSlow" : "noteLevel", { a: x.signal, l: fmtNum(x.before ?? 0, lang, 4), v: fmtNum(x.after ?? 0, lang, 4),
                    t: fmtTime(x.a ?? 0, lang), u: fmtTime(x.until ?? 0, lang), n: x.times ?? 0 })}</button>}</p>)}</li>}
          {quiet.length > 0 && <li><details className="chk-quiet" data-quiet={quiet.length}><summary className="hint" title={t("ovQuietPrefix")}>{t(quiet.length === 1 ? "quietOne" : "quietN", { n: quiet.length })}</summary>
            <ul className="card-list">{quiet.map(flagCard)}</ul></details></li>}
          {/* the whole table of every signal's data quality stays one click away */}
          {qIssues.length > 0 && dataOwn.length <= QUALITY_CARDS && (
            <li><button className="linklike chk-dq-all" onClick={() => useApp.setState({ qualityFor: runId })}>{t("chkQualityAll")}</button></li>
          )}
        </ul>
      )}
    </section>
  );

  const foundPlace = quietFound ? <details className="chk-else"><summary className="eyebrow" title={t("chkFindingsHint")}>{t("chkElse")}</summary>{foundSec}</details> : foundSec;

  return (
    <div className="checks" data-checks-ready={ready ? "1" : "0"} data-bad={bad} data-found-n={nFound} data-quiet={quiet.length} data-judged={judged ? "1" : "0"}>
      {ready && <p className={`health-sum ${tone}`} data-testid="checks-verdict" data-tone={tone}
        title={obsOnly && nFound ? t("chkVObsOnlyHint") : undefined}>{verdict}</p>}

      {/* Phase 3 (a first user looked for where requirements are loaded): with none, one line says where they come from */}
      {cfile?.file && (
        <section className="checks-sec" aria-label={t("chkFile")} data-checks-file={fileName(cfile.file)}>
          <h3 className="eyebrow">{t("chkFile")}</h3>
          {/* CC3: the file's name; what it is (the CLI's verdict) in the tooltip */}
          <p className="card-meta" title={`${cfile.file}\n${t("chkFileFrom", { file: fileName(cfile.file) })}`}>{fileName(cfile.file)}</p>
          {cfile.error ? <p className="empty-state"><span>{t("chkFileBroken", { file: fileName(cfile.file), why: cfile.error })}</span></p> : (
            <ul className="card-list">
              {cfile.results.map((r, k) => { const pic = cfile.answers?.find((p) => p.checks.includes(k)); return (
                <li key={k} className={`card ${r.status === "pass" ? "ok" : r.status === "fail" ? "bad" : r.status === "waived" ? "muted" : "warn"}`} data-check={r.name} data-status={r.status} data-in-front={inFront.includes(String(k)) ? "1" : undefined}>
                  <p className="card-title">{pic ? <button className="linklike chk-go chk-show" title={t("olShow")} onClick={() => openAnswer(runId, pic)}>{held(r.status === "pass" ? t("chkFilePass", { name: r.name }) : r.name, r.name)}</button> : isolateUnits(r.status === "pass" ? t("chkFilePass", { name: r.name })
                    : r.status === "fail" && r.kind ? r.name
                    : r.status === "fail" ? limitBad(r.name, r.lo ?? null, r.hi ?? null, r.violations ?? 0, r.first ?? null)
                    : r.status === "waived" ? t("chkFileWaived", { name: r.name, why: (r.message ?? "").replace(/^waived: /, "") })
                    : t("chkFileNotRun", { name: r.name, why: r.message ?? "" }))}</p>
                  {/* CC11: a requirement says what it measured (overshoot 11 % of the step… at 1.9 s) */}
                  {r.said ? !inFront.includes(String(k)) && <p className="card-meta chk-said">{r.said}</p>
                    : r.kind && r.message && (r.status === "pass" || r.status === "fail") && <p className="card-meta">{r.message.replace(/^[^:]*: /, "")}</p>}
                  {r.status === "fail" && !pic && (r.worstT ?? r.first) !== undefined && (
                    <div className="card-next"><button className="pchange span" onClick={() => actions.goToTime((r.worstT ?? r.first)!)} title={t("healthSpan")}>
                      {fmtTime((r.worstT ?? r.first)!, lang)}</button></div>
                  )}
                </li>
              ); })}
            </ul>
          )}
        </section>
      )}

      {/* US-1: with nothing declared, what was found comes first (a first file read "No limits set" before its findings) */}
      {!judged && foundPlace}

      {/* LEAP C: nothing set here beside a checks file that is judged: the empty paragraph said nothing (a line's Limits are in the Inspector as before) */}
      {!(cfile?.file && !items.length) && <section className="checks-sec" aria-label={t("chkLimits")}>
        <h3 className="eyebrow">{t("chkLimits")}</h3>
        {!items.length ? (
          <p className="empty-state"><span>{t("chkNoLimits")}</span>{" "}
            {/* R48-G4: the one place a limit is set is the Inspector (a line's Limits) - this opens it on a plotted signal
                of the file; with none on the active tab, one sentence says what to do first */}
            {plotted
              ? <button className="linklike" data-testid="chk-set-limits" onClick={() => useApp.setState({ selected: plotted, inspectorOpen: true })}>{t("chkSetLimits")}</button>
              : <span>{t("chkNoLimitsPlot")}</span>}</p>
        ) : (
          <ul className="card-list">
            {limRows.map(({ it, r }) => (
              <li key={it.id} className={`card ${r!.pass ? "ok" : "bad"}`} data-limit={name(it.id)}>
                <p className="card-title">{r!.pass ? t("chkLimitOk", { name: name(it.id), range: range(it) })
                  : limitBad(name(it.id), it.lo, it.hi, r!.spans.length || r!.violations, r!.first)}</p>
                {!r!.pass && r!.spans.length > 0 && (
                  <div className="card-next">
                    {r!.spans.slice(0, 4).map(([a, b], k) => (
                      <button key={k} className="pchange span" onClick={() => actions.showSpan(a - (b - a) * 0.5, b + (b - a) * 0.5)}
                        title={t("healthSpan")}><bdi dir="ltr">{fmtTime(a, lang)}–{fmtTime(b, lang)}</bdi></button>))}
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
        {/* Phase 3 (a first user looked for where requirements are loaded): with none, one line says where they come
            from - under the limits (US-1: what the user declares is one place, after what was found) */}
        {ready && !cfile?.file && <p className="hint chk-file-none" title={t("chkFileNoneHow")}>{t("chkFileNone")}</p>}
      </section>}

      {judged && foundPlace}

      {/* CC12: the automatic research by profile - a log's health check, "any data" for every file, the user's own;
          a file where nothing was found says nothing here (calm: no empty section) */}
      {healthFailed && (
        <section className="checks-sec" aria-label={t("chkHealthAny")} data-testid="health-failed">
          <h3 className="eyebrow">{t("chkHealthAny")}</h3>
          <p className="hint">{t("healthFailed")} <button className="pchange" onClick={() => setHealthTry((n) => n + 1)}>{t("healthRetry")}</button></p>
        </section>
      )}
      {!healthFailed && (isLog || (hRep && (hRep.findings.length > 0 || (hRep.setAside?.length ?? 0) > 0))) && (
        <section className="checks-sec" aria-label={t(isLog ? "chkHealth" : "chkHealthAny")} data-profiles={(hRep?.profiles ?? []).map((p) => p.name ?? p.id).join(",")}>
          <h3 className="eyebrow">{t(isLog ? "chkHealth" : hRep?.findings.length && hRep.findings.every((f) => f.calm) ? "chkNotes" : "chkHealthAny")}</h3>
          {health === null ? <p className="hint">…</p> : health === "none" ? <p className="hint">{t("healthNone")}</p> : (
            <>
              {isLog && !health.findings.some((f) => f.level !== "ok") && (
                <p className="empty-state"><span>{t("emptyFindingsText")}</span>
                  <button className="linklike" onClick={() => useApp.setState({ logMarkers: "all" })}>{t("emptyFindingsAction")}</button></p>
              )}
              <ol className="health-list">{health.findings.map((f, i) => <HealthRow key={i} f={f} runId={runId} onAside={() => setThrKey((k) => k + 1)} />)}</ol>
              {(health.setAside?.length ?? 0) > 0 && (
                <details className="aside-list" data-testid="aside-list">
                  <summary className="hint">{t("asideTitle", { n: health.setAside!.length })}</summary>
                  <ol className="health-list">{health.setAside!.map((f, i) => <HealthRow key={i} f={f} runId={runId} aside={f.aside} onAside={() => setThrKey((k) => k + 1)} />)}</ol>
                </details>
              )}
              {marks > 0 && <label className="check chk-marks" title={t("chkMarksHint")}><input type="checkbox" checked={marksOn}
                onChange={(e) => useApp.setState({ findingMarksOn: e.target.checked })} />{t("chkMarks")}</label>}
              <p className="hint log-note" title={t(isLog ? "healthNote" : "healthNoteAny")}>
                {t("chkProfiles", { list: (health.profiles ?? []).map((p) => p.id === "user" ? p.name ?? "" : t(`prof_${p.id}` as "prof_any")).join(", ") })}</p>
            </>
          )}
        </section>
      )}
      <ChecksBeside key={`bs${runId}`} runId={runId} runKey={runKey} limits={items} onChanged={() => setThrKey((k) => k + 1)} />
      <ChecksNames key={`nm${runId}`} runId={runId} runKey={runKey} onChanged={() => setThrKey((k) => k + 1)} />
      <ChecksThresholds runId={runId} runKey={runKey} onChanged={() => setThrKey((k) => k + 1)} />
      <ChecksHistory key={`hi${runId}`} runId={runId} runKey={`${runKey}|${thrKey}`} onChanged={() => setThrKey((k) => k + 1)} />
    </div>
  );
}

/** F1 *The file*: groups (message types, topics, structs, column prefixes) with their rate, samples and
 *  gaps; open one for its columns, their units and values at the cursor; a click plots a column. */
export function FileView({ runId, runKey }: { runId: string; runKey: string }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const cursorT = useApp((s) => (s.cursor.on ? s.cursor.t1 : null));
  const [st, setSt] = useState<FileStructure | null>(null);
  const [open, setOpen] = useState<string | null>(null);
  const [q, setQ] = useState("");
  const [vals, setVals] = useState<Record<string, number | null>>({});
  useEffect(() => {
    let gone = false;
    api.runStructure(runId).then((r) => { if (!gone) setSt(r); }).catch(() => { if (!gone) setSt(null); });
    return () => { gone = true; };
  }, [runId, runKey]);
  const shown = useMemo(() => {
    if (!st) return [];
    const ql = q.trim().toLowerCase();
    if (!ql) return st.groups;
    return st.groups.map((g) => ({ ...g, columns: g.columns.filter((c) => c.name.toLowerCase().includes(ql)) })).filter((g) => g.columns.length);
  }, [st, q]);
  const openCols = shown.find((g) => g.name === open)?.columns ?? (q ? [] : undefined);
  useEffect(() => {
    if (cursorT === null || !openCols?.length) { setVals({}); return; }
    let gone = false;
    const ids = openCols.slice(0, 200).map((c) => `${runId}/${c.name}`);
    api.cursor(ids, cursorT).then((r) => { if (!gone) setVals(r.values); }).catch(() => {});
    return () => { gone = true; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cursorT, open, st, runId]);
  if (!st) return <p className="hint" style={{ padding: "0 14px" }}>…</p>;
  const tb = st.timeBase;
  const rate = (r?: number) => (r ? `${fmtNum(r, lang, 4)} Hz` : "–");
  return (
    <div className="fileview" data-groups={st.groups.length}>
      <p className="card-meta fv-sum">
        {t("fsSummary", { groups: st.groups.filter((g) => g.name).length, cols: st.columns, clocks: st.timeVectors })} ·{" "}
        {tb.column ? t("fsTimeColumn", { c: tb.column }) : tb.index || tb.clock === "index" ? t("fsTimeIndex") : t("fsTimeLog")}
      </p>
      <label className="filter">
        <Icon.Search />
        <input value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("fsSearch")} aria-label={t("fsSearch")} />
      </label>
      <table className="data fv-table">
        <tbody>
          {shown.map((g) => {
            const isOpen = open === g.name || !!q;
            return [
              <tr key={`g:${g.name}`} className={`fv-group${isOpen ? " sel" : ""}`} data-group={g.name}>
                <td><button className="linklike fold" aria-expanded={isOpen} onClick={() => setOpen(open === g.name ? null : g.name)}>
                  <b>{g.name || t("fsOther")}</b></button>
                  {g.name && <span className="muted"> {t(`fsKind_${g.kind}` as "fsKind_message")}</span>}</td>
                <td className="num">{g.columns.length}</td>
                <td className="num">{rate(g.rate)}</td>
                <td className="num">{g.gaps ? <span className="fv-gap" title={t("fsGaps", { n: g.gaps, s: fmtNum(g.longestGap ?? 0, lang, 3) })}>⚠ {g.gaps}</span> : ""}</td>
              </tr>,
              ...(isOpen ? g.columns.map((c) => {
                const id = `${runId}/${c.name}`;
                const v = vals[id];
                return (
                  <tr key={id} className="fv-col" data-column={c.name}>
                    <td><button className="linklike" onClick={() => actions.addSignalLinked(id)} title={t("fsPlotHint")}>{c.field}</button>
                      {c.unit && <span className="muted"> [{c.unit}]</span>}</td>
                    <td className="num" title={t("fsSamples", { n: c.n })}>{c.n}</td>
                    <td className="num">{c.rate !== g.rate || !g.rate ? rate(c.rate) : ""}</td>
                    <td className="num" title={t("fsAtCursor")}>{cursorT !== null && v !== undefined ? (v === null ? "–" : fmtNum(v, lang, 6)) : ""}</td>
                  </tr>
                );
              }) : []),
            ];
          })}
        </tbody>
      </table>
    </div>
  );
}

/** F3 for any file that is not a flight log (a log keeps its own Parameters tab): the run's parameters
 *  with their source, and - with another file chosen - only what differs. */
export function RunParams({ runId }: { runId: string }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runs = useApp((s) => s.runs);
  const names = runLabels(runs);
  const others = runs.filter((r) => r.id !== runId && r.format !== "derived");
  const [rows, setRows] = useState<RunParam[] | null>(null);
  const [other, setOther] = useState("");
  const [diff, setDiff] = useState<ParamDiff | null>(null);
  useEffect(() => {
    let gone = false;
    api.runParameters(runId).then((r) => { if (!gone) setRows(r.params); }).catch(() => { if (!gone) setRows([]); });
    return () => { gone = true; };
  }, [runId]);
  useEffect(() => {
    if (!other) { setDiff(null); return; }
    let gone = false;
    api.compareParameters(runId, other).then((r) => { if (!gone) setDiff(r); }).catch(() => { if (!gone) setDiff(null); });
    return () => { gone = true; };
  }, [runId, other]);
  if (!rows) return <p className="hint" style={{ padding: "0 14px" }}>…</p>;
  const src = (s: RunParam["source"]) => <span className="muted"> · {t(`prmSource_${s}` as "prmSource_log")}</span>;
  return (
    <div className="runparams" data-params={rows.length}>
      {others.length > 0 && (
        <label className="afield log-file"><span>{t("prmCompareWith")}</span>
          <select value={other} onChange={(e) => setOther(e.target.value)} aria-label={t("prmCompareWith")}>
            <option value="">{t("prmNoCompare")}</option>
            {others.map((r) => <option key={r.id} value={r.id}>{names.get(r.id) ?? r.name}</option>)}
          </select></label>
      )}
      {!other ? (
        !rows.length ? <p className="empty-state"><span>{t("prmNone")}</span></p> : (
          <table className="data"><tbody>
            {rows.map((p) => <tr key={p.name} data-param={p.name}><td>{p.name}{src(p.source)}</td><td className="num">{fmtVal(p.value, lang)}</td></tr>)}
          </tbody></table>
        )
      ) : !diff ? <p className="hint">…</p> : (
        <>
          <p className="card-meta" data-testid="param-diff-sum">{t("prmSame", { n: diff.same })}</p>
          {!diff.differ.length && !diff.onlyA.length && !diff.onlyB.length ? <p className="empty-state"><span>{t("prmNoDiff")}</span></p> : (
            <table className="data"><tbody>
              {diff.differ.map((d) => (
                <tr key={d.name} data-diff={d.name}><td>{d.name}{src(d.source)}</td><td className="num">{fmtVal(d.a, lang)}</td><td className="num">{fmtVal(d.b, lang)}</td></tr>))}
              {diff.onlyA.map((p) => <tr key={`a:${p.name}`} data-diff={p.name}><td>{p.name}{src(p.source)}</td><td className="num">{fmtVal(p.value, lang)}</td><td className="muted">{t("prmOnlyThis")}</td></tr>)}
              {diff.onlyB.map((p) => <tr key={`b:${p.name}`} data-diff={p.name}><td>{p.name}{src(p.source)}</td><td className="muted">{t("prmOnlyOther")}</td><td className="num">{fmtVal(p.value, lang)}</td></tr>)}
            </tbody></table>
          )}
        </>
      )}
      <p className="hint log-note">{t("prmNote")}</p>
    </div>
  );
}
