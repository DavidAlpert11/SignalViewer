/* SM-E3 (owner, 2026-12-22: "not only the command with the brackets - the full command of one run, to understand what is
   sent and to debug") / SWP-3 (2026-12-28: "the first line is the one one edits, and under it how a single run looks"): the
   command's line with its {{...}}, and under it the real line of the run selected in the table (launcher.commands_of).
   What a run tried apart from every round did: TryAnswer. */
import { joined, marked } from "../../i18n/drawn";
import { useEffect, useRef, useState } from "react";
import { useT, type TKey } from "../../i18n";
import { useApp } from "../../store";
import { Icon } from "../../icons";
import { copyText } from "../../errorReport";
import { notify, notifyError } from "../../sweeps/notify";
import { studyApi } from "../../sweeps/studyApi";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { useCommands } from "../../sweeps/commands";
import { restText, setRest, splitProgram, wholeCommand } from "../../sweeps/program";
import { addSeed, seedGiven, shownStudy } from "../../sweeps/commandPresets";
import { CommandText } from "./CommandText";
import { fixOnePlace, planGoal, runWhere, setResults, setSource, setSources } from "../../sweeps/setup";
import { newOutputs } from "../../sweeps/tried";
import { editBy, useCheck } from "../../sweeps/useHelp";
import { useSentRound, type View } from "../../sweeps/roundTable";
import type { TableState } from "./RunTable";
import { goFlow } from "../../sweeps/goFlow";
import { onlyWritten } from "../../sweeps/writtenRound";
import { Field } from "./Field";
import { FieldHelp, ReadLine } from "./FieldHelp";
import { CommandLine, FieldChecks } from "./CommandLine";
import { InsertRow } from "./CommandTools";
import type { CommandPreview as Preview, TryRun } from "../../sweeps/studyTypes";
import { Example } from "./Example";

type Part = Preview["runs"][number]["parts"][number];
/** the built-in placeholders with words of their own (suPart_<name>) */
const WORDS = new Set(["param_pairs", "param_count", "results_dir", "results_file", "run_index", "run_id", "seed", "mc_index", "mc_count", "round", "table", "round_dir", "study_dir", "study_cli", "params_file", "params_files", "envelope", "sim_exe"]);

/** The inputs no run is given that the study's check does not say; a Monte Carlo study's seed has its press. */
function Unsent({ names, k }: { names: string[]; k: number }) {
  const t = useT();
  const said = useCheck(k)?.checks.find((c) => c.code === "unsent")?.args?.columns;
  const mc = useStudyPanel((x) => x.study?.monte_carlo), fixed = useStudyPanel((x) => !!x.study && seedGiven(restText(x.study)));
  const rest = names.filter((n) => !Array.isArray(said) || !said.includes(n));
  const seed = !!mc && names.includes(mc.column ?? "seed");
  return <>
    {!!rest.length && <ReadLine said={{ code: "unsent", args: { columns: rest } }} area="check" />}
    {seed && <button type="button" className="btn outline sm su-add-seed" onClick={() => editStudy((x) => setRest(x, addSeed(restText(x))))}>{t(fixed ? "rxOwnSeed" : "rxAddSeed")}</button>}
  </>;
}

/** The line as it is started, three lines of it in sight (FIN-1 A10): `open` shows the whole; `onCut` says there is more.
 *  Without `open` the line has its own press for that. */
function Line({ className, open, onCut, children }: { className: string; open?: boolean; onCut?: (cut: boolean) => void; children: React.ReactNode }) {
  const t = useT();
  const box = useRef<HTMLElement>(null);
  const [own, setOwn] = useState(false), [cut, setCut] = useState(false);
  const all = open ?? own;
  useEffect(() => {
    const el = box.current;
    if (!el || all) return;
    const look = () => { const c = el.scrollHeight > el.clientHeight + 2; setCut(c); onCut?.(c); };
    look();
    const o = new ResizeObserver(look);
    o.observe(el);
    return () => o.disconnect();
  }, [children, all, onCut]);
  return <>
    <code ref={box} className={`${className}${all ? " all" : ""}`} dir="ltr" tabIndex={0}>{children}</code>
    {open === undefined && (cut || all) && <button type="button" className="linklike su-cmd-all" aria-expanded={all} onClick={() => setOwn(!all)}>{t(all ? "rxLess" : "rxAll")} {all ? "▴" : "▾"}</button>}
  </>;
}

