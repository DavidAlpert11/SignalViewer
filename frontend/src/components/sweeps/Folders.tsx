/* SM-E19 (owner, 2026-12-22: "where do I change the study dir / the results dir; if a path is relative to bin, where
   is it defined, and will the app clean it"): where a study's runs write. In sight: the folder as the server resolves it for
   the round, and its files; *Change* opens the choice - next to the study / in the program folder / a folder typed -, the
   files' names, and whether it is emptied before a round, with what exactly would be deleted. Each is the study file's own
   key (launcher.results), edited through editStudy - one Undo. The study file's own place is said in Advanced. */
import { marked } from "../../i18n/drawn";
import { useState } from "react";
import { fmtInt, useT } from "../../i18n";
import { pickPath, useApp } from "../../store";
import { copyText } from "../../errorReport";
import { notify, notifyError } from "../../sweeps/notify";
import { helpApi } from "../../sweeps/helpApi";
import { useCommands } from "../../sweeps/commands";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { inProgram, perRound, programSub, portableFolder, resultsChoice, resultsRead, resultsTold, setResults, setResultsChoice, type ResultsChoice } from "../../sweeps/setup";
import { programFolder } from "../../sweeps/program";
import { Field } from "./Field";
import { FieldHelp } from "./FieldHelp";
import { Example } from "./Example";

const iso = (s: string): string => marked`\u2068${s}\u2069`;      // a path inside a sentence: it must not flip the sentence

const norm = (p: string): string => p.replace(/\\/g, "/").replace(/\/+$/, "");
const under = (p: string, dir: string): boolean => !!dir && norm(p).startsWith(`${norm(dir)}/`);
/** A folder by the last name of the one it is in: `bin/stat/round_1` (the whole path is under the pointer). */
const shortFolder = (p: string, dir: string): string | null => (under(p, dir) ? p.slice(norm(dir).lastIndexOf("/") + 1) : null);

