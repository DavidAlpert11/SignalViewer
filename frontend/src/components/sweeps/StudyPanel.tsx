/* W14 / W15 / W17: Sweeps → Common parameters - one parameter set for many systems.
   Left: the study (tables, their columns' roles, constraints, goal; the shared parameters; the ranking; the
   search space). Middle: the ranked values (pass / fail per table, score, local choice, the deciding scenario,
   why a value fails) and the shared values' space, with the next runs proposed on both (C9: writing and running
   them is the Run column's). State: sweeps/studyStore.ts;
   the study file is the one definition (docs/dev/study.schema.json). The demo (W18) is DemoView. */
import { useEffect, useMemo, useState } from "react";
import { fmtNum, useT, type TFn } from "../../i18n";
import { pickPath, useApp } from "../../store";
import { Icon } from "../../icons";
import { choose } from "../Overlays";
import { studyApi, type Rounds } from "../../sweeps/studyApi";
import { ask } from "../../sweeps/studyAsk";
import { fmtBytes } from "../../linkText";
import { defaultWorkers, resultsRead, runWhere, setRun, type RunWhere } from "../../sweeps/setup";
import {
  editStudy, isUnsaved, reqOf, saveStudyAs, useStudyPanel, noRunsYet } from "../../sweeps/studyStore";
import { unproven } from "../../sweeps/coverage";
import { conflictWords } from "../../sweeps/studyMerge";
import type { CommonRow, Role, Study, StudyTable } from "../../sweeps/studyTypes";
import SpaceView, { type SpacePoint } from "./SpaceView";
import DemoView from "./DemoView";
import { studyPlace } from "../../sweeps/program";
import { Example } from "./Example";

const ROLES: Role[] = ["shared", "scenario", "local", "output", "ignore"];
const STUDY_EXT = ".svstudy.json";
const TABLE_EXTS = [".csv", ".tsv", ".txt", ".parquet", ".pq", ".xlsx", ".xls"];

const say = (text: string, kind: "info" | "error" = "info") => useApp.getState().toast({ kind, text, ms: kind === "error" ? 12000 : 6000 });
const fmtVals = (v: Record<string, number | string> | null | undefined, lang: "en" | "he") =>
  v ? Object.entries(v).map(([k, x]) => `${k} = ${typeof x === "number" ? fmtNum(x, lang) : x}`).join(", ") : "";

/** The question of *Save as* for a study with rounds, into another folder: what to take (null: cancelled; undefined:
 *  nothing to ask). */
async function askRounds(t: TFn, lang: "en" | "he", was: string, path: string, study: Study): Promise<Rounds | null | undefined> {
  const pre = await studyApi.saveAsPreview(was, path, study);
  if (!pre.rounds || !pre.other_folder) return undefined;
  return (await ask({ title: t("svRoundsTitle"), text: t("svRoundsText", { n: pre.rounds, done: pre.done }), value: "take", ok: t("svSave"),
    answers: [{ value: "take", label: t("svTake", { size: fmtBytes(pre.bytes, lang) }), what: t("svTakeWhat") }, { value: "leave", label: t("svLeave"), what: t("svLeaveWhat") },
      { value: "none", label: t("svNone"), what: t("svNoneWhat") }] })) as Rounds | null;
}

/** Save the study; it has no file yet (or `as`: true, another file): asked where. "run": asked by a run that needs it. */
export async function saveStudyDialog(t: TFn, as: boolean | "run" = false, /** *Save* was pressed: not a round that needs its file */ pressed = as === true): Promise<boolean> {
  const st = useStudyPanel.getState();
  let path = st.path;
  if (as === true || !path || st.demo) {
    // no file yet: beside the program's folder (project/ for project/bin), by the program's name - and at a run, why now
    const at = st.study && !path ? studyPlace(st.study) : null;
    const p = await pickPath({ mode: "save", title: t(as === "run" ? "rxSaveFirst" : "cpSaveTitle"), exts: [STUDY_EXT], defaultName: (st.study?.name || at?.name || "study") + STUDY_EXT, startIn: at?.folder, freeName: !path });
    if (!p) return false;
    path = p;
  }
  // SAVE-1 A3: the study has rounds and goes to another folder - what goes with it is the user's to say
  let rounds: Rounds | undefined;
  if (st.path && st.study && path !== st.path && !st.demo) {
    try {
      const said = await askRounds(t, useApp.getState().lang, st.path, path, st.study);
      if (said === null) return false;
      rounds = said;
    } catch (e) { say((e as Error).message, "error"); return false; }
  }
  const askConflict = async (keys: string[]) => (await choose(t("smgTitle"), t("smgText", { what: conflictWords(t as never, useStudyPanel.getState().study!, keys).join(", ") }),
    [{ value: "mine", label: t("smgMine") }, { value: "theirs", label: t("smgTheirs") }], "mine")) as "mine" | "theirs" | null;
  try { if (!(await saveStudyAs(path, askConflict, !pressed && path === st.path, rounds))) return false; say(t("savedTo" as never, { path })); return true; }
  catch (e) { say((e as Error).message, "error"); return false; }
}

