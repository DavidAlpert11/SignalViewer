/* SM-E19 (owner, 2026-12-22: "where do I change the study dir / the results dir; if a path is relative to bin, where
   is it defined, and will the app clean it") / SWP-3 (2026-12-28: always open, and under it how it is read): where a
   study's runs write. The folder is a field, with the files' names and whether it is emptied before a round beside it;
   under it the ready ones - beside the study / in the program folder / one for all rounds - and, always, the whole path
   the round writes, a file's name in it (SWP-4: "one sees only what is typed"), each ready one with its own. Each is the study file's own key (launcher.results), edited through editStudy - one Undo.
   The study file's own place is said in Advanced. */
import { marked } from "../../i18n/drawn";
import { fmtInt, useT } from "../../i18n";
import { pickPath, useApp } from "../../store";
import { copyText } from "../../errorReport";
import { notify, notifyError } from "../../sweeps/notify";
import { helpApi } from "../../sweeps/helpApi";
import { useCommands } from "../../sweeps/commands";
import { cutMiddle, roundWrites as writes } from "../../sweeps/commandPresets";
import type { Study } from "../../sweeps/studyTypes";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { perRound, programSub, portableFolder, resultsChoice, resultsRead, resultsTold, setResults, setResultsChoice } from "../../sweeps/setup";
import { programFolder } from "../../sweeps/program";
import { Field } from "./Field";
import { FieldHelp } from "./FieldHelp";

const iso = (s: string): string => marked`\u2068${s}\u2069`;      // a path inside a sentence: it must not flip the sentence

const ONE_FOLDER = "{{study_dir}}/stat";          // every round writes here (not a folder a round)
const asStudy = (s: Study): Study => setResultsChoice(s, "study", programSub(s.launcher?.results?.dir).sub);
const asProgram = (s: Study): Study => setResultsChoice(s, "program", programSub(s.launcher?.results?.dir).sub);
const asOne = (s: Study): Study => setResults(s, { dir: ONE_FOLDER, relative: false });
const AS = { study: asStudy, program: asProgram, one: asOne };

/** One of the ready folders, with the whole path it means. */
function ReadyFolder({ c, k, on, disabled, title, onPick }: { c: keyof typeof AS; k: number; on: boolean; disabled: boolean; title: string; onPick: () => void }) {
  const t = useT();
  const { p, place } = useCommands(!disabled, k, undefined, AS[c], true);
  const study = useStudyPanel((x) => x.study)!;
  const L = AS[c](study).launcher?.results;
  const w = writes(p?.folders, place, L?.dir, L?.pattern ?? "*.csv");
  const path = w.path || (w.beside && t("rxBeside", { p: iso(w.beside) }));
  return (
    <button data-results={c} className="su-arg" aria-pressed={on} disabled={disabled} title={[title, L?.dir, path].filter(Boolean).join("\n")} onClick={onPick}>
      <span className="su-arg-name">{t(`rxFo_${c}`)}</span>
      {w.path && <span className="su-arg-as" dir="ltr"><span aria-hidden="true">→ </span><bdi dir="ltr">{cutMiddle(w.path, 28)}</bdi></span>}
    </button>
  );
}

/** Where the results go: the folder as the study says it, always a field, with the files and what happens before a round
 *  beside it; under it the ready ones, and the folder it means for the round the button runs. */
