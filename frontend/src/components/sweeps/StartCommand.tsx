/* H1 / D5 (owner, 2026-12-23: "what do I type, which command?"): a line that works, pasted as it is typed in a terminal,
   answered by a table - you wrote / I understood / in every run - each row correctable; the reading is the server's
   (svcore/command_reader.py). *Continue* waits for what is open and says what; it makes the study, or writes how the
   open one runs (`into`: one Undo). */
import { marked } from "../../i18n/drawn";
import { useState } from "react";
import { pickPath } from "../../store";
import { useT, type TFn, type TKey } from "../../i18n";
import { helpApi, type Correction, type ReadCommand, type Understood } from "../../sweeps/helpApi";
import { saidText } from "../../sweeps/helpText";
import { useLate } from "../../sweeps/useHelp";
import { editStudy, startFromStudy } from "../../sweeps/studyStore";
import { planColumns, type PlanRole } from "../../sweeps/setup";
import { notify, notifyError } from "../../sweeps/notify";
import type { Study } from "../../sweeps/studyTypes";
import { ReadLine } from "./FieldHelp";
import { InputAnswer, OpenLine } from "./StartInputs";
import { OPEN_WORDS, openOf, wireAnswers, type Answer, type LineState } from "../../sweeps/startLine";

const INPUTS = new Set<PlanRole>(["param", "option", "hold", "assume"]);
const corrections = (s: LineState): Correction[] => [...Object.values(s.fixes), ...(s.folder ? [{ program_folder: s.folder }] : [])];

