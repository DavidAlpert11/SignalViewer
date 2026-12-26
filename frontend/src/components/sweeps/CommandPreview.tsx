/* SM-E3 (owner, 2026-12-22: "not only the command with the brackets - the full command of one run, to understand what is
   sent and to debug" ... "it is not clear what the brackets say ... or even try a single run") / R (2026-12-23: "the {{...}}
   come first and the real line last"): the real line of the run selected in the table (launcher.commands_of), in sight;
   the {{...}} it is made from only behind *Edit the command*. What a run tried apart from every round did: TryAnswer. */
import { joined, marked } from "../../i18n/drawn";
import { useEffect, useRef, useState } from "react";
import { useT, type TKey } from "../../i18n";
import { useApp } from "../../store";
import { Icon } from "../../icons";
import { copyText } from "../../errorReport";
import { notify } from "../../sweeps/notify";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { useSweeps } from "../../sweeps/state";
import { useCommands } from "../../sweeps/commands";
import { restText, setRest, wholeCommand } from "../../sweeps/program";
import { runWhere, setResults, setSource, setSources } from "../../sweeps/setup";
import { newOutputs } from "../../sweeps/tried";
import { editBy, useCheck } from "../../sweeps/useHelp";
import { fixCheck } from "../../sweeps/fixCheck";
import type { View } from "../../sweeps/roundTable";
import { goFlow } from "../../sweeps/goFlow";
import { onlyWritten } from "../../sweeps/writtenRound";
import { Field } from "./Field";
import { FieldHelp, ReadLine } from "./FieldHelp";
import { CommandField } from "./CommandField";
import { CommandTools } from "./CommandTools";
import type { CommandPreview as Preview, TryRun } from "../../sweeps/studyTypes";
import { Example } from "./Example";

type Part = Preview["runs"][number]["parts"][number];
/** the built-in placeholders with words of their own (suPart_<name>) */
const WORDS = new Set(["param_pairs", "param_count", "results_dir", "results_file", "run_index", "run_id", "seed", "mc_index", "mc_count", "round", "table", "round_dir", "study_dir", "study_cli", "params_file", "params_files", "envelope", "sim_exe"]);

/** What the server's checks say about these fields of the Run screen, each at its place with its fix (D4). What is only
 *  missing yet is said above the round's button, not here in red before a word is typed. */
const MISSING = new Set(["no_command", "no_inputs", "no_values"]);
export function FieldChecks({ fields, k }: { fields: string[]; k: number }) {
  const checks = useCheck(k)?.checks ?? [];
  return <>{checks.filter((c) => c.level !== "info" && c.where?.field && fields.includes(c.where.field) && !MISSING.has(c.code))
    .map((c) => <ReadLine key={c.code} check={c} onFix={(x, choice) => { void fixCheck(x, choice); }} />)}</>;
}
function Unsent({ names, k }: { names: string[]; k: number }) {
  const said = useCheck(k)?.checks.find((c) => c.code === "unsent")?.args?.columns;
  const rest = names.filter((n) => !Array.isArray(said) || !said.includes(n));
  return rest.length ? <ReadLine said={{ code: "unsent", args: { columns: rest } }} area="check" /> : null;
}

/** The command's row: the whole command of the run selected in the table, as it is started. *Edit the command* opens the
 *  line it is made from - the {{...}}, their helpers, and what each became in this run.
 *  n: the run's number (undefined: the round's first); off: it is unticked; tag: what the runs were made of (asked again
 *  when it changes); say: why there is no run to show. */