/** SWP-4 (owner: "nowhere did I see how run 1 will look"): the line while the table has no run - values not typed yet are
 *  sample ones, and said; never a field, only a line to read and copy. */
function SampleLine({ k, copy }: { k: number; copy: (text: string) => void }) {
  const t = useT();
  const study = useStudyPanel((x) => x.study)!;
  const { p, error } = useCommands(true, k, undefined, shownStudy, true);
  const run = p?.runs[0];
  if (!run) return <p className="card-meta su-cmd-none">{error ? <bdi>{error}</bdi> : t("swReading")}</p>;
  const given = p.sampled ?? [], names = marked`\u2068${given.map((x) => x.name).join(", ")}\u2069`;
  const values = [...new Set(given.map((x) => x.value))];
  const label = p.no_columns ? t("rxForExampleNames") : !given.length ? t("rxForExampleRun")
    : t(given.length === 1 ? "rxForExample1" : "rxForExample", { c: names, v: values.join(", ") });
  return <>
    <span className="rn-becomes su-sample-label">{label}</span>
    <Line className="su-cmd su-sample"><CommandText text={run.command_text} dim={!splitProgram(study.launcher?.submit ?? []).program.length} /></Line>
    <button className="iconbtn sm su-cmd-copy" title={t("suCmdCopy")} aria-label={t("suCmdCopy")} onClick={() => copy(run.command_text)}><Icon.Copy width={13} height={13} /></button>
  </>;
}

/** The command: the line that is edited, and under it what the run selected in the table becomes -
 *  the real line as it is started, with what is wrong. *What each one became* opens the {{...}} and their values there.
 *  n: the run's number (undefined: the round's first); off: it is unticked; tag: what the runs were made of (asked again
 *  when it changes); say: why there is no run to show. */
