/* SM-E19 (owner, 2026-12-22: "where do I change the study dir / the results dir; if a path is relative to bin, where
   is it defined, and will the app clean it"): the folders of a study run from the app, in one block of Run settings -
   the study file (where it is; File ▸ Save as moves it), the program folder (typed or browsed), where the results go
   (next to the study / in the program folder / a folder typed), the folder as the server resolves it for the round,
   and whether it is emptied before a round, with what exactly would be deleted. Each is the study file's own key
   (launcher.workdir, launcher.results), edited through editStudy - one Undo. */
import { useState } from "react";
import { fmtInt, useT } from "../../i18n";
import { pickPath, useApp } from "../../store";
import { copyText } from "../../errorReport";
import { notify } from "../../sweeps/notify";
import { useCommands } from "../../sweeps/commands";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { inProgram, perRound, portableFolder, programSub, resultsChoice, resultsRead, resultsTold, runWhere, setResults, setResultsChoice, setRunOptions,
  type ResultsChoice } from "../../sweeps/setup";
import { TryIt } from "./CaseChecklist";
import { Field } from "./Field";
import { inFolder } from "./RunSummary";

const iso = (s: string): string => `\u2068${s}\u2069`;      // a path inside a sentence: it must not flip the sentence

export function Folders({ k, more }: { k: number; more: React.ReactNode }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useStudyPanel((x) => x.study);
  const path = useStudyPanel((x) => x.path);
  const { p } = useCommands(true, k);
  const [typed, setTyped] = useState(false);            // *Other* chosen while the folder is still one of the ready two
  if (!study) return null;
  const L = study.launcher ?? {};
  const r = L.results ?? {}, wd = L.workdir;
  const pc = runWhere(study) === "pc";
  const program = wd?.per_run ? "" : wd?.folder ?? "";
  const f = p?.folders;
  const choice: ResultsChoice = typed ? "other" : resultsChoice(r.dir);
  const sub = programSub(r.dir);
  const told = resultsTold(study), hasCmd = !!L.submit?.length;
  const clean = r.clean ?? "never";
  const browse = async () => {
    const dir = await pickPath({ mode: "folder", title: t("foProgramPick") });
    if (dir) editStudy((x) => setRunOptions(x, { folder: portableFolder(dir, path ? f?.study_dir ?? "" : "") }));
  };
  const choose = (c: ResultsChoice) => {
    setTyped(c === "other");
    if (c !== "other") editStudy((x) => setResultsChoice(x, c, sub.sub));
  };
  const copy = async () => { if (await copyText(path)) notify(t("foCopied")); };
  const where = f?.saved && f.results_dir ? f.results_dir : "";
  return (
    <div className="su-results fo">
      <div className="fo-row fo-study">
        <span className="fo-label">{t("foStudy")}</span>
        {path ? <><code className="fo-path" dir="ltr"><bdi>{path}</bdi></code>
          <button className="btn ghost sm fo-copy" onClick={() => { void copy(); }}>{t("foCopy")}</button></>
          : <span className="rs-none fo-path">{t("foNotSaved")}</span>}
        <p className="card-meta fo-hint">{t(path ? "foStudyHint" : "foNotSavedHint")}</p>
      </div>
      {pc && <div className="fo-row fo-program">
        <span className="fo-label">{t("suProgramFolder")}</span>
        <span className="fo-field" title={t("suProgramFolderTip")}>
          <Field num value={program} label={t("suProgramFolder")} className="su-program-folder" ph="C:/Tools/bin"
            onDone={(v) => editStudy((x) => setRunOptions(x, { folder: v }))} />
          <button className="btn outline sm fo-browse" onClick={() => { void browse(); }}>{t("foBrowse")}</button></span>
        <p className="card-meta fo-hint">{t("foProgramHint")}</p>
      </div>}
      <div className="fo-row fo-results">
        <span className="fo-label">{t("foResults")}</span>
        <div className="seg su-results-where" role="group" aria-label={t("foResults")} data-choice={choice}>
          {(["study", "program", "other"] as const).map((c) => <button key={c} data-results={c} className={choice === c ? "on" : ""} aria-pressed={choice === c}
            disabled={c === "program" && !program} title={c === "program" && !program ? t("foNeedsProgram") : t(`foResultsTip_${c}`)}
            onClick={() => choose(c)}>{t(`foResults_${c}`)}</button>)}
        </div>
        {choice === "program" && <label className="su-row fo-sub">{t("foSub")}
          <Field num value={sub.sub} label={t("foSub")} className="su-results-sub" ph="stat"
            onDone={(v) => editStudy((x) => setResults(x, { dir: inProgram(v, sub.round) }))} /></label>}
        {choice === "other" && <label className="su-row" title={t("suResultsDirTip")}>{t("suResultsDir")}
          <Field num value={r.dir ?? ""} label={t("suResultsDir")} className="su-results-dir" ph={resultsRead(study)}
            onDone={(v) => { setTyped(false); editStudy((x) => setResults(x, { dir: perRound(v) })); }} /></label>}
        {!!r.dir && <label className="su-row">{t("suResultsFiles")}
          <Field num value={r.pattern ?? "*.csv"} label={t("suResultsFiles")} className="su-results-pattern"
            onDone={(v) => editStudy((x) => setResults(x, { pattern: v }))} /></label>}
        {/* the folder as the server resolves it for the round the button runs - said before anything runs */}
        {where ? <p className="fo-resolved" data-round={f?.round}>{t("rsWrites", { k: f?.round ?? k })} <code dir="ltr"><bdi>{where}</bdi></code>
          {f && f.results_arg !== f.results_dir && <span className="card-meta fo-arg"> {t("foArg")} <code dir="ltr"><bdi>{f.results_arg}</bdi></code></span>}</p>
          : !f?.error && <p className="card-meta fo-resolved" data-round={k}>{t("foResolvedUnsaved", { k, p: iso(inFolder(r.dir ?? resultsRead(study), "")) })}</p>}
        {!!f?.error && <p className="card-meta sw-error fo-error" role="note"><bdi>{f.error}</bdi></p>}
        {/* the owner (2026-12-14): "how does the exe know it must write there?" - the app tells it only through these
            placeholders (its command line or its parameters file); nothing names the folder: said, before round 1 */}
        {!told && <p className={`card-meta su-results-tell${hasCmd ? " sw-error" : ""}`} data-told="0">{t("suResultsNotTold")}</p>}
      </div>
      {!!r.dir && <div className="fo-row fo-clean">
        <span className="fo-label">{t("suClean")}</span>
        <div className="seg su-clean" role="group" aria-label={t("suClean")}>
          {(["ask", "always", "never"] as const).map((c) => <button key={c} data-clean={c} className={clean === c ? "on" : ""}
            aria-pressed={clean === c} title={t(`suCleanTip_${c}`)} onClick={() => editStudy((x) => setResults(x, { clean: c }))}>{t(`suClean_${c}`)}</button>)}
        </div>
        <p className={`card-meta fo-clean-say${clean !== "never" && f?.clean && !f.clean.allowed ? " sw-warn-txt" : ""}`} data-clean={clean} data-files={f?.saved ? f.clean?.files ?? "" : ""}>
          {clean === "never" ? t("suCleanTip_never")
            : f?.saved && f.clean ? (f.clean.allowed ? <>{clean === "ask" ? `${t("foCleanAsk")} ` : ""}{t("foCleanSay", { p: iso(r.pattern || "*.csv"), n: fmtInt(f.clean.files, lang) })}</> : <bdi>{f.clean.reason}</bdi>)
              : t("foCleanStatic", { p: iso(r.pattern || "*.csv") })} <TryIt id="clean_ask" /></p>
      </div>}
      {more}
    </div>
  );
}
