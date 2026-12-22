/* SM-E3 (owner, 2026-12-22: "not only the command with the brackets - the full command of one run, to understand what is
   sent and to debug" ... "it is not clear what the brackets say ... or even try a single run"): under Run settings'
   command, the command of a real run as it would be started, what each {{...}} became in it, and *Try this one run* -
   started apart from every round (launcher.commands_of / try_run). */
import { useState } from "react";
import { useT, type TKey } from "../../i18n";
import { copyText } from "../../errorReport";
import { notify, notifyError } from "../../sweeps/notify";
import { studyApi } from "../../sweeps/studyApi";
import { editStudy, isUnsaved, useStudyPanel } from "../../sweeps/studyStore";
import { useCommands } from "../../sweeps/commands";
import { setSource, setSources } from "../../sweeps/setup";
import { goFlow } from "../../sweeps/goFlow";
import { Field } from "./Field";
import { saveStudyDialog } from "./StudyPanel";
import type { CommandPreview as Preview, TryRun } from "../../sweeps/studyTypes";

type Part = Preview["runs"][number]["parts"][number];
/** the built-in placeholders with words of their own (suPart_<name>) */
const WORDS = new Set(["param_pairs", "param_count", "results_dir", "results_file", "run_index", "run_id", "seed", "mc_index", "mc_count", "round", "table", "round_dir", "study_dir", "study_cli", "params_file", "params_files", "envelope", "sim_exe"]);

export function CommandPreview({ k }: { k?: number }) {
  const t = useT();
  const path = useStudyPanel((x) => x.path);
  const [at, setAt] = useState(0);
  const [busy, setBusy] = useState(false);
  const [tried, setTried] = useState<{ key: string; r: TryRun } | null>(null);
  const { key, p, error, hasCmd } = useCommands(true, k);
  if (!hasCmd) return null;
  const run = p?.runs[Math.min(at, p.runs.length - 1)];
  const copy = async (text: string) => { if (await copyText(text)) notify(t("suCmdCopied")); };
  const tryIt = async () => {
    if (!run) return;
    if (!path || isUnsaved()) { if (!(await saveStudyDialog(t))) return; }
    const saved = useStudyPanel.getState().path;
    if (!saved) return;
    setBusy(true); setTried(null);
    try { setTried({ key, r: await studyApi.tryRun(saved, run.run_id) }); } catch (e) { notifyError(e); } finally { setBusy(false); }
  };
  const word = (x: Part) => (x.column && x.name !== "seed" ? t("suPart_column", { n: x.name }) : WORDS.has(x.name) ? t(`suPart_${x.name}` as TKey) : "");
  const table = (list: Part[]) => (
    <table className="su-parts"><tbody>{list.map((x) => (
      <tr key={x.name} data-part={x.name}><th scope="row"><code dir="ltr">{`{{${x.name}}}`}</code></th>
        <td><code dir="ltr">{x.value}</code><span className="hint">{word(x)}</span></td></tr>))}</tbody></table>);
  const rest = run?.parts.filter((x) => !x.used) ?? [];
  return (
    <div className="su-cmds" data-runs={p?.runs.length ?? 0}>
      <span className="card-meta">{t(p && !p.per_run ? "suCmdTitleRound" : "suCmdTitle")}</span>
      {error && <p className="card-meta sw-error su-cmd-error" role="note"><bdi>{error}</bdi></p>}
      {run && p && <>
        {p.runs.length > 1 && <div className="seg su-cmd-runs" role="group" aria-label={t("suCmdTitle")}>
          {p.runs.map((r, i) => <button key={r.run_id} className={r === run ? "on" : ""} aria-pressed={r === run} onClick={() => { setAt(i); setTried(null); }}>{t("suCmdRun", { n: String(r.run_index ?? i + 1) })}</button>)}
        </div>}
        <code className="su-cmd" dir="ltr">{run.command_text}</code>
        {run.numbers && <div className="su-cmd-number"><span className="card-meta">{t("suNumIn", { k: run.numbers.key, f: `\u2068${run.numbers.file.startsWith(run.cwd) ? run.numbers.file.slice(run.cwd.length).replace(/^[\\/]/, "") : run.numbers.file}\u2069` })}</span>
          <code className="su-cmd" dir="ltr">{run.numbers.value}</code></div>}
        <div className="su-cmd-acts">
          <button className="btn outline sm su-try" disabled={busy} title={t("suTryTip")} onClick={() => { void tryIt(); }}>{t(busy ? "suTryBusy" : "suTry")}</button>
          <button className="btn outline sm su-cmd-copy" onClick={() => { void copy(run.command_text); }}>{t("suCmdCopy")}</button>
        </div>
        {tried?.key === key && <TryAnswer r={tried.r} />}
        {!!p.unsent.length && <p className="card-meta sw-error su-cmd-unsent" role="note">{t("suCmdUnsent", { list: p.unsent.join(", ") })}</p>}
        {[...p.problems, ...p.warnings].map((x) => <p key={x} className="card-meta sw-error su-cmd-problem" role="note"><bdi>{x}</bdi></p>)}
        <details className="su-parts-box"><summary>{t("suPartsTitle")}</summary>
          <p className="card-meta">{t("suCmdStart")}: <code dir="ltr">{run.cwd}</code></p>
          {table(run.parts.filter((x) => x.used))}
          {!!rest.length && <details className="su-parts-more"><summary>{t("suPartsMore")}</summary>{table(rest)}</details>}
        </details>
        {p.per_run && !!p.sources.length && !run.parts.some((x) => x.name === "param_pairs" && x.used)
          && <p className="card-meta sw-error su-sources-nopairs" role="note">{t("suSourcesNoPairs")}</p>}
        {p.sources.filter(badSource).map((f) => <p key={f.name} className="su-source-bad" role="note"><bdi>{f.name}</bdi>: <SourceSay f={f} /> <button className="linklike" onClick={() => goFlow("columns")}>{t("swStepColumns")} →</button></p>)}
      </>}
    </div>
  );
}