export function CommandRow({ k, view, n, off, tag, say, none }: { k: number; view: View; n?: number; off?: boolean; tag: string; say?: string; none?: boolean }) {
  const t = useT();
  const study = useStudyPanel((x) => x.study)!;
  const { p, error, hasCmd } = useCommands(!say && !none, k, { view, run: n, tag });
  const caret = useRef<[number, number] | null>(null);
  const [parts, setParts] = useState(false);
  const [cut, setCut] = useState(false);                              // one press opens both: the whole line and its parts
  const where = runWhere(study);
  const run = p?.runs[0];
  const written = !!study.history?.some((r) => r.round === k && onlyWritten(r));
  const copy = async (text: string) => { if (await copyText(text)) notify(t("suCmdCopied")); };
  const word = (x: Part) => (x.column && x.name !== "seed" ? t("suPart_column", { n: x.name }) : WORDS.has(x.name) ? t(`suPart_${x.name}` as TKey) : "");
  const table = (list: Part[]) => (
    <table className="su-parts"><tbody>{list.map((x) => (
      <tr key={x.name} data-part={x.name}><th scope="row"><code dir="ltr">{`{{${x.name}}}`}</code></th>
        <td><code dir="ltr"><CommandText text={x.value} /></code><span className="hint">{word(x)}</span></td></tr>))}</tbody></table>);
  const rest = run?.parts.filter((x) => !x.used) ?? [];
  // (nothing after the program yet: the example's run is shown, and said as one)
  const bare = !restText(study);
  const there = hasCmd && !bare && !say && !none && !error && run;
  const label = !there ? "" : p && !p.per_run ? t("rxRoundBecomes") : t(view === "sent" ? "rxRunSent" : "rxBecomes", { n: String(run.run_index ?? n ?? 1) });
  return (
    <div className="rn-row rn-command su-cmds" data-runs={p?.runs.length ?? 0} data-run={run?.run_index ?? ""} data-view={view} role="group" aria-label={t("rnCmdTitle")}>
      <span className="rn-label">{t("rxCommand")} <FieldHelp field="command" onPut={(v) => editStudy((x) => wholeCommand(x, v))} /></span>
      <div className="rn-value">
        <CommandLine k={k} onCaret={(at) => { caret.current = at; }} />
        <InsertRow caret={() => caret.current} onCaret={(at) => { caret.current = at; }} />
        <div className="su-becomes">
          {there ? <>
            <span className="rn-becomes">{label}{(view === "sent" || off) && <span className="card-meta"> {t(view === "sent" ? (written ? "rxWasWritten" : "rxWasSent") : "rxNotTicked")}</span>}</span>
            <Line className={`su-cmd${off ? " off" : ""}`} open={parts} onCut={setCut}><CommandText text={run.command_text} /></Line>
            <button className="iconbtn sm su-cmd-copy" title={t("suCmdCopy")} aria-label={t("suCmdCopy")} onClick={() => { void copy(run.command_text); }}><Icon.Copy width={13} height={13} /></button>
            <button className="linklike su-parts-open" aria-expanded={parts} onClick={() => setParts(!parts)}>{t(cut ? "rxAllParts" : "rxParts")} {parts ? "▴" : "▾"}</button>
          </> : say ? <p className="card-meta su-cmd-none">{say}</p>
            : hasCmd && error ? <><p className="card-meta su-cmd-error" role="note"><bdi>{error}</bdi></p><SampleLine k={k} copy={(x) => { void copy(x); }} /></>
              : !hasCmd || none || bare ? <SampleLine k={k} copy={(x) => { void copy(x); }} />
                : <p className="card-meta su-cmd-none">{t("swReading")}</p>}
        </div>
        {there && p && <>
          {run.numbers && <div className="su-cmd-number"><span className="card-meta">{t("suNumIn", { k: run.numbers.key, f: marked`\u2068${run.numbers.file.startsWith(run.cwd) ? run.numbers.file.slice(run.cwd.length).replace(/^[\\/]/, "") : run.numbers.file}\u2069` })}</span>
            <code className="su-cmd" dir="ltr"><CommandText text={run.numbers.value} /></code></div>}
          {[...(p.program?.found === false ? [] : p.problems), ...p.warnings].map((x) => <p key={x} className="rl error su-cmd-problem" role="note"><bdi>{x}</bdi></p>)}
          {p.per_run && !!p.sources.length && !run.parts.some((x) => x.name === "param_pairs" && x.used)
            && <p className="rl error su-sources-nopairs" role="note">{t("suSourcesNoPairs")}</p>}
          {/* a scenario of one value the command leaves out (several: the study's check, with its fix) */}
          <Unsent k={k} names={p.unsent} />
          {p.sources.filter(badSource).map((f) => <p key={f.name} className="su-source-bad" role="note"><bdi>{f.name}</bdi>: <SourceSay f={f} /> <button className="linklike" onClick={() => goFlow("columns")}>{t("swStepColumns")} →</button></p>)}
        </>}
        <FieldChecks fields={["command"]} k={k} />
        {there && parts && <div className="su-parts-box"><p className="card-meta">{t("rxNames")}</p>
          {table(run.parts.filter((x) => x.used))}
          <p className="card-meta">{t("suCmdStart")}: <code dir="ltr">{run.cwd}</code></p>
          {where === "pc" && study.launcher?.submit?.some((a) => a.includes("{{params_file")) && <p className="card-meta">{t("suRunHint")}</p>}
          {!!rest.length && <details className="su-parts-more"><summary>{t("suPartsMore")}</summary>{table(rest)}</details>}</div>}
      </div>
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

/** RES-1: an output just taken from the tried run - its limit and *better* right there (the same edits as Columns). */
function AddedGood({ name }: { name: string }) {
  const t = useT();
  const study = useStudyPanel((x) => x.study);
  const [lim, setLim] = useState({ most: "", least: "" });
  const num = (v: string) => (v.trim() === "" || !Number.isFinite(Number(v)) ? null : Number(v));
  const limit = (key: "most" | "least", v: string) => {
    const now = { ...lim, [key]: v };
    setLim(now);
    void editBy([{ do: "limits", name, at_least: num(now.least), at_most: num(now.most) }]);
  };
  // (one result alone is kept as a goal of its own, not as a term of several: planGoal reads both)
  const terms = study ? planGoal(study).terms : [], mine = terms.find((x) => x.column === name)?.direction ?? "";
  const better = (d: string) => void editBy([{ do: "goal", terms: [...terms.filter((x) => x.column !== name), ...(d ? [{ column: name, direction: d }] : [])] }]);
  return (
    <p className="su-row su-added-good" data-added={name}><bdi dir="ltr"><b>{name}</b></bdi>
      <label>{t("rxAtLeast")} <Field num value={lim.least} label={`${name} ${t("rxAtLeast")}`} className="su-least" onDone={(v) => limit("least", v)} /></label>
      <label>{t("rxAtMost")} <Field num value={lim.most} label={`${name} ${t("rxAtMost")}`} className="su-most" onDone={(v) => limit("most", v)} /></label>
      <label>{t("rxBetter")} <select value={mine} onChange={(e) => better(e.target.value)}>
        <option value="">–</option><option value="min">{t("rxSmaller")}</option><option value="max">{t("rxLarger")}</option></select></label>
    </p>
  );
}

/** *Count it in round 1*, and taken back; the table then says what waits. */
function useCount(table: TableState): (id: string, on: boolean) => void {
  const path = useStudyPanel((x) => x.path);
  return (id, on) => { if (path) void studyApi.countTried(path, id, on).then(table.again).catch(notifyError); };
}

/** FIN-1 B2: the tried runs that count in the round to come, as the server knows them - after a reload too - each with its *Do not count it*; after *Save as*,
 *  that a run stayed with the study before and is run. but: the one said in the answer over it. */
export function TriedWaiting({ table, but }: { table: TableState; but?: string }) {
  const t = useT();
  const count = useCount(table);
  const all = (table.next.t?.tried ?? []).filter((x) => x.id !== but);
  if (!all.length) return null;
  return (
    <div className="su-tried su-waiting">{all.map((x) => <p key={x.id} data-run={x.run} data-stayed={x.stayed ? "1" : "0"}>{
      x.stayed ? t("ctStayed", { n: String(x.run), k: String(x.round) })
        : <>{t("ctWaits", { n: String(x.run), k: String(x.round) })}{" "}<button className="linklike su-count-off" onClick={() => count(x.id, false)}>{t("ctNot")}</button></>}</p>)}</div>
  );
}

/** SM-E4: what the tried run did - how it ended, the outputs it wrote that the study does not have yet (*Add them*), and,
 *  folded, what it printed and the rows the app read. */
export function TryAnswer({ r, at, table, onClose }: { r: TryRun; at: number; table: TableState; onClose: () => void }) {
  const t = useT();
  const lang = useApp((x) => x.lang);
  const study = useStudyPanel((x) => x.study);
  const ok = r.exit_code === 0;
  const s = String(r.seconds);
  const wrote = study && r.rows ? newOutputs(r, study) : [];
  const [added, setAdded] = useState("");
  const count = useCount(table);
  const counted = !!table.next.t?.tried?.some((x) => x.id === r.count?.id);
  // (its round went: there is nothing to say of it here any more)
  const last = useSentRound(), k = r.count?.round ?? 0;
  const open = k > last || !!study?.history?.some((h) => h.round === k && onlyWritten(h));
  const add = async () => { if (await editBy(wrote.map((c) => ({ do: "add", name: c.name, role: "output" })))) setAdded(wrote.map((c) => c.name).join(", ")); };
  return (
    <div className="su-tried" data-exit={r.exit_code} data-rows={r.rows} role="status">
      <div className="su-tried-head"><p className={ok ? "su-tried-ok" : "sw-error"}><b>{ok ? t("suTryOk", { s }) : r.timed_out ? t("suTryTime", { l: String(r.limit_s) }) : r.exit_code === 127 ? t("suTryStart") : t("suTryFail", { c: String(r.exit_code), s })}</b> <span className="card-meta su-tried-at">{t("rvRanAt", { at: new Date(at).toLocaleTimeString(lang === "he" ? "he" : "en-GB") })}</span></p>
        <button className="iconbtn sm su-tried-close" title={t("rxClose")} aria-label={t("rxClose")} onClick={onClose}><Icon.X width={12} height={12} /></button></div>
      {!!wrote.length && <p className="su-tried-new" data-n={wrote.length}>{t("rxWrote", { list: joined(wrote.map((c) => marked`\u2068${c.name} ${c.value}\u2069`), ", ") })}{" "}
        <button className="btn primary sm su-tried-add" title={t("rxAddThemTip")} onClick={() => { void add(); }}>{t("rxAddThem")}</button></p>}
      {!wrote.length && added && <><p className="su-tried-added">{t("rxAdded", { list: marked`\u2068${added}\u2069` })}</p>
        {added.split(", ").map((name) => <AddedGood key={name} name={name} />)}</>}
      {r.warnings?.filter((w) => w.code === "program_changed" && w.was_round).map((w) => <p key={w.code} className="rl warning su-tried-program" role="note">{t("tpProgramTry", { was_round: w.was_round! })}</p>)}
      {r.one_name && !study?.launcher?.submit?.some((a) => r.one_name!.fix.some((f) => f.arg === a)) && <p className="rl warning su-one-name">{t("rvOneName", { f: marked`\u2068${r.one_name.file}\u2069` })}{" "}
        <button className="btn primary sm rx-own-folder" title={t("rvOwnFolderTip", { put: r.one_name.fix[0].arg })} onClick={() => editStudy((x) => fixOnePlace(x, r.one_name!.fix))}>{t("rvOwnFolder")}</button></p>}
      {!r.matched && (r.elsewhere
        ? <p className="rl warning su-tried-elsewhere">{t("rvWroteTo", { d: marked`\u2068${r.elsewhere.folder}\u2069` })}{" "}
          <button className="btn primary sm rx-read-there" onClick={() => { editStudy((s) => setResults(s, { dir: r.elsewhere!.dir })); onClose(); notify(t("rvReadThereDone")); }}>{t("rvReadThere")}</button></p>
        : <p className="sw-error su-tried-none">{t("suTryNone", { p: marked`\u2068${r.pattern}\u2069`, d: marked`\u2068${r.results_dir}\u2069` })}</p>)}
      {!!r.missing_outputs.length && <p className="sw-error su-tried-noout">{t("suTryNoOut", { list: r.missing_outputs.join(", "), cols: r.columns.join(", ") })}</p>}
      {r.count && open && <p className="su-tried-count" data-counted={counted ? "1" : "0"}>{counted ? <>{t("ctCounted", { k: String(r.count.round) })}{" "}<button className="linklike su-count-off" onClick={() => count(r.count!.id, false)}>{t("ctNot")}</button></>
        : <button className="btn outline sm su-count" title={t("ctTip", { k: String(r.count.round) })} onClick={() => count(r.count!.id, true)}>{t("ctGo", { k: String(r.count.round) })}</button>}</p>}
      <details open={!ok || !r.matched}><summary className="card-meta">{r.matched ? t("suTryRead", { f: String(r.matched), r: String(r.rows) }) : t("suTryOut")}</summary>
        {!!r.rows && <div className="su-tried-rows" dir="ltr"><table><thead><tr>{r.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
          <tbody>{r.sample.map((row, i) => <tr key={i}>{row.map((v, j) => <td key={j}>{v ?? ""}</td>)}</tr>)}</tbody></table></div>}
        {!!r.files.length && <p>{t("suTryWrote", { list: marked`\u2068${r.files.join(", ")}\u2069` })}</p>}
        {r.output ? <><span>{t("suTryOut")}</span><pre dir="ltr">{r.output}</pre></> : <p className="hint">{t("suTryQuiet")}</p>}
      </details>
    </div>
  );
}
