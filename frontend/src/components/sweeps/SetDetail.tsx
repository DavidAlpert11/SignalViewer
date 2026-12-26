/* One parameter set, on the right: its parameters, why it fails (which condition, in which
   combination, by how much), and every run of it - the cells that break a condition marked. */
import { marked } from "../../i18n/drawn";
import { runMissing, missingWords, runsFromApp } from "../../sweeps/missing";
import { saveStudyDialog } from "./StudyPanel";
import { useEffect, useState } from "react";
import { showInData } from "../../sweeps/best";
import { normStep } from "../../sweeps/model";
import { inRerun as inRerunNow, rerunCount } from "../../sweeps/split";
import { useT } from "../../i18n";
import { sweepApi, type SetDetail as Detail } from "../../sweeps/api";
import type { Condition, RecordingsPlace } from "../../sweeps/model";
import { fmtValue, labelOf } from "../../sweeps/scales";
import { noScenario } from "../../sweeps/coverage";
import { useSweeps, wireQuestion, type Study } from "../../sweeps/state";
import { pickPath } from "../../store";
import { openRecordings } from "../../folderSummary";
import { nameOf } from "../../sweeps/record";
import { said } from "../../sweeps/conclusion";
import { rowTable } from "../../sweeps/smallTable";
import { useEscape } from "../Overlays";
import SmallTable from "./SmallTable";
import { goFlow } from "../../sweeps/goFlow";
import { setScreen } from "../../sweeps/screen";
import { Example } from "./Example";

const breaks = (c: Condition, v: unknown) => {
  if (typeof v !== "number" || !Number.isFinite(v)) return true;
  switch (c.op) { case ">=": return !(v >= c.value); case "<=": return !(v <= c.value); case ">": return !(v > c.value);
    case "<": return !(v < c.value); case "==": return v !== c.value; default: return v === c.value; }
};