export function CommandRow({ k, view, n, off, tag, say }: { k: number; view: View; n?: number; off?: boolean; tag: string; say?: string }) {
  const t = useT();
  const study = useStudyPanel((x) => x.study)!;
  const { p, error, hasCmd } = useCommands(!say, k, { view, run: n, tag });
  const caret = useRef<[number, number] | null>(null);
  const typed = restText(study), where = runWhere(study);
  const [wanted, setWanted] = useState(false);
  const editing = wanted || !typed;                    // nothing after the program yet: the field is what is needed
  const run = p?.runs[0];
  const written = !!study.history?.some((r) => r.round === k && onlyWritten(r));
  const copy = async (text: string) => { if (await copyText(text)) notify(t("suCmdCopied")); };
  const word = (x: Part) => (x.column && x.name !== "seed" ? t("suPart_column", { n: x.name }) : WORDS.has(x.name) ? t(`suPart_${x.name}` as TKey) : "");
  const table = (list: Part[]) => (
    <table className="su-parts"><tbody>{list.map((x) => (
      <tr key={x.name} data-part={x.name}><th scope="row"><code dir="ltr">{`{{${x.name}}}`}</code></th>
        <td><code dir="ltr">{x.value}</code><span className="hint">{word(x)}</span></td></tr>))}</tbody></table>);
  const rest = run?.parts.filter((x) => !x.used) ?? [];
  const there = hasCmd && !say && !error && run;
  const label = !there ? t("rxCommand") : p && !p.per_run ? t("rxRoundCommand") : t("rxRun", { n: String(run.run_index ?? n ?? 1) });
  return (
    <div className="rn-row rn-command su-cmds" data-runs={p?.runs.length ?? 0} data-run={run?.run_index ?? ""} data-view={view} role="group" aria-label={t("rnCmdTitle")}>
      <span className="rn-label">{label} <FieldHelp field="command" onPut={(v) => { editStudy((x) => wholeCommand(x, v)); setWanted(true); }} />
        {there && (view === "sent" || off) && <span className="card-meta">{t(view === "sent" ? (written ? "rxWasWritten" : "rxWasSent") : "rxNotTicked")}</span>}</span>
      <div className="rn-value">
        {!hasCmd ? <p className="card-meta su-cmd-none">{t("rnCmdNone")} <button className="btn outline sm su-paste" onClick={() => useSweeps.setState({ pasteOpen: true })}>{t("rxPasteLine")}</button></p>
          : say ? <p className="card-meta su-cmd-none">{say}</p>
            : error ? <p className="card-meta su-cmd-error" role="note"><bdi>{error}</bdi></p>
              : !run && <p className="card-meta su-cmd-none">{t("swReading")}</p>}
        {there && p && <>
          <code className={`su-cmd${off ? " off" : ""}`} dir="ltr" tabIndex={0}>{run.command_text}</code>
          {run.numbers && <div className="su-cmd-number"><span className="card-meta">{t("suNumIn", { k: run.numbers.key, f: marked`\u2068${run.numbers.file.startsWith(run.cwd) ? run.numbers.file.slice(run.cwd.length).replace(/^[\\/]/, "") : run.numbers.file}\u2069` })}</span>
            <code className="su-cmd" dir="ltr">{run.numbers.value}</code></div>}
          {[...(p.program?.found === false ? [] : p.problems), ...p.warnings].map((x) => <p key={x} className="rl error su-cmd-problem" role="note"><bdi>{x}</bdi></p>)}
          {p.per_run && !!p.sources.length && !run.parts.some((x) => x.name === "param_pairs" && x.used)
            && <p className="rl error su-sources-nopairs" role="note">{t("suSourcesNoPairs")}</p>}
          {/* a scenario of one value the command leaves out (several: the study's check, with its fix) */}
          <Unsent k={k} names={p.unsent} />
          {p.sources.filter(badSource).map((f) => <p key={f.name} className="su-source-bad" role="note"><bdi>{f.name}</bdi>: <SourceSay f={f} /> <button className="linklike" onClick={() => goFlow("columns")}>{t("swStepColumns")} →</button></p>)}
        </>}
        <FieldChecks fields={["command"]} k={k} />
        {editing && <div className="rn-edit-box">
          <CommandTools caret={() => caret.current} onCaret={(at) => { caret.current = at; }} />
          <CommandField onCaret={(at) => { caret.current = at; }} value={typed} label={t("rxCommand")}
            ex={where === "pc" ? "-o {{results_dir}} {{param_pairs}}" : "--list {{params_files}}"} onDone={(v) => editStudy((x) => setRest(x, v))} />
          {where === "pc" && study.launcher?.submit?.some((a) => a.includes("{{params_file")) && <p className="card-meta">{t("suRunHint")}</p>}
          {there && <div className="su-parts-box"><p className="card-meta">{t("rxNames")}</p>
            {table(run.parts.filter((x) => x.used))}
            <p className="card-meta">{t("suCmdStart")}: <code dir="ltr">{run.cwd}</code></p>
            {!!rest.length && <details className="su-parts-more"><summary>{t("suPartsMore")}</summary>{table(rest)}</details>}</div>}
        </div>}
      </div>
      <span className="rn-act">
        {!!typed && <button className="btn outline sm rn-edit" aria-expanded={editing} onClick={() => setWanted(!editing)}>{t(editing ? "rxEditDone" : "rxEdit")}</button>}
        {there && <button className="iconbtn sm su-cmd-copy" title={t("suCmdCopy")} aria-label={t("suCmdCopy")} onClick={() => { void copy(run.command_text); }}><Icon.Copy width={13} height={13} /></button>}
      </span>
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
      !f.exists ? t("suSourceNoFile", { p: marked`\u2068${f.path}\u2069` })
        : f.count === 0 ? t("suSourceNoField", { n: marked`\u2068<${f.name}>\u2069` })
          : f.count === null ? t("suSourceThere")
            : `${t("suSourceNow", { v: marked`\u2068${f.value ?? ""}\u2069` })}${f.count > 1 ? ` ${t("suSourceMany", { c: String(f.count) })}` : ""}`}</span>
  );
}

/** SM-E8 / E14 (owner: "a file for each variable" ... "why not in Columns, where the variable is defined"): the cell of
 *  a variable in Columns - the file it is a field of, sent as `<file>:<name>`, and what the app found there. */