export function ResultsRow({ k }: { k: number }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useStudyPanel((x) => x.study);
  const { p, place } = useCommands(true, k, undefined, undefined, true);
  const came = useStudyPanel((x) => (x.loopProgress?.runs.done ?? 0) > 0);          // (results were read there: that is where it writes)
  if (!study) return null;
  const L = study.launcher ?? {};
  const r = L.results ?? {};
  const program = programFolder(study);
  const f = p?.folders;
  const sub = programSub(r.dir);
  const choice = r.dir === ONE_FOLDER ? "one" : resultsChoice(r.dir);
  const told = resultsTold(study), hasCmd = !!L.submit?.length;
  const clean = r.clean ?? "never";
  const label = t("rxResults");
  const type = (v: string) => editStudy((x) => setResults(x, { dir: told ? perRound(v) : v }));
  const choose = (c: "study" | "program" | "one") => editStudy((x) => (c === "one" ? setResults(x, { dir: ONE_FOLDER, relative: false }) : setResultsChoice(x, c, sub.sub)));
  const pick = async () => {
    const got = await pickPath({ mode: "folder", title: t("foPick"), startIn: f?.results_dir || f?.study_dir || undefined });
    if (got) type(portableFolder(got, f?.saved ? f.study_dir : ""));
  };
  const show = async () => {
    try { notify(t("foOpened", { path: marked`\u2066${(await helpApi.openFolder(where)).folder}\u2069` })); } catch (e) { notifyError(e); }
  };
  const w = writes(f, place, r.dir, r.dir ? r.pattern || "*.csv" : (r.pattern ?? (L.results?.glob ?? "").split(/[\\/]/).pop() ?? ""));
  const where = w.path && !w.later ? f!.results_dir : "";
  // what emptying deletes: always under the pointer; a line of its own when there is something to delete, or it may not be
  const say = clean === "never" ? t("suCleanTip_never") : f?.saved && f.clean ? (f.clean.allowed ? t("foCleanSay", { p: iso(r.pattern || "*.csv"), n: fmtInt(f.clean.files, lang) }) : f.clean.reason)
    : t("foCleanStatic", { p: iso(r.pattern || "*.csv") });
  const there = f?.saved && f.clean ? f.clean.files : null;                   // the files of the pattern in that folder now
  return (
    <div className="rn-row rn-results fo" role="group" aria-label={label}>
      <span className="rn-label">{label} <FieldHelp field="results_folder" more={<WhatIsWhere />} onPut={(v) => editStudy((x) => setResults(x, { dir: v }))} /></span>
      <div className="rn-value">
        <div className="fo-line">
          <Field num value={r.dir ?? ""} label={label} className="su-results-dir" ph={resultsRead(study)} onDone={type} />
          {!!r.dir && <label className="su-row fo-files">{t("suResultsFiles")}
            <Field num value={r.pattern ?? "*.csv"} label={t("suResultsFiles")} className="su-results-pattern"
              onDone={(v) => editStudy((x) => setResults(x, { pattern: v }))} />
            <FieldHelp field="results_pattern" onPut={(v) => editStudy((x) => setResults(x, { pattern: v }))} /></label>}
          {!!r.dir && <div className="su-row fo-clean" data-files={there ?? ""} title={say}>{t("suClean")}
            <div className="seg su-clean" role="group" aria-label={t("suClean")}>
              {(["ask", "always", "never"] as const).map((c) => <button key={c} data-clean={c} className={clean === c ? "on" : ""}
                aria-pressed={clean === c} title={t(`suCleanTip_${c}`)} onClick={() => editStudy((x) => setResults(x, { clean: c }))}>{t(`suClean_${c}`)}</button>)}
            </div></div>}
          <button className="btn outline sm rn-results-pick" title={t("foPick")} onClick={() => { void pick(); }}>{t("foBrowse")}</button>
          <button className="btn outline sm rn-results-open" title={t("foOpenTip")} disabled={!where} onClick={() => { void show(); }}>{t("foOpen")}</button>
        </div>
        <div className="fo-under">
          <span className="su-results-where" role="group" aria-label={label} data-choice={choice}>
            {(["study", "program", "one"] as const).map((c) => <ReadyFolder key={c} c={c} k={k} on={choice === c} disabled={c === "program" && !program}
              title={c === "program" && !program ? t("foNeedsProgram") : t(c === "one" ? "rxFoOneTip" : `foResultsTip_${c}`)} onPick={() => choose(c)} />)}
          </span>
          {/* the whole path the round the button runs writes to - said before anything runs */}
          {w.path ? <p className="card-meta fo-resolved" data-round={f?.round}>{t("rxFoRound", { k: String(f?.round ?? k) })} <code dir="ltr"
            title={f && f.results_arg !== f.results_dir ? `${f.results_dir}\n${t("foArg")} ${f.results_arg}` : f?.results_dir}><bdi dir="ltr">{w.path}</bdi></code>
            {there !== null && <>{" · "}{t("rxFoThere", { n: fmtInt(there, lang) })}</>}{w.later && <>{" · "}<span className="fo-later">{t("rxFoLater")}</span></>}</p>
            : !f?.error && w.beside && <p className="card-meta fo-resolved" data-round={k}>{t("rxFoRound", { k: String(f?.round ?? k) })} <code dir="ltr"><bdi dir="ltr">{w.beside}</bdi></code>{" · "}{t("rxFoLater")}</p>}
        </div>
        {/* E1: the folder is another study's, or holds files nobody marked: left as it is, and said */}
        {f?.moved?.map((m) => <p key={m.what} className="card-meta fo-moved" role="note" data-what={m.what}>
          {t(m.by ? "foTakenBy" : "foTakenFiles", { p: iso(m.path), by: iso(m.by), to: iso(m.to) })}</p>)}
        {!!f?.error && <p className="card-meta sw-error fo-error" role="note"><bdi>{f.error}</bdi></p>}
        {/* the owner (2026-12-14): "how does the exe know it must write there?" - the app tells it only through these
            placeholders (its command line or its parameters file); nothing names the folder: said, before round 1 */}
        {hasCmd && !told && !came && <p className="card-meta su-results-tell sw-error" data-told="0">{t("suResultsNotTold")}</p>}
        {!!r.dir && clean !== "never" && !!f?.clean && (f.clean.files > 0 || !f.clean.allowed)
          && <p className={`card-meta fo-clean-say${f.clean.allowed ? "" : " sw-warn-txt"}`} data-clean={clean}><bdi>{say}</bdi></p>}
      </div>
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
