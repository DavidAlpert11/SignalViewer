/* The command's line, always open (the owner, 2026-12-28): the program - its own field, found or not, with Browse - and
   what follows it, one line as it is read; what is wrong with the program under it. The study keeps one list of words and
   the program's folder (sweeps/program.ts). */
import { marked } from "../../i18n/drawn";
import { useT } from "../../i18n";
import { pickPath } from "../../store";
import { useCommands } from "../../sweeps/commands";
import { fixCheck } from "../../sweeps/fixCheck";
import { useCheck } from "../../sweeps/useHelp";
import { programShort, programText, restText, setProgram, setRest } from "../../sweeps/program";
import { runWhere } from "../../sweeps/setup";
import { exampleArgs } from "../../sweeps/commandPresets";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { CommandField } from "./CommandField";
import { Example } from "./Example";
import { Field } from "./Field";
import { FieldHelp, ReadLine } from "./FieldHelp";

/** What the server's checks say about these fields of the Run screen, each at its place with its fix (D4). What is only
 *  missing yet is said above the round's button, not here in red before a word is typed. */
const MISSING = new Set(["no_command", "no_inputs", "no_values"]);
export function FieldChecks({ fields, k }: { fields: string[]; k: number }) {
  const checks = useCheck(k)?.checks ?? [];
  return <>{checks.filter((c) => c.level !== "info" && c.where?.field && fields.includes(c.where.field) && !MISSING.has(c.code))
    .map((c) => <ReadLine key={c.code} check={c} onFix={(x, choice) => { void fixCheck(x, choice); }} />)}</>;
}
export function CommandLine({ k, onCaret }: { k: number; onCaret: (at: [number, number]) => void }) {
  const t = useT();
  const study = useStudyPanel((x) => x.study)!;
  const path = useStudyPanel((x) => x.path);
  const { p } = useCommands(true, k, undefined, undefined, true);       // (also before every value is typed)
  const where = runWhere(study), pc = where === "pc", home = path ? p?.folders?.study_dir ?? "" : "";
  const text = programText(study), found = text ? p?.program?.found : undefined;
  const browse = async () => {
    const file = await pickPath({ mode: "open", title: t("rnProgramPick"), exts: [""] });      // any file: a program has any ending, or none
    if (file) editStudy((x) => setProgram(x, /\s/.test(file) ? `"${file}"` : file, home));
  };
  const cwd = p?.runs[0]?.cwd ?? "";
  return (
    <div className="rn-program" data-found={found === true ? "1" : found === false ? "0" : ""}>
      <div className="rn-line" dir="ltr">       {/* a command reads left to right, in Hebrew too */}
        <span className="rn-prog">
          <Field num value={text} shown={programShort(text)} label={t("rxProgram")} className="su-program" onDone={(v) => editStudy((x) => setProgram(x, v))} />
          {pc ? <Example say="program" text="C:/Tools/bin/Program.exe" /> : <Example say="launcher" text="sbatch" />}
          {pc && found && <span className="rn-found ok" title={`${t("rnFound")} ${cwd}`}>✓<span className="rn-found-word"> {t("rxFound")}</span></span>}
          <FieldHelp field="program" />
          <button className="btn outline sm fo-browse" onClick={() => { void browse(); }}>{t("foBrowse")}</button>
        </span>
        <CommandField onCaret={onCaret} value={restText(study)} label={t("rxArgs")}
          ex={pc ? exampleArgs(study) : "--list {{params_files}}"} onDone={(v) => editStudy((x) => setRest(x, v))} />
      </div>
      {!text && <p className="card-meta">{t("rnProgramHint")}</p>}
      {!!text && !pc && <p className="card-meta">{t(where === "wrapper" ? "lpWrapper" : "lpFarm")}</p>}
      <FieldChecks fields={["program", "program_folder"]} k={k} />
      {/* the checks look for it once the study has a place; until then the command's own answer says it */}
      {!path && pc && found === false && <p className="rl error rn-found" role="note">{t("rnNotFound", { p: marked`\u2068${p?.program?.path ?? ""}\u2069` })}</p>}
    </div>
  );
}