type Source = Preview["sources"][number];
const badSource = (f: Source) => !f.exists || f.count === 0;

/** What the app found in a variable's file: its value there, or what is wrong. */
function SourceSay({ f }: { f: Source }) {
  const t = useT();
  return (
    <span className={`card-meta su-source-say${badSource(f) ? " sw-error" : ""}`} data-ok={badSource(f) ? "0" : "1"}>{
      !f.exists ? t("suSourceNoFile", { p: `\u2068${f.path}\u2069` })
        : f.count === 0 ? t("suSourceNoField", { n: `\u2068<${f.name}>\u2069` })
          : f.count === null ? t("suSourceThere")
            : `${t("suSourceNow", { v: `\u2068${f.value ?? ""}\u2069` })}${f.count > 1 ? ` ${t("suSourceMany", { c: String(f.count) })}` : ""}`}</span>
  );
}

/** SM-E8 / E14 (owner: "a file for each variable" ... "why not in Columns, where the variable is defined"): the cell of
 *  a variable in Columns - the file it is a field of, sent as `<file>:<name>`, and what the app found there. */
export function SourceCell({ name, all, found }: { name: string; all: string[]; found: Source[] }) {
  const t = useT();
  const src = useStudyPanel((x) => x.study?.launcher?.sources) ?? {};
  const f = found.find((x) => x.name === name && src[name]);
  const file = src[name] ?? "";
  return (
    <div className="su-source" data-source={name}>
      <Field num value={file} label={t("suSourceOf", { n: name })} className="su-source-file" ph="../model/config.xml" onDone={(v) => editStudy((x) => setSource(x, name, v))} />
      {f && <SourceSay f={f} />}
      {file && !all.every((c) => src[c] === file) && <button className="linklike su-source-all" title={t("suSourceAllTip")}
        onClick={() => editStudy((x) => setSources(x, all, file))}>{t("suSourceAll")}</button>}
    </div>
  );
}

/** SM-E4: what the tried run did - how it ended, what it printed, and what the app read from its results. */
function TryAnswer({ r }: { r: TryRun }) {
  const t = useT();
  const ok = r.exit_code === 0;
  const s = String(r.seconds);
  return (
    <div className="su-tried" data-exit={r.exit_code} data-rows={r.rows} role="status">
      <p className={ok ? "su-tried-ok" : "sw-error"}><b>{ok ? t("suTryOk", { s }) : r.timed_out ? t("suTryTime", { l: String(r.limit_s) }) : r.exit_code === 127 ? t("suTryStart") : t("suTryFail", { c: String(r.exit_code), s })}</b></p>
      {r.matched ? <p>{t("suTryRead", { f: String(r.matched), r: String(r.rows) })}</p>
        : <p className="sw-error su-tried-none">{t("suTryNone", { p: `\u2068${r.pattern}\u2069`, d: `\u2068${r.results_dir}\u2069` })}</p>}
      {!!r.missing_outputs.length && <p className="sw-error su-tried-noout">{t("suTryNoOut", { list: r.missing_outputs.join(", "), cols: r.columns.join(", ") })}</p>}
      {!!r.rows && <div className="su-tried-rows" dir="ltr"><table><thead><tr>{r.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
        <tbody>{r.sample.map((row, i) => <tr key={i}>{row.map((v, j) => <td key={j}>{v ?? ""}</td>)}</tr>)}</tbody></table></div>}
      {!!r.files.length && <p>{t("suTryWrote", { list: `\u2068${r.files.join(", ")}\u2069` })}</p>}
      {r.output ? <><span>{t("suTryOut")}</span><pre dir="ltr">{r.output}</pre></> : <p className="hint">{t("suTryQuiet")}</p>}
    </div>
  );
}
