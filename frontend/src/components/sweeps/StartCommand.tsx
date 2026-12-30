/* H1 / D5 (owner, 2026-12-23: "what do I type, which command?") / ONE-1 (2026-12-30: "no need at all for the role of each
   variable here - only a line of how one of the runs will look"): a line that works, pasted as it is typed in a terminal.
   The server reads it (svcore/command_reader.py); here only the command it became and run 1 of it. The variables go to
   Columns with the value and the file the line has - their values and roles are given there, and nowhere else. A line read
   wrong is corrected in the line itself. *Continue* makes the study, or writes how the open one runs (`into`: one Undo). */
import { joined, marked } from "../../i18n/drawn";
import { useState } from "react";
import { pickPath } from "../../store";
import { useT } from "../../i18n";
import { helpApi, type ReadCommand } from "../../sweeps/helpApi";
import { saidText } from "../../sweeps/helpText";
import { studyApi } from "../../sweeps/studyApi";
import { useLate } from "../../sweeps/useHelp";
import { editStudy, startFromStudy } from "../../sweeps/studyStore";
import { planColumns, type PlanRole } from "../../sweeps/setup";
import { notify, notifyError } from "../../sweeps/notify";
import type { Study } from "../../sweeps/studyTypes";
import type { LineState } from "../../sweeps/startLine";
import { CommandText } from "./CommandText";
import { ReadLine } from "./FieldHelp";

const INPUTS = new Set<PlanRole>(["param", "option", "hold", "assume"]);
/** What was read of the line that is wrong, or would lose a run; the rest is seen in the line it became. */
const WRONG = new Set(["count_mismatch", "same_name", "app_name", "shell", "no_run_number", "no_results_folder"]);
const fileName = (p: string): string => p.split(/[\\/]/).pop() ?? p;

