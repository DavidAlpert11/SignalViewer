/* SM-E3 (owner, 2026-12-22: "not only the command with the brackets - the full command of one run, to understand what is
   sent and to debug" ... "it is not clear what the brackets say ... or even try a single run") / RN-2 (2026-12-23: "after
   I typed the run command I did not see how it would look"): under the table of the round's runs, always - the command
   of the row selected as it is started (launcher.commands_of), what each {{...}} became in it, and what a run tried
   apart from every round did. Something missing or wrong: said here, in words. */
import { useT, type TKey } from "../../i18n";
import { copyText } from "../../errorReport";
import { notify } from "../../sweeps/notify";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { useCommands } from "../../sweeps/commands";
import { toRunField } from "../../sweeps/folds";
import { setSource, setSources } from "../../sweeps/setup";
import type { View } from "../../sweeps/roundTable";
import { goFlow } from "../../sweeps/goFlow";
import { Field } from "./Field";
import type { CommandPreview as Preview, TryRun } from "../../sweeps/studyTypes";

type Part = Preview["runs"][number]["parts"][number];
/** the built-in placeholders with words of their own (suPart_<name>) */
const WORDS = new Set(["param_pairs", "param_count", "results_dir", "results_file", "run_index", "run_id", "seed", "mc_index", "mc_count", "round", "table", "round_dir", "study_dir", "study_cli", "params_file", "params_files", "envelope", "sim_exe"]);

/** n: the run's number (undefined: the round's first); off: it is unticked; tag: what the runs were made of (asked again
 *  when it changes); say: why there is no run to show. */
export function CommandPreview({ k, view, n, off, tag, say, tried }: { k: number; view: View; n?: number; off?: boolean; tag: string; say?: string; tried: TryRun | null }) {
  const t = useT();
  const { p, error, hasCmd } = useCommands(!say, k, { view, run: n, tag });
  const run = p?.runs[0];
  const copy = async (text: string) => { if (await copyText(text)) notify(t("suCmdCopied")); };
  const word = (x: Part) => (x.column && x.name !== "seed" ? t("suPart_column", { n: x.name }) : WORDS.has(x.name) ? t(`suPart_${x.name}` as TKey) : "");
  const table = (list: Part[]) => (
    <table className="su-parts"><tbody>{list.map((x) => (
      <tr key={x.name} data-part={x.name}><th scope="row"><code dir="ltr">{`{{${x.name}}}`}</code></th>
        <td><code dir="ltr">{x.value}</code><span className="hint">{word(x)}</span></td></tr>))}</tbody></table>);
  const rest = run?.parts.filter((x) => !x.used) ?? [];
  const title = !hasCmd || !run ? t("rnCmdTitle") : p && !p.per_run ? t("suCmdTitleRound")
    : t(view === "sent" ? "rnCmdSent" : off ? "rnCmdOff" : "rnCmdRun", { n: String(run.run_index ?? n ?? 1) });
  return (
    <section className="su-cmds" data-runs={p?.runs.length ?? 0} data-run={run?.run_index ?? ""} aria-label={t("rnCmdTitle")}>
      <div className="su-cmds-head"><b>{title}</b>
        {run && <button className="btn outline sm su-cmd-copy" onClick={() => { void copy(run.command_text); }}>{t("suCmdCopy")}</button>}</div>
      {!hasCmd ? <p className="card-meta su-cmd-none">{t("rnCmdNone")} <button className="linklike" onClick={() => toRunField(".su-program")}>{t("rnCmdNoneGo")}</button></p>
        : say ? <p className="card-meta su-cmd-none">{say}</p>
          : error ? <p className="card-meta su-cmd-error" role="note"><bdi>{error}</bdi></p>
            : !run && <p className="card-meta su-cmd-none">{t("swReading")}</p>}
      {hasCmd && !say && !error && run && p && <>
        <code className={`su-cmd${off ? " off" : ""}`} dir="ltr">{run.command_text}</code>
        {run.numbers && <div className="su-cmd-number"><span className="card-meta">{t("suNumIn", { k: run.numbers.key, f: `\u2068${run.numbers.file.startsWith(run.cwd) ? run.numbers.file.slice(run.cwd.length).replace(/^[\\/]/, "") : run.numbers.file}\u2069` })}</span>
          <code className="su-cmd" dir="ltr">{run.numbers.value}</code></div>}
        {!!p.unsent.length && <p className="card-meta sw-error su-cmd-unsent" role="note">{t("suCmdUnsent", { list: p.unsent.join(", ") })}</p>}
        {[...p.problems, ...p.warnings].map((x) => <p key={x} className="card-meta sw-error su-cmd-problem" role="note"><bdi>{x}</bdi></p>)}
        {p.per_run && !!p.sources.length && !run.parts.some((x) => x.name === "param_pairs" && x.used)
          && <p className="card-meta sw-error su-sources-nopairs" role="note">{t("suSourcesNoPairs")}</p>}
        {p.sources.filter(badSource).map((f) => <p key={f.name} className="su-source-bad" role="note"><bdi>{f.name}</bdi>: <SourceSay f={f} /> <button className="linklike" onClick={() => goFlow("columns")}>{t("swStepColumns")} →</button></p>)}
        <details className="su-parts-box"><summary>{t("suPartsTitle")}</summary>
          <p className="card-meta">{t("suCmdStart")}: <code dir="ltr">{run.cwd}</code></p>
          {table(run.parts.filter((x) => x.used))}
          {!!rest.length && <details className="su-parts-more"><summary>{t("suPartsMore")}</summary>{table(rest)}</details>}
        </details>
      </>}
      {tried && <TryAnswer r={tried} />}
    </section>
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