/** Where the results go. */
export function ResultsRow({ k }: { k: number }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useStudyPanel((x) => x.study);
  const { p } = useCommands(true, k);
  const [open, setOpen] = useState(false);
  const [typed, setTyped] = useState(false);            // *Other* chosen while the folder is still one of the ready two
  const came = useStudyPanel((x) => (x.loopProgress?.runs.done ?? 0) > 0);          // (results were read there: that is where it writes)
  if (!study) return null;
  const L = study.launcher ?? {};
  const r = L.results ?? {};
  const program = programFolder(study);
  const f = p?.folders;
  const choice: ResultsChoice = typed ? "other" : resultsChoice(r.dir);
  const sub = programSub(r.dir);
  const told = resultsTold(study), hasCmd = !!L.submit?.length;
  const clean = r.clean ?? "never";
  const choose = (c: ResultsChoice) => {
    setTyped(c === "other");
    if (c !== "other") editStudy((x) => setResultsChoice(x, c, sub.sub));
  };
  const pick = async () => {
    const got = await pickPath({ mode: "folder", title: t("foPick"), startIn: f?.results_dir || f?.study_dir || undefined });
    if (!got) return;
    const to = portableFolder(got, f?.saved ? f.study_dir : "");
    setTyped(false);
    editStudy((x) => setResults(x, { dir: told ? perRound(to) : to }));
  };
  const show = async () => {
    try { notify(t("foOpened", { path: marked`\u2066${(await helpApi.openFolder(where)).folder}\u2069` })); } catch (e) { notifyError(e); }
  };
  // not saved yet: the study's own folder is not known, the program's is (and a whole path)
  const full = /^([A-Za-z]:|[\\/])/.test(r.dir ?? "");                  // a whole path typed or chosen: known without the study's
  const where = f?.results_dir && (f.saved || full || under(f.results_dir, f.program_dir)) ? f.results_dir : "";
  const short = !f || !where ? "" : shortFolder(where, f.program_dir) ?? shortFolder(where, f.study_dir) ?? where;
  // what emptying deletes: always under the pointer; a line of its own when there is something to delete, or it may not be
  const say = clean === "never" ? t("suCleanTip_never") : f?.saved && f.clean ? (f.clean.allowed ? t("foCleanSay", { p: iso(r.pattern || "*.csv"), n: fmtInt(f.clean.files, lang) }) : f.clean.reason)
    : t("foCleanStatic", { p: iso(r.pattern || "*.csv") });
  return (
    <div className="rn-row rn-results fo" role="group" aria-label={t("rxResults")}>
      <span className="rn-label">{t("rxResults")} <FieldHelp field="results_folder" more={<WhatIsWhere />} onPut={(v) => { setTyped(false); editStudy((x) => setResults(x, { dir: v })); }} /></span>
      <div className="rn-value">
        {/* the folder as the server resolves it for the round the button runs - said before anything runs */}
        {where ? <p className="card-meta fo-resolved" data-round={f?.round}><code dir="ltr"
          title={f && f.results_arg !== where ? `${where}\n${t("foArg")} ${f.results_arg}` : where}><bdi>{short}</bdi></code> <span dir="ltr">{r.pattern ?? "*.csv"}</span></p>
          : !f?.error && <p className="card-meta fo-resolved" data-round={k}>{f?.results_dir && t("rxBeside", { p: iso(under(f.results_dir, f.study_dir) ? f.results_dir.slice(norm(f.study_dir).length + 1) : f.results_dir) })}</p>}
        {/* E1: the folder is another study's, or holds files nobody marked: left as it is, and said */}
        {f?.moved?.map((m) => <p key={m.what} className="card-meta fo-moved" role="note" data-what={m.what}>
          {t(m.by ? "foTakenBy" : "foTakenFiles", { p: iso(m.path), by: iso(m.by), to: iso(m.to) })}</p>)}
        {!!f?.error && <p className="card-meta sw-error fo-error" role="note"><bdi>{f.error}</bdi></p>}
        {/* the owner (2026-12-14): "how does the exe know it must write there?" - the app tells it only through these
            placeholders (its command line or its parameters file); nothing names the folder: said, before round 1 */}
        {hasCmd && !told && !came && <p className="card-meta su-results-tell sw-error" data-told="0">{t("suResultsNotTold")}</p>}
        {/* what will be deleted is said whether the choice is open or not */}
        {!!r.dir && clean !== "never" && !!f?.clean && (f.clean.files > 0 || !f.clean.allowed)
          && <p className={`card-meta fo-clean-say${f.clean.allowed ? "" : " sw-warn-txt"}`} data-clean={clean}><bdi>{say}</bdi></p>}
        {open && <div className="rn-results-form">
          <div className="seg su-results-where" role="group" aria-label={t("foResults")} data-choice={choice}>
            {(["study", "program", "other"] as const).map((c) => <button key={c} data-results={c} className={choice === c ? "on" : ""} aria-pressed={choice === c}
              disabled={c === "program" && !program} title={c === "program" && !program ? t("foNeedsProgram") : t(`foResultsTip_${c}`)}
              onClick={() => choose(c)}>{t(`foResults_${c}`)}</button>)}
          </div>
          {(choice !== "study" || !!r.dir) && <div className="rn-two">
            {choice === "program" && <label className="su-row fo-sub" title={t("foSubTip")}>{t("foSub")}
              <Field num value={sub.sub} label={t("foSub")} className="su-results-sub"
                onDone={(v) => editStudy((x) => setResults(x, { dir: inProgram(v, sub.round) }))} /><Example say="folder" text="stat" /></label>}
            {choice === "other" && <label className="su-row" title={t("suResultsDirTip")}>{t("suResultsDir")}
              <Field num value={r.dir ?? ""} label={t("suResultsDir")} className="su-results-dir" ph={resultsRead(study)}
                onDone={(v) => { setTyped(false); editStudy((x) => setResults(x, { dir: told ? perRound(v) : v })); }} /></label>}
            {!!r.dir && <label className="su-row">{t("suResultsFiles")}
              <Field num value={r.pattern ?? "*.csv"} label={t("suResultsFiles")} className="su-results-pattern"
                onDone={(v) => editStudy((x) => setResults(x, { pattern: v }))} />
              <FieldHelp field="results_pattern" onPut={(v) => editStudy((x) => setResults(x, { pattern: v }))} /></label>}
          </div>}
          {!!r.dir && <div className="su-row fo-clean" data-files={f?.saved ? f.clean?.files ?? "" : ""} title={say}>{t("suClean")}
            <div className="seg su-clean" role="group" aria-label={t("suClean")}>
              {(["ask", "always", "never"] as const).map((c) => <button key={c} data-clean={c} className={clean === c ? "on" : ""}
                aria-pressed={clean === c} title={t(`suCleanTip_${c}`)} onClick={() => editStudy((x) => setResults(x, { clean: c }))}>{t(`suClean_${c}`)}</button>)}
            </div></div>}
        </div>}
      </div>
      <span className="rn-act">
        <button className="btn outline sm rn-results-pick" title={t("foPick")} onClick={() => { void pick(); }}>{t("foBrowse")}</button>
        <button className="btn outline sm rn-results-open" title={t("foOpenTip")} disabled={!where} onClick={() => { void show(); }}>{t("foOpen")}</button>
        <button className="btn outline sm rn-results-edit" aria-expanded={open} onClick={() => setOpen(!open)}>{t(open ? "rxEditDone" : "rxChange")}</button></span>
    </div>
  );
}

/** V8: the three things that appear in the user's project once a round ran, by their names there. */
function WhatIsWhere() {
  const t = useT();
  return <dl className="fo-what"><dt dir="ltr">next</dt><dd>{t("foWhatNext")}</dd><dt dir="ltr">stat</dt><dd>{t("foWhatStat")}</dd><dt dir="ltr">loop_progress.json</dt><dd>{t("foWhatProgress")}</dd></dl>;
}

/** Where the study file is (File ▸ Save the study moves it) - its rounds are beside it. */
export function StudyPlace() {
  const t = useT();
  const path = useStudyPanel((x) => x.path);
  const copy = async () => { if (await copyText(path)) notify(t("foCopied")); };
  return (
    <div className="fo-study">
      {path ? <p className="card-meta"><code className="fo-path" dir="ltr"><bdi>{path}</bdi></code>{" "}
        <button className="btn ghost sm fo-copy" onClick={() => { void copy(); }}>{t("foCopy")}</button></p>
        : <p className="card-meta fo-path rs-none">{t("foNotSaved")}</p>}
      <p className="card-meta fo-hint">{t(path ? "foStudyHint" : "foNotSavedHint")}</p>
    </div>
  );
}