export default function LineRead({ text, state, setState, into, onDone }: { text: string; state: LineState; setState: (s: LineState) => void; into?: Study; onDone: () => void }) {
  const t = useT();
  const [busy, setBusy] = useState(false), [refused, setRefused] = useState("");
  const [shown, setShown] = useState<{ r: ReadCommand; run1: string } | null>(null);
  // the program is looked for where the open study runs it
  const ask = { text, corrections: state.folder ? [{ program_folder: state.folder }] : [], folder: into?.launcher?.workdir?.folder ?? "", answers: {}, ...(into ? { study: into } : {}) };
  const got = useLate(JSON.stringify([text, state.folder]), ask, async (q) => {
    const r = await helpApi.readCommand(q);
    const run = r.study ? await studyApi.commands({ study: r.study, fill: true }).catch(() => null) : null;
    return { r, run1: run?.runs[0]?.command_text ?? "" };
  });
  if (got && got !== shown) setShown(got);
  const now = got ?? shown;                    // the last answer stays on screen until the next one is here
  if (!now) return <p className="hint">{t("ssReading")}</p>;
  const { r, run1 } = now;
  if (r.error) return <ReadLine said={r.error} />;
  if (r.refused) return <p className="rl error" role="alert">{saidText(t, "edit", r.refused)}</p>;
  const names = r.columns.map((c) => c.name);
  // over an open study: its own inputs stay as they are there; one the line does not send is asked about
  const mine = into ? planColumns(into).filter((c) => INPUTS.has(c.role)) : [];
  const kept = names.filter((n) => mine.some((c) => c.name === n));
  // a line with the app's own {{param_pairs}} sends every input of the study; one of the program's own pairs, those too once it is written
  const all = r.command.some((w) => /\{\{\s*(param_pairs|params_file|params_files|envelope)\s*\}\}/.test(w));
  const lost = all && !names.length ? [] : mine.filter((c) => !names.includes(c.name));
  const open = lost.filter((c) => !state.lost?.[c.name]).map((c) => t("ssOpenLost", { name: marked`\u2068${c.name}\u2069` }));
  // the file as the line has it (`bin/Program`), from the folder it is typed in
  const programFile = r.program.words.flatMap((w) => w.split(" ")).find((w) => w.replace(/\\/g, "/").endsWith(r.program.name)) ?? r.program.name;
  const chooseFolder = async () => {
    const p = await pickPath({ mode: "folder", title: t("ssChooseFolder"), lookFor: programFile.replace(/^(\.[\\/])+/, ""), ...(state.folder ? { startIn: state.folder } : {}) });
    if (p) setState({ ...state, folder: p });
  };
  const go = async () => {
    if (!r.study) return;
    setBusy(true); setRefused("");
    try {
      if (into) {
        const out = lost.filter((c) => state.lost?.[c.name] === "out").map((c) => c.name), stay = lost.filter((c) => !out.includes(c.name)).map((c) => c.name);
        const done = out.length ? await helpApi.edit({ study: r.study, edits: out.map((name) => ({ do: "remove", name })) }) : null;
        if (done?.refused) { setRefused(saidText(t, "edit", done.refused)); return; }
        editStudy(() => done?.study ?? r.study!);
        notify(`${t("ssIntoDone")}${stay.length && !all ? ` ${t("ssIntoKept", { names: marked`\u2068${stay.join(", ")}\u2069` })}` : ""}`, "info", 12000);
      } else startFromStudy(r.study);
      onDone();
    } catch (e) { notifyError(e); } finally { setBusy(false); }
  };
  return (
    <div className="ss-read" data-ready={open.length ? undefined : "1"}>
      <b>{t("ssBuildLine")}</b>
      <pre className="ss-line-out" dir="ltr"><CommandText text={r.command_text} /></pre>
      {run1 && <><b>{t("ssBuildRun1")}</b><pre className="ss-run1" dir="ltr"><CommandText text={run1} /></pre></>}
      <p className="ss-vars" data-n={names.length}>{names.length
        ? t("ssVars", { list: joined(r.columns.map((c) => (c.file ? marked`\u2068${c.name}\u2069 (\u2068${fileName(c.file)}\u2069)` : marked`\u2068${c.name}\u2069`)), ", ") }) : t("ssVarsNone")}
        {!!kept.length && <> {t("ssVarsKept", { list: marked`\u2068${kept.join(", ")}\u2069` })}</>} <span className="hint">{t("ssVarsHow")}</span></p>
      {r.unsure.filter((u) => WRONG.has(u.code)).map((s) => <ReadLine key={`${s.code}${s.i}`} said={s} />)}
      {lost.map((c) => <div key={c.name} className="ss-lost-row" data-lost={c.name}>
        <span>{t("ssLost", { name: marked`\u2068${c.name}\u2069` })}{into?.history?.length ? ` ${t("ssLostRounds")}` : ""}</span>
        <span className="seg" role="group">{([["out", "ssLostOut"], ["keep", "ssLostKeep"]] as const).map(([k, w]) => <button key={k} type="button" className={`btn sm${state.lost?.[c.name] === k ? " on" : ""}`} data-lost-do={k}
          aria-pressed={state.lost?.[c.name] === k} onClick={() => setState({ ...state, lost: { ...state.lost, [c.name]: k } })}>{t(w)}</button>)}</span></div>)}
      <div className="ss-where" data-found={r.program.found ? "1" : "0"}>
        {r.program.found ? <span className="ss-found">✓ {r.program.path ? t("ssFound", { path: marked`\u2066${r.program.path}\u2069` }) : t("ssFoundName", { program: marked`\u2066${r.program.name}\u2069` })}</span>
          : <><span className="ss-lost">{r.program.folder ? t("ssNotThere", { program: marked`\u2066${r.program.name}\u2069`, folder: r.program.folder })
            : t("hx_command_program_folder", { program: marked`\u2066${r.program.name}\u2069` })}</span>
            <button type="button" className="btn outline sm ss-folder" onClick={() => { void chooseFolder(); }}>{t("ssChooseFolder")}</button></>}
      </div>
      {refused && <p className="rl error" role="alert">{refused}</p>}
      <div className="ss-go-row">
        <button type="button" className="btn primary ss-go" disabled={busy || !got || !r.study || open.length > 0} onClick={() => { void go(); }}>{t(into ? "ssIntoGo" : "ssContinue")}</button>
        <OpenLine open={open} />
      </div>
    </div>
  );
}

/** What the way on waits for, in one line beside it. */
export function OpenLine({ open }: { open: string[] }) {
  const t = useT();
  return open.length ? <span className="hint ss-open" role="status">{t("ssOpen")} {open.join(" · ")}</span> : null;
}