export default function SetDetail({ study, set }: { study: Study; set: number }) {
  const t = useT();
  const { setView } = useSweeps.getState();
  useEscape(() => setView({ pinned: null }));
  const [d, setD] = useState<Detail | null>(null);
  const [err, setErr] = useState("");
  const [recErr, setRecErr] = useState("");
  const rec = study.question.recordings?.folder ? study.question.recordings : undefined;
  const qKey = JSON.stringify(wireQuestion(study));
  const recKey = JSON.stringify(rec ?? null);
  useEffect(() => {
    let live = true;
    setErr(""); setRecErr("");
    const q = wireQuestion(study);
    // the recordings' folder is looked in only now; a wrong folder or pattern is said, the rest still shows
    sweepApi.set(study.tableId, q, set, rec)
      .catch((e) => { if (!rec) throw e; if (live) setRecErr((e as Error).message); return sweepApi.set(study.tableId, q, set); })
      .then((r) => { if (live) setD(r); }).catch((e) => { if (live) setErr((e as Error).message); });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [study.tableId, set, qKey, recKey]);
  const col = (name: string) => study.answer?.sets.find((c) => c.name === name)?.values[set];
  const holds = col("#holds") === 1;
  // how far it is from each limit
  const margins = (study.answer?.sets ?? []).filter((c) => c.part === "margin");
  const inRerun = inRerunNow(study, set);
  const conds = study.question.conditions, ready = !study.studyTable && !study.recordings;      // (13: tables somebody else ran: no program, no recordings to match)
  // a run's recording is named by its combination and its scenario
  const runName = (i: number) => nameOf(Object.fromEntries((study.answer?.sets ?? []).filter((c) => c.group === "param").map((c) => [c.name, labelOf(c, c.values[set])])), Object.fromEntries(d!.holds.map((h) => [h, d!.runs[i][d!.columns.indexOf(h)]])));
  return (
    <aside className="side sw-detail" aria-label={t("swSetDetail")}>
      <div className="side-head">
        <h2>{t("swSetDetail")}</h2>
        <span className={holds ? "sw-badge ok" : "sw-badge bad"}>{holds ? t("swHolds") : t("swFails")}</span>
        {d && study.question.goal && !study.recordings && <button className="btn primary sm sw-choose-this" data-act="choose-this" onClick={() => { goFlow("results"); setView({ pinned: null }); setScreen(study.tableId, { choosing: true, want: d.params as Record<string, string | number> }); }}>{t("rvChooseIt")}</button>}
        <button className="iconbtn" aria-label={t("swCloseDetail")} onClick={() => setView({ pinned: null })}>×</button>
      </div>
      {err && <p className="sw-error">{err}</p>}
      {d && (
        <div className="sw-detail-body">
          <dl className="sw-params">{Object.entries(d.params).map(([k, v]) => { const src = study.columns.some((x) => x.name === k && x.why?.code === "source"); return <div key={k}><dt>{src ? t("tpDtTable") : k}</dt><dd>{v === null ? "–" : src ? String(v).replace(/\.[a-z0-9]{2,8}$/i, "") : String(v)}</dd></div>; })}</dl>
          {d.missingCombos > 0 && !d.measured?.said && <div className="sw-warn sw-set-missing" data-missing={d.missingCombos}>
            <p>{t("swMissingCombos", { n: d.missingCombos })}</p>
            {!!d.missingList?.length && <p className="hint">{t("scMissingList", { list: d.missingList.map((m) => Object.entries(m).map(([k, v]) => `${k}=${v ?? "–"}`).join(", ")).join(" · ")
              + (d.missingList.length < d.missingCombos ? " …" : "") })}</p>}
            {!ready && <button className="btn outline sm sw-run-missing-one" title={t("scRunMissingHint")}
              onClick={() => { void runMissing(study, t, () => saveStudyDialog(t), { index: set, params: d.params }); }}>{missingWords(t)}</button>}
          </div>}
          {!!d.failedCombos && <div className="sw-warn sw-set-failed" data-failed={d.failedCombos}>
            <p>{t("swFailedCombos", { n: d.failedCombos, list: (d.failedList ?? []).map((m) => Object.entries(m).map(([k, v]) => `${k}=${v ?? "–"}`).join(", ")).join(" · ") })}</p>
            {runsFromApp() && <button className="btn outline sm sw-run-again-one" title={t("swRunAgainHint")}
              onClick={() => { void runMissing(study, t, () => saveStudyDialog(t), { index: set, params: d.params }, true); }}>{t("swRunAgain")}</button>}
          </div>}
          {[d.measured?.said, ...(d.limits ?? []).filter((x) => x.near).map((x) => x.said)].map((x, i) => x && <p key={i} className="hint">{said(t, x)}</p>)}
          {(d.assumptions ?? []).map((x) => <div key={x.column} className="sw-assume" data-assume={x.column}><SmallTable title={false} table={rowTable(t, x, study.question.goal?.column ?? "")} />{x.said && <p className="hint">{said(t, x.said)}</p>}</div>)}
          {d.stands_said && <p className="hint sw-stands">{said(t, d.stands_said)}</p>}
          {margins.length > 0 && (
            <div className="sw-best-margins" title={t(noScenario(study) ? "swBestMarginsHintFlat" : "swBestMarginsHint")}><span className="hint">{t("swBestMargins")}</span>
              {margins.map((c) => <span key={c.name} className={c.values[set] < 0 ? "bad" : ""}><bdi dir="ltr">{c.label}</bdi>: <b>{labelOf(c, c.values[set])}</b></span>)}</div>)}
          {d.why.length > 0 && (
            <div className="sw-why">
              <h3>{t("swWhy")}</h3>
              {d.why.map((w, i) => (
                <p key={i}>
                  <b>{conds[w.condition] ? `${conds[w.condition].column} ${conds[w.condition].op} ${conds[w.condition].value}` : w.column}</b>
                  {" · "}{t("swBrokenIn", { n: w.broken, of: w.of })}
                  {w.noResult ? ` · ${t("swNoResult")}` : w.worst !== null ? ` · ${t("swWorstAt", { v: fmtValue(w.worst) })}` : ""}
                  {w.where && Object.keys(w.where).length > 0 && <span className="hint"> {Object.values(w.where).join(" · ")}</span>}
                </p>
              ))}
            </div>
          )}
          <div className="sw-runs-wrap">
            <table className="sw-table sw-runs">
              <thead><tr>{d.recordings.length > 0 && <th />}{d.columns.map((c) => <th key={c} className={d.holds.includes(c) ? "hold" : "num"}>{c}</th>)}</tr></thead>
              <tbody>{d.runs.map((r, i) => (
                <tr key={i}>
                  {d.recordings.length > 0 && <td>{d.recordingPerRun[i] && (
                    <button className="iconbtn" aria-label={t("swOpenRun")} title={`${t("swOpenRun")}: ${d.recordingPerRun[i]}`}
                      onClick={() => { void openRecordings([d.recordingPerRun[i]!], [runName(i)]); }}>↗</button>)}</td>}
                  {r.map((v, j) => {
                  const c = d.columns[j];
                  const bad = conds.some((cd) => cd.column === c && cd.mode !== "only" && breaks(cd, v));
                  return <td key={j} className={`${typeof v === "number" ? "num" : ""}${bad ? " bad" : ""}`}>{v === null ? "–" : typeof v === "number" ? fmtValue(v) : String(v)}</td>;
                })}</tr>
              ))}</tbody>
            </table>
          </div>
          {d.recordings.length > 0
            ? <button className="btn outline" onClick={() => { void openRecordings(d.recordings, d.recordings.map((p) => { const i = d.recordingPerRun.indexOf(p); return i < 0 ? "" : runName(i); })); }}>{t("swOpenRecordings", { n: d.recordings.length })}</button>
            : !rec && !ready && <p className="hint">{t("swNoRecordings")}</p>}
          {rec && d.notFound && d.notFound.length > 0 && <p className="sw-warn">{t("swRecNotFound", { folder: marked`\u2066${rec.folder}\u2069`, names: marked`\u2066${d.notFound.join(", ")}\u2069` })}</p>}
          {recErr && <p className="sw-error">{recErr}</p>}
          {(rec || (d.recordings.length === 0 && (!ready || study.columns.some((x) => ["id", "recording"].includes(x.role))))) && <RecordingsFinder place={rec} closed={ready} column={study.columns.find((x) => x.role === "id")?.name ?? Object.keys(d.params)[0] ?? "run_id"} />}
          {normStep(study.view.step) === "results" && <button className="btn outline sw-show-in-data" onClick={() => showInData(study, set)}>{t("sfShowInData")}</button>}
          <button className={"btn outline"} onClick={() => useSweeps.getState().toggleRerun(set)}>
            {t(inRerun ? "rvUntickIt" : "rvTickIt")}
          </button>
          {inRerun && <p className="hint sw-ticked-where">{t("rvTickedWhere", { n: rerunCount(study) })}{" "}
            <button className="linklike" data-act="ticked-list" onClick={() => { goFlow("results"); setView({ pinned: null, center: "lines" }); setScreen(study.tableId, { panel: "list" }); }}>{t("rvTickedShow")}</button></p>}
        </div>
      )}
    </aside>
  );
}

/** M3: where the runs' recordings are when the table has no recording column - a folder and a file name made from
 *  the row, saved in the study (one Undo); each run's file is looked for only when a set is shown. */
function RecordingsFinder({ place, closed, column }: { place?: RecordingsPlace; /** a column there is, for the example */ column: string; /** tables somebody else ran: only when asked for */ closed?: boolean }) {
  const t = useT();
  const [pattern, setPattern] = useState(place?.pattern ?? "");
  useEffect(() => setPattern(place?.pattern ?? ""), [place?.pattern]);
  const save = (p: RecordingsPlace | undefined) => useSweeps.getState().setQuestion({ recordings: p });
  const choose = async () => {
    const folder = await pickPath({ mode: "folder", title: t("swRecFind") });
    if (folder) save({ folder, pattern });
  };
  return (
    <details className="sw-rec-find" open={!place && !closed}>
      <summary>{t("swRecFind")}</summary>
      <div className="sw-row">
        <span>{t("swRecFolder")}</span>
        <bdi className="sw-ellipsis hint" dir="ltr" title={place?.folder}>{place?.folder ?? "–"}</bdi>
        <button className="btn sm" onClick={() => { void choose(); }}>{t("swRecChoose")}</button>
      </div>
      <label className="sw-row">
        <span>{t("swRecPattern")}</span>
        <input className="input" dir="ltr" value={pattern} aria-label={t("swRecPattern")}
          onChange={(e) => setPattern(e.target.value)}
          onBlur={() => { if (place && pattern !== place.pattern) save({ ...place, pattern }); }}
          onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} />
        <Example say="recording" text={`flight_{${column}}.bin`} />
      </label>
      <p className="hint">{t("swRecPatternHint", { c: `{${column}}` })}</p>
      {place && <button className="btn sm outline" onClick={() => save(undefined)}>{t("swRecForget")}</button>}
    </details>
  );
}