export function SourceCell({ name, all, found, focus }: { name: string; all: string[]; found: Source[]; focus?: boolean }) {
  const t = useT();
  const src = useStudyPanel((x) => x.study?.launcher?.sources) ?? {};
  const f = found.find((x) => x.name === name && src[name]);
  const file = src[name] ?? "";
  const box = useRef<HTMLDivElement>(null);
  useEffect(() => { if (focus) box.current?.querySelector("input")?.focus(); }, [focus]);
  return (
    <div className="su-source" data-source={name} ref={box}>
      <Field num value={file} label={t("suSourceOf", { n: name })} className="su-source-file" onDone={(v) => editStudy((x) => setSource(x, name, v))} />
      <Example say="file" field="file" column={name} />
      {f && <SourceSay f={f} />}
      {file && !all.every((c) => src[c] === file) && <button className="linklike su-source-all" title={t("suSourceAllTip")}
        onClick={() => editStudy((x) => setSources(x, all, file))}>{t("suSourceAll")}</button>}
    </div>
  );
}

/** SM-E4: what the tried run did - how it ended, the outputs it wrote that the study does not have yet (*Add them*), and,
 *  folded, what it printed and the rows the app read. */
export function TryAnswer({ r, at, onClose }: { r: TryRun; at: number; onClose: () => void }) {
  const t = useT();
  const lang = useApp((x) => x.lang);
  const study = useStudyPanel((x) => x.study);
  const ok = r.exit_code === 0;
  const s = String(r.seconds);
  const wrote = study && r.rows ? newOutputs(r, study) : [];
  const [added, setAdded] = useState("");
  const add = async () => { if (await editBy(wrote.map((c) => ({ do: "add", name: c.name, role: "output" })))) setAdded(wrote.map((c) => c.name).join(", ")); };
  return (
    <div className="su-tried" data-exit={r.exit_code} data-rows={r.rows} role="status">
      <div className="su-tried-head"><p className={ok ? "su-tried-ok" : "sw-error"}><b>{ok ? t("suTryOk", { s }) : r.timed_out ? t("suTryTime", { l: String(r.limit_s) }) : r.exit_code === 127 ? t("suTryStart") : t("suTryFail", { c: String(r.exit_code), s })}</b> <span className="card-meta su-tried-at">{t("rvRanAt", { at: new Date(at).toLocaleTimeString(lang === "he" ? "he" : "en-GB") })}</span></p>
        <button className="iconbtn sm su-tried-close" title={t("rxClose")} aria-label={t("rxClose")} onClick={onClose}><Icon.X width={12} height={12} /></button></div>
      {!!wrote.length && <p className="su-tried-new" data-n={wrote.length}>{t("rxWrote", { list: joined(wrote.map((c) => marked`\u2068${c.name} ${c.value}\u2069`), ", ") })}{" "}
        <button className="btn primary sm su-tried-add" title={t("rxAddThemTip")} onClick={() => { void add(); }}>{t("rxAddThem")}</button></p>}
      {!wrote.length && added && <p className="su-tried-added">{t("rxAdded", { list: marked`\u2068${added}\u2069` })}</p>}
      {r.warnings?.filter((w) => w.code === "program_changed" && w.was_round).map((w) => <p key={w.code} className="rl warning su-tried-program" role="note">{t("tpProgramTry", { was_round: w.was_round! })}</p>)}
      {!r.matched && (r.elsewhere
        ? <p className="rl warning su-tried-elsewhere">{t("rvWroteTo", { d: marked`\u2068${r.elsewhere.folder}\u2069` })}{" "}
          <button className="btn primary sm rx-read-there" onClick={() => { editStudy((s) => setResults(s, { dir: r.elsewhere!.dir })); onClose(); notify(t("rvReadThereDone")); }}>{t("rvReadThere")}</button></p>
        : <p className="sw-error su-tried-none">{t("suTryNone", { p: marked`\u2068${r.pattern}\u2069`, d: marked`\u2068${r.results_dir}\u2069` })}</p>)}
      {!!r.missing_outputs.length && <p className="sw-error su-tried-noout">{t("suTryNoOut", { list: r.missing_outputs.join(", "), cols: r.columns.join(", ") })}</p>}
      <details open={!ok || !r.matched}><summary className="card-meta">{r.matched ? t("suTryRead", { f: String(r.matched), r: String(r.rows) }) : t("suTryOut")}</summary>
        {!!r.rows && <div className="su-tried-rows" dir="ltr"><table><thead><tr>{r.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
          <tbody>{r.sample.map((row, i) => <tr key={i}>{row.map((v, j) => <td key={j}>{v ?? ""}</td>)}</tr>)}</tbody></table></div>}
        {!!r.files.length && <p>{t("suTryWrote", { list: marked`\u2068${r.files.join(", ")}\u2069` })}</p>}
        {r.output ? <><span>{t("suTryOut")}</span><pre dir="ltr">{r.output}</pre></> : <p className="hint">{t("suTryQuiet")}</p>}
      </details>
    </div>
  );
}