export default function LineRead({ text, state, setState, into, onDone }: { text: string; state: LineState; setState: (s: LineState) => void; into?: Study; onDone: () => void }) {
  const t = useT();
  const [busy, setBusy] = useState(false), [refused, setRefused] = useState("");
  const [shown, setShown] = useState<ReadCommand | null>(null);
  const fixes = corrections(state);
  // the program is looked for where the open study runs it
  const folder = into?.launcher?.workdir?.folder ?? "";
  const got = useLate(JSON.stringify([text, fixes]), text, (v) => helpApi.readCommand({ text: v, corrections: fixes, folder }));
  if (got && got !== shown) setShown(got);
  const r = got ?? shown;                      // the last answer stays on screen until the next one is here
  if (!r) return <p className="hint">{t("ssReading")}</p>;
  if (r.error) return <ReadLine said={r.error} />;
  const { answers } = state, names = r.columns.map((c) => c.name);
  const say = (name: string, a: Answer) => setState({ ...state, answers: { ...answers, [name]: a } });
  // over an open study: its own inputs stay as they are there; one the line does not send is asked about
  const mine = into ? planColumns(into).filter((c) => INPUTS.has(c.role)) : [];
  const asStudy = (n: string) => (answers[n] ? undefined : mine.find((c) => c.name === n));
  // a line with the app's own {{param_pairs}} sends every input of the study; one of the program's own pairs, those too once it is written
  const all = r.command.some((w) => /\{\{\s*(param_pairs|params_file|params_files|envelope)\s*\}\}/.test(w));
  const lost = all && !names.length ? [] : mine.filter((c) => !names.includes(c.name));
  const openNames = names.filter((n) => !asStudy(n) && openOf(n, answers[n], true));
  const openLost = lost.filter((c) => !state.lost?.[c.name]);
  const nowhere = !r.program.found && !state.later;
  const open = [...openNames.map((n) => t(OPEN_WORDS[openOf(n, answers[n], true) || "kind"], { name: marked`\u2068${n}\u2069` })), ...openLost.map((c) => t("ssOpenLost", { name: marked`\u2068${c.name}\u2069` })), ...(nowhere ? [t("ssOpenFolder")] : [])];
  // the file as the line has it (`bin/Program`), from the folder it is typed in
  const programFile = r.program.words.flatMap((w) => w.split(" ")).find((w) => w.replace(/\\/g, "/").endsWith(r.program.name)) ?? r.program.name;
  const chooseFolder = async () => {
    const p = await pickPath({ mode: "folder", title: t("ssChooseFolder"), lookFor: programFile.replace(/^(\.[\\/])+/, ""), ...(state.folder ? { startIn: state.folder } : {}) });
    if (p) setState({ ...state, folder: p, later: false });
  };
  const go = async () => {
    setBusy(true); setRefused("");
    try {
      const made = await helpApi.readCommand({ text, corrections: fixes, folder, answers: wireAnswers(names, answers), ...(into ? { study: into } : {}) });
      if (made.refused || made.error || !made.study) { setRefused(made.refused ? saidText(t, "edit", made.refused) : made.error ? saidText(t, "command", made.error) : ""); return; }
      if (into) {
        const out = lost.filter((c) => state.lost?.[c.name] === "out").map((c) => c.name), kept = lost.filter((c) => !out.includes(c.name)).map((c) => c.name);
        const done = out.length ? await helpApi.edit({ study: made.study, edits: out.map((name) => ({ do: "remove", name })) }) : null;
        if (done?.refused) { setRefused(saidText(t, "edit", done.refused)); return; }
        editStudy(() => done?.study ?? made.study!);
        notify(`${t("ssIntoDone")}${kept.length && !all ? ` ${t("ssIntoKept", { names: marked`\u2068${kept.join(", ")}\u2069` })}` : ""}`, "info", 12000);
      } else startFromStudy(made.study);
      onDone();
    } catch (e) { notifyError(e); } finally { setBusy(false); }
  };
  const unsureOf = (i: number) => r.unsure.filter((u) => u.i === i);
  const whole = r.unsure.filter((u) => u.i === null || !r.understood.some((x) => x.i === u.i));
  return (
    <div className="ss-read" data-ready={open.length ? undefined : "1"}>
      <table className="ss-table">
        <thead><tr><th>{t("ssColWrote")}</th><th>{t("ssColUnder")}</th><th>{t("ssColRuns")}</th></tr></thead>
        <tbody>
          {r.understood.map((u) => {
            const col = u.meaning === "input" ? r.columns.find((c) => c.i === u.i) : undefined, odd = unsureOf(u.i);
            const asks = !!col && !asStudy(col.name) && !!openOf(col.name, answers[col.name], true), was = col && asStudy(col.name);
            return (
              <tr key={u.i} data-i={u.i} data-means={u.meaning} className={odd.length ? "unsure" : asks ? "asks" : undefined}>
                <td><code dir="ltr">{u.typed}</code></td>
                <td>
                  <Means t={t} u={u} onFix={(c) => setState({ ...state, fixes: { ...state.fixes, [u.i]: { ...state.fixes[u.i], i: u.i, ...c } } })} />
                  {odd.map((s) => <ReadLine key={s.code} said={s} />)}
                </td>
                <td>{was ? <span className="hint" data-as-study={was.name}>{was.text ? t("ssAsStudy", { values: marked`\u2066${was.text}\u2069` }) : t("ssAsStudyNone")}</span> : col ? <InputAnswer name={col.name} value={String(col.value ?? "")} answer={answers[col.name]} onAnswer={(a) => say(col.name, a)} now={asks} first={col.name === openNames[0]} />
                  : t(`hx_changes_${u.changes}` as TKey)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      {whole.map((s) => <ReadLine key={s.code} said={s} />)}
      {lost.map((c) => <div key={c.name} className="ss-lost-row" data-lost={c.name}>
        <span>{t("ssLost", { name: marked`\u2068${c.name}\u2069` })}{into?.history?.length ? ` ${t("ssLostRounds")}` : ""}</span>
        <span className="seg" role="group">{([["out", "ssLostOut"], ["keep", "ssLostKeep"]] as const).map(([k, w]) => <button key={k} type="button" className={`btn sm${state.lost?.[c.name] === k ? " on" : ""}`} data-lost-do={k}
          aria-pressed={state.lost?.[c.name] === k} onClick={() => setState({ ...state, lost: { ...state.lost, [c.name]: k } })}>{t(w)}</button>)}</span></div>)}
      <div className="ss-where" data-found={r.program.found ? "1" : "0"}>
        {r.program.found ? <span className="ss-found">✓ {r.program.path ? t("ssFound", { path: marked`\u2066${r.program.path}\u2069` }) : t("ssFoundName", { program: marked`\u2066${r.program.name}\u2069` })}</span>
          : state.later ? <span className="hint">{t("ssNotHereSaid")}</span>
            : <span className="ss-lost">{r.program.folder ? t("ssNotThere", { program: marked`\u2066${r.program.name}\u2069`, folder: r.program.folder })
              : t("hx_command_program_folder", { program: marked`\u2066${r.program.name}\u2069` })}</span>}
        {!r.program.found && <button type="button" className="btn outline sm ss-folder" onClick={() => { void chooseFolder(); }}>{t("ssChooseFolder")}</button>}
        {nowhere && <button type="button" className="linklike ss-later" onClick={() => setState({ ...state, later: true })}>{t("ssNotHere")}</button>}
      </div>
      {refused && <p className="rl error" role="alert">{refused}</p>}
      <div className="ss-go-row">
        <button type="button" className="btn primary ss-go" disabled={busy || !got || open.length > 0} onClick={() => { void go(); }}>{t(into ? "ssIntoGo" : "ssContinue")}</button>
        <OpenLine open={open} />
        {openNames.length > 1 && <button type="button" className="linklike ss-keep-rest" onClick={() => setState({ ...state, answers: { ...answers,
          ...Object.fromEntries(openNames.filter((n) => !answers[n]?.values?.trim()).map((n) => [n, { kind: "stays" as const }])) } })}>{t("ssKeepRest")}</button>}
      </div>
    </div>
  );
}

/** What a row was understood as: a list to correct it where it can be something else, and a name for an input that has none. */
function Means({ t, u, onFix }: { t: TFn; u: Understood; onFix: (c: Correction) => void }) {
  const name = String(u.args?.name ?? ""), file = String(u.args?.file ?? "");
  const words = file ? t("ssInFile", { file: marked`\u2066${file}\u2069` }) : u.meaning === "input" ? t("ssPick_input") : t(`hx_means_${u.meaning}` as TKey, { name,
    first: marked`\u2066${String(u.args?.first ?? "stat/round_1")}\u2069`, second: marked`\u2066${String(u.args?.second ?? "stat/round_2")}\u2069` });
  if (u.can.length < 2) return <>{words}</>;
  const bare = u.meaning === "input" && !u.typed.includes(name);          // a number that stood alone: it has no name yet
  return (
    <span className="ss-means">
      <select value={u.meaning} aria-label={t("ssMeansFor", { typed: u.typed })} onChange={(e) => onFix({ meaning: e.target.value })}>
        {[...new Set([u.meaning, ...u.can])].map((m) => <option key={m} value={m}>{t(`ssPick_${m}` as TKey)}</option>)}
      </select>
      {(bare || /^input_\d+$/.test(name)) && <input key={name} className="su-in ss-name" dir="ltr" defaultValue={/^input_\d+$/.test(name) ? "" : name} placeholder={name} aria-label={t("ssNameOf")}
        onBlur={(e) => { const n = e.target.value.trim(); if (n && n !== name) onFix({ meaning: "input", name: n }); }}
        onKeyDown={(e) => { if (e.key === "Enter") e.currentTarget.blur(); }} />}
    </span>
  );
}