export default function StudyPanel() {
  const t = useT();
  const s = useStudyPanel();
  if (!s.open) return null;
  if (s.demo) return <DemoView />;
  const study = s.study;
  const pending = (study?.history ?? []).flatMap((r) => r.proposals.filter((p) => p.state === "pending" || p.state === "submitted").map(() => r.round));
  const lastRound = study?.history?.length ? study.history[study.history.length - 1].round : 0;
  return (
    <div className="cp-panel" data-testid="study-panel">
      <div className="cp-head">
        <h2>{t("cpTitle")}{study?.name ? `: ${study.name}` : ""}</h2>
        <span className="cp-state">{pending.length ? t("cpPending", { n: pending.length, k: lastRound }) : lastRound ? t("cpRoundsDone", { k: lastRound }) : t("cpNoRounds")}
          {isUnsaved(s) && <> · <b>{t("cpUnsaved")}</b></>}</span>
      </div>
      <div className="cp-body">
        <aside className="cp-side">{study && <StudyEditor study={study} />}</aside>
        <main className="cp-main">
          {s.error && !(/has no rows|No results yet:/.test(s.error) && !(s.loopProgress?.round)) && <p className="sw-error" role="alert">{s.error}</p>}
          {study && study.tables.length < 2 ? <p className="empty-note">{t("cpEmpty")}</p> : <>
            {(/has no rows|No results yet:/.test(s.error) || (study && noRunsYet(study))) && !(s.loopProgress?.round) ? <p className="empty-note">{t("lpNothingYet")}</p> : <Results />}
          </>}
        </main>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ the study (left) */

function StudyEditor({ study }: { study: Study }) {
  const t = useT();
  const [open, setOpen] = useState<string | null>(study.tables[0]?.id ?? null);
  const [columns, setColumns] = useState<Record<string, string[]>>({});
  const [proposed, setProposed] = useState<{ table: string; column: string; name: string }[]>([]);
  const path = useStudyPanel((s) => s.path);
  const folder = path ? path.replace(/[\\/][^\\/]*$/, "") : "";
  const abs = (p: string) => (/^([a-zA-Z]:)?[\\/]/.test(p) || !folder ? p : `${folder}/${p}`);
  // the columns of each table (its first file) and the names proposed to pair across tables
  const key = study.tables.map((x) => `${x.id}:${x.paths.join("|")}`).join(";");
  useEffect(() => {
    if (!study.tables.length) return;
    studyApi.mapping(Object.fromEntries(study.tables.map((x) => [x.id, x.paths.map(abs)])))
      .then((r) => { setColumns(r.columns); setProposed(r.mapping.filter((m) => !(study.tables.find((x) => x.id === m.table)?.rename ?? {})[m.column])); })
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, folder]);
  const edit = (id: string, f: (x: StudyTable) => void) => editStudy((s) => { const x = s.tables.find((y) => y.id === id); if (x) f(x); return s; });
  const addTable = async () => {
    const p = await pickPath({ mode: "open", title: t("cpAddTableTitle"), exts: TABLE_EXTS });
    if (!p) return;
    const name = p.replace(/^.*[\\/]/, "").replace(/\.[^.]+$/, "");
    const rel = folder && p.startsWith(folder + "/") ? p.slice(folder.length + 1) : p;
    editStudy((s) => {
      const id = String.fromCharCode(65 + s.tables.length);
      s.tables.push({ id, name, paths: [rel], roles: {}, constraints: [], objective: { expr: "", sense: "min" }, aggregate: "worst" });
      return s;
    });
  };
  const shared = (study.shared ?? []).map((x) => x.name);
  return (
    <div className="cp-editor">
      <label className="afield"><span>{t("cpStudyName")}</span>
        <input value={study.name ?? ""} onChange={(e) => editStudy((s) => ({ ...s, name: e.target.value }))} /></label>
      <h3>{t("cpTables")}</h3>
      {proposed.length > 0 && (
        <div className="cp-mapping" role="status"><b>{t("cpMapping")}</b>
          <ul>{proposed.map((m) => <li key={`${m.table}-${m.column}`}><bdi>{m.table}: {m.column} → {m.name}</bdi></li>)}</ul>
          <button className="btn sm" onClick={() => editStudy((s) => { for (const m of proposed) { const x = s.tables.find((y) => y.id === m.table); if (x) x.rename = { ...(x.rename ?? {}), [m.column]: m.name }; } return s; })}>
            {t("cpMappingUse")}</button>
        </div>
      )}
      {study.tables.map((tb) => {
        const cols = (columns[tb.id] ?? []).map((c) => tb.rename?.[c] ?? c);
        return (
          <section key={tb.id} className={`cp-table${open === tb.id ? " open" : ""}`}>
            <button className="cp-table-head" aria-expanded={open === tb.id} onClick={() => setOpen(open === tb.id ? null : tb.id)}>
              <Icon.Chevron width={12} height={12} /> <b>{tb.id}</b> <span>{tb.name}</span>
            </button>
            {open === tb.id && <div className="cp-table-body">
              <label className="afield"><span>{t("cpTableName")}</span><input value={tb.name ?? ""} onChange={(e) => edit(tb.id, (x) => { x.name = e.target.value; })} /></label>
              <label className="afield"><span>{t("cpPaths")}</span><input dir="ltr" value={tb.paths.join("; ")}
                onChange={(e) => edit(tb.id, (x) => { x.paths = e.target.value.split(";").map((v) => v.trim()).filter(Boolean); })} /></label>
              <div className="cp-row"><span>{t("cpObjective")}</span>
                <input dir="ltr" className="cp-expr" value={tb.objective?.expr ?? ""} aria-label={t("cpObjective")}
                  onChange={(e) => edit(tb.id, (x) => { x.objective = { expr: e.target.value, sense: x.objective?.sense ?? "min" }; })} />
                <select value={tb.objective?.sense ?? "min"} aria-label={t("cpObjective")} onChange={(e) => edit(tb.id, (x) => { x.objective = { expr: x.objective?.expr ?? "", sense: e.target.value as "min" | "max" }; })}>
                  <option value="min">{t("cpMin")}</option><option value="max">{t("cpMax")}</option></select></div>
              <label className="afield"><span>{t("cpConstraints")}</span>
                <textarea dir="ltr" rows={2} value={(tb.constraints ?? []).join("\n")}
                  onChange={(e) => edit(tb.id, (x) => { x.constraints = e.target.value.split("\n").map((v) => v.trim()).filter(Boolean); })} /></label>
              <div className="cp-row"><span>{t("cpAggregate")}</span>
                <select value={tb.aggregate ?? "worst"} onChange={(e) => edit(tb.id, (x) => { x.aggregate = e.target.value as "worst" | "mean"; })}>
                  <option value="worst">{t("cpWorst")}</option><option value="mean">{t("cpMean")}</option></select></div>
              {cols.length > 0 && <details className="cp-roles"><summary>{t("cpRoles")}</summary>
                {cols.map((c) => (
                  <div key={c} className="cp-row"><bdi className="cp-col">{c}</bdi>
                    <select value={shared.includes(c) ? "shared" : (tb.roles?.[c] ?? "")} aria-label={c}
                      onChange={(e) => editStudy((s) => {
                        const r = e.target.value as Role;
                        if (r === "shared") s.shared = [...(s.shared ?? []).filter((x) => x.name !== c), { name: c }];
                        else s.shared = (s.shared ?? []).filter((x) => x.name !== c);
                        const x = s.tables.find((y) => y.id === tb.id)!;
                        x.roles = { ...(x.roles ?? {}) };
                        if (r !== "shared") x.roles[c] = r; else delete x.roles[c];
                        return s;
                      })}>
                      <option value="" disabled>–</option>
                      {ROLES.map((r) => <option key={r} value={r}>{t(`cpRole_${r}` as never)}</option>)}
                    </select></div>
                ))}</details>}
              <label className="afield"><span>{t("cpDrop")}</span>
                <input dir="ltr" className="cp-drop" value={Object.entries(tb.drop ?? {}).map(([k, v]) => `${k} = ${v.join(", ")}`).join("; ")}
                  onChange={(e) => edit(tb.id, (x) => {
                    const d: Record<string, (number | string)[]> = {};
                    for (const part of e.target.value.split(";")) {
                      const [k, v] = part.split("=");
                      if (k?.trim() && v?.trim()) d[k.trim()] = v.split(",").map((y) => y.trim()).filter(Boolean).map((y) => (Number.isFinite(Number(y)) ? Number(y) : y));
                    }
                    x.drop = d;
                  })} /><Example say="leaveOut" text="wind = 10" /></label>
              <label className="afield"><span>{t("lpTemplate")}</span>
                <textarea dir="ltr" rows={3} className="lp-tpl"
                  value={tb.params_template ?? ""} onChange={(e) => edit(tb.id, (x) => { x.params_template = e.target.value; })} /><Example say="template" text={'{"run_id": "{{run_id}}", "Kp": {{Kp}}, "out": "{{study_dir}}/results/{{table}}/{{run_id}}.csv"}'} /></label>
              <button className="linkbtn danger" onClick={() => editStudy((s) => ({ ...s, tables: s.tables.filter((x) => x.id !== tb.id) }))}>{t("cpRemoveTable")}</button>
            </div>}
          </section>
        );
      })}
      <button className="btn sm" onClick={addTable}><Icon.Plus /> {t("cpAddTable")}</button>
      <h3>{t("cpShared")}</h3>
      {(study.shared ?? []).map((p) => {
        const sp = study.search?.params?.[p.name] ?? {};
        const num = (v: string) => (v.trim() === "" ? null : Number(v));
        const setSp = (k: "min" | "max" | "step", v: string) => editStudy((s) => {
          s.search = { params: { ...(s.search?.params ?? {}) }, constraints: s.search?.constraints ?? [] };
          s.search.params[p.name] = { ...(s.search.params[p.name] ?? {}), [k]: num(v) };
          return s;
        });
        return (
          <div key={p.name} className="cp-shared">
            <b><bdi>{p.name}</bdi></b>
            <label>{t("cpTolerance")} <input type="number" min={0} step="any" value={p.tolerance ?? 0}
              onChange={(e) => editStudy((s) => { const x = s.shared!.find((y) => y.name === p.name)!; x.tolerance = Math.max(0, Number(e.target.value) || 0); return s; })} /></label>
            <span className="cp-search" title={t("cpSearch")}>
              {([["min", "cpFrom"], ["max", "cpTo"], ["step", "cpStep"]] as const).map(([k, word]) => <label key={k}>{t(word)} <input type="number" step="any" value={sp[k] ?? ""} onChange={(e) => setSp(k, e.target.value)} /></label>)}
            </span>
          </div>
        );
      })}
      <label className="afield"><span>{t("cpSearchConstraints")}</span>
        <input dir="ltr" value={(study.search?.constraints ?? []).join("; ")}
          onChange={(e) => editStudy((s) => { s.search = { params: s.search?.params ?? {}, constraints: e.target.value.split(";").map((v) => v.trim()).filter(Boolean) }; return s; })} /><Example say="where" field="conditions" /></label>
      <div className="cp-row"><span>{t("cpCombine")}</span>
        <select value={study.combine?.mode ?? "auto"} onChange={(e) => editStudy((s) => ({ ...s, combine: { ...(s.combine ?? {}), mode: e.target.value as "auto" } }))}>
          {(["auto", "minworst", "pareto"] as const).map((m) => <option key={m} value={m}>{t(`cpCombine_${m}`)}</option>)}</select></div>
      <h3>{t("lpHowRuns")}</h3>
      <p className="hint">{t("lpHowRunsHint")}</p>
      <label className="afield"><span>{t("lpCommand")}</span>
        <textarea dir="ltr" rows={3} className="lp-cmd" value={(study.launcher?.submit ?? []).join("\n")}
          onChange={(e) => editStudy((s) => ({ ...s, launcher: { ...(s.launcher ?? {}), submit: e.target.value.split("\n").map((v) => v.trim()).filter(Boolean) } }))} /><Example say="commandLines" text={"python\n{{study_dir}}/my_sim.py\n{{params_file}}"} /></label>
      <div className="cp-row"><span>{t("lpWhere")}</span>
        <select value={runWhere(study)} onChange={(e) => editStudy((s) => setRun(s, { where: e.target.value as RunWhere }))}>
          <option value="pc">{t("lpWhereLocal")}</option><option value="wrapper">{t("suWrapper")}</option><option value="farm">{t("lpWhereFarm")}</option></select>
        {runWhere(study) === "pc" && <input type="number" min={1} max={64} aria-label={t("lpWorkers")} title={t("lpWorkers")} value={study.launcher?.local_workers ?? ""}
          placeholder={t("suWorkersDefault", { n: defaultWorkers() })}
          onChange={(e) => editStudy((s) => setRun(s, { where: "pc", workers: e.target.value === "" ? null : Math.max(1, Math.round(Number(e.target.value) || 1)) }))} />}</div>
      {runWhere(study) === "farm" && <div className="cp-row"><span>{t("lpMode")}</span>
        <select value={study.launcher?.submit_mode ?? "round"} onChange={(e) => editStudy((s) => ({ ...s, launcher: { ...(s.launcher ?? {}), submit_mode: e.target.value as "run" | "round" } }))}>
          <option value="round">{t("lpModeRound")}</option><option value="run">{t("lpModeRun")}</option></select></div>}
      {study.launcher?.results?.dir ? <div className="cp-row"><span>{t("lpResults")}</span><code dir="ltr">{resultsRead(study)}</code></div>
        : <label className="afield"><span>{t("lpResults")}</span>
        <input dir="ltr" value={study.launcher?.results?.glob ?? ""}
          onChange={(e) => editStudy((s) => ({ ...s, launcher: { ...(s.launcher ?? {}), results: { ...(s.launcher?.results ?? {}), glob: e.target.value } } }))} /><Example say="files" text="results/{{table}}/{{run_id}}*" /></label>}
      <div className="cp-row"><span>{t("cpBatch")}</span>
        <input type="number" min={1} max={500} value={study.next?.batch ?? 20}
          onChange={(e) => editStudy((s) => ({ ...s, next: { ...(s.next ?? {}), batch: Math.max(1, Math.round(Number(e.target.value) || 20)) } }))} /></div>
    </div>
  );
}

/* ------------------------------------------------------------------ the answer (middle) */

function Results() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const r = useStudyPanel((s) => s.result);
  const busy = useStudyPanel((s) => s.busy);
  const next = useStudyPanel((s) => s.next);
  const pinned = useStudyPanel((s) => s.pinned), idOf = (x: { values: unknown }) => JSON.stringify(x.values);
  const study = useStudyPanel((s) => s.study);
  const tried = useStudyPanel((s) => s.loopProgress?.tried);
  const pinnedRow = pinned === null ? undefined : r?.rows.find((x) => idOf(x) === pinned);
  const points = useMemo<SpacePoint[]>(() => [
    // the loop's values carry their round (coloured by it); else every ranked value
    ...(tried?.length ? tried.map((x) => ({ values: x.values, feasible: x.feasible, round: x.round }))
      : (r?.rows ?? []).map((x) => ({ values: x.values, feasible: x.feasible }))),
    ...(next?.candidates ?? []).map((c) => ({ values: c.values, proposed: c.reason })),
  ], [r, next, tried]);
  if (!r) return <p className="empty-note">{busy ? t("swReading") : ""}</p>;
  const best = r.rows.find((x) => x.feasible) ?? null;
  // W1: ★ is one, the best - and none while its runs, or a scenario it needs, are missing
  const star = best && !best.incomplete && !unproven(r.warnings) ? best : null;
  const exportCsv = async () => {
    const p = await pickPath({ mode: "save", title: t("cpExport"), exts: [".csv"], defaultName: (study?.name || "ranking") + ".csv" });
    if (!p) return;
    try { const x = await studyApi.exportCsv(reqOf(), p); say(t("cpExported", { n: x.rows, path: x.path })); }
    catch (e) { say((e as Error).message, "error"); }
  };
  return (
    <div className="cp-results" data-shot="study" data-settled={busy ? "0" : "1"}>
      <div className="cp-results-head">
        <b className="cp-count">{t("cpRanked", { feasible: r.counts.feasible, values: r.counts.values })}</b>
        <span className="hint">{r.mode === "minworst" ? t("cpModeMinworst") : t("cpModePareto")}</span>
        <span className="spacer" />
        <button className="btn outline" onClick={exportCsv}><Icon.Download /> {t("cpExport")}</button>
      </div>
      <div className="cp-results-body">
        <div className="cp-rank-wrap">
          <table className="sw-table cp-rank">
            <thead><tr><th>#</th>{r.shared.map((c) => <th key={c}><bdi>{c}</bdi></th>)}{r.tables.map((x) => <th key={x.id} title={`${x.name}: ${x.sense === "min" ? t("cpMin") : t("cpMax")} ${x.objective}`}>{x.id}</th>)}</tr></thead>
            <tbody>
              {(next?.candidates ?? []).map((c, i) => (
                <tr key={`n${i}`} className="cp-proposed" title={c.note}><td>◇</td>{r.shared.map((k) => <td key={k}>{fmtNum(Number(c.values[k]), lang)}</td>)}
                  <td colSpan={r.tables.length}>{t("cpProposed")}: {t(`cpReason_${c.reason}` as never)}</td></tr>
              ))}
              {r.rows.map((row, i) => (
                <tr key={i} className={`${row.feasible ? "cp-ok" : "cp-no"}${row.pareto ? " cp-pareto" : ""}${pinned === idOf(row) ? " on" : ""}`}
                  onClick={() => useStudyPanel.setState({ pinned: pinned === idOf(row) ? null : idOf(row) })} data-rank={row.rank ?? ""}>
                  <td>{row.rank ?? ""}{row === star ? "★" : row.pareto && r.mode === "pareto" && row.rank !== 1 ? <span className="hint"> ≈</span> : ""}</td>
                  {r.shared.map((k) => <td key={k}>{fmtNum(Number(row.values[k]), lang)}</td>)}
                  {row.tables.map((x) => <td key={x.table} className={`cp-cell ${x.status}`} title={cellTitle(t, x, lang)}>
                    {x.status === "pass" ? fmtNum(x.score, lang, 4) : x.status === "not_run" ? t("cpNotRun") : t("cpFails")}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="cp-aside">
          <SpaceView axes={r.shared} points={points} best={best?.values} />
          {pinnedRow && <RunsOf row={pinnedRow} />}
        </div>
      </div>
    </div>
  );
}

function cellTitle(t: TFn, x: CommonRow["tables"][number], lang: "en" | "he"): string {
  if (x.status === "pass") return [x.local && fmtVals(x.local, lang), x.worst && t("cpWorstAt", { s: fmtVals(x.worst, lang) })].filter(Boolean).join(" · ");
  if (!x.failed) return "";
  const why = x.failed.constraint === "not run" ? t("cpNotRun") : x.failed.before ? t("cpBefore", { c: x.failed.before })
    : x.failed.no_value ? t("cpNoValue", { c: x.failed.no_value }) : x.failed.by !== null ? t("cpFailedBy", { c: x.failed.constraint, by: fmtNum(x.failed.by, lang) }) : x.failed.constraint;
  return x.failed.scenario ? `${why} ${t("cpAt", { s: fmtVals(x.failed.scenario, lang) })}` : why;
}

/** The runs of the opened value, table by table - the deciding scenario's run marked. */
function RunsOf({ row }: { row: CommonRow }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const [runs, setRuns] = useState<{ table: string; columns: string[]; rows: (number | string | null)[][] }[]>([]);
  useEffect(() => {
    let live = true;
    Promise.all(row.tables.filter((x) => x.runs.length).map((x) => studyApi.runs(reqOf(), x.table, x.runs)))
      .then((r) => { if (live) setRuns(r); }).catch(() => {});
    return () => { live = false; };
  }, [row]);
  return (
    <section className="cp-runs" aria-label={t("cpRunsOf", { v: fmtVals(row.values, lang) })}>
      <h3>{t("cpRunsOf", { v: fmtVals(row.values, lang) })}</h3>
      {runs.map((r) => {
        const tr = row.tables.find((x) => x.table === r.table);
        const mark = (vals: (number | string | null)[]) => !!tr?.worst && Object.entries(tr.worst).every(([k, v]) => vals[r.columns.indexOf(k)] === v)
          && (!tr.local || Object.entries(tr.local).every(([k, v]) => vals[r.columns.indexOf(k)] === v));
        return (
          <div key={r.table} className="cp-runs-table">
            <b>{r.table}</b> <span className={`cp-cell ${tr?.status}`}>{tr ? cellTitle(t, tr, lang) : ""}</span>
            <div className="cp-rank-wrap"><table className="sw-table">
              <thead><tr>{r.columns.map((c) => <th key={c}><bdi>{c}</bdi></th>)}</tr></thead>
              <tbody>{r.rows.map((v, i) => <tr key={i} className={mark(v) ? "cp-deciding" : ""}>{v.map((x, j) => <td key={j}>{typeof x === "number" ? fmtNum(x, lang) : x}</td>)}</tr>)}</tbody>
            </table></div>
          </div>
        );
      })}
    </section>
  );
}
