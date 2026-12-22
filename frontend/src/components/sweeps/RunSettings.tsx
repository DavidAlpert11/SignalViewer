/* EV0c (owner, 2026-12-12: "the goal is not chosen yet - why send a round from Columns?"): how a run is started is
   Next runs' (step 5, after Columns and Goal) - this PC / a wrapper / a farm, the command, the workers. It was part 3
   of *Send runs* (SetupView, gone: parts 1-2 are the Columns grid, Send round 1 the Next round card's button). Each
   field is the study file's own launcher block, edited through editStudy - one Undo with the tables. */
import { TryIt } from "./CaseChecklist";
import { Field } from "./Field";
import { CommandPreview } from "./CommandPreview";
import { useT } from "../../i18n";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { studyApi } from "../../sweeps/studyApi";
import { notify, notifyError } from "../../sweeps/notify";
import { BY_NUMBER, commandText, defaultWorkers, farmKeys, joinCommand, perRound, resultsRead, resultsTold, runWhere, setByNumber, setFarmOptions, setMerge, setResults, setRun, setRunOptions } from "../../sweeps/setup";

const n = (v: string): number | null => (v.trim() === "" || !Number.isFinite(+v) ? null : +v);

/** EV2: how each run is started on this PC - one at a time or N in parallel (`local_workers`, 1 = one at a time), a
 *  time limit per run, what happens when one fails (retries, then go on or stop the round), a work folder per run. */
function RunOptions() {
  const t = useT();
  const l = useStudyPanel((x) => x.study?.launcher) ?? {};
  // D4: not set - the server's default (this PC's cores less one, launcher.default_workers); a number typed overrides it
  const def = defaultWorkers(useStudyPanel((x) => x.loopProgress?.launcher?.default_workers));
  const workers = l.local_workers ?? def;
  // In parallel is at least two (a 2-core PC gave 1: the button set one at a time and nothing changed)
  const cores = Math.max(2, def);
  const of = l.on_fail ?? {}, wd = l.workdir ?? {};
  return (
    <div className="su-run-options">
      <div className="seg su-parallel" role="group" aria-label={t("suWorkers")}>
        <button data-par="one" className={workers === 1 ? "on" : ""} aria-pressed={workers === 1}
          title={t("suOneAtATimeTip")} onClick={() => editStudy((x) => setRun(x, { where: "pc", workers: 1 }))}>{t("suOneAtATime")}</button>
        <button data-par="many" className={workers > 1 ? "on" : ""} aria-pressed={workers > 1}
          title={t("suParallelTip")} onClick={() => editStudy((x) => setRun(x, { where: "pc", workers: workers > 1 ? l.local_workers ?? null : cores }))}>{t("suParallel")}</button>
      </div>
      {/* not set: the field shows the default as its placeholder (a 2-core PC's default is one at a time) */}
      {(workers > 1 || !l.local_workers) && <label className="su-row" title={t("suWorkersDefaultHint", { n: def })}>{t("suWorkers")}
        <Field num value={l.local_workers ? String(l.local_workers) : ""} label={t("suWorkers")} className="su-workers" ph={t("suWorkersDefault", { n: def })}
          onDone={(v) => editStudy((x) => setRun(x, { where: "pc", workers: n(v) === null ? null : Math.max(1, Math.round(n(v)!)) }))} /></label>}
      {!l.local_workers && <p className="card-meta su-workers-default" data-n={def}>{t("suWorkersDefaultHint", { n: def })}</p>}
      <label className="su-row" title={t("suTimeLimitTip")}>{t("suTimeLimit")}
        <Field num value={l.status?.run_timeout_s ? String(l.status.run_timeout_s) : ""} label={t("suTimeLimit")} className="su-timeout" ph={t("suNone")}
          onDone={(v) => editStudy((x) => setRunOptions(x, { timeout: n(v) }))} /></label>
      <label className="su-row">{t("suOnFail")}
        <Field num value={String(of.retries ?? 0)} label={t("suRetries")} className="su-retries"
          onDone={(v) => editStudy((x) => setRunOptions(x, { retries: Math.max(0, Math.round(n(v) ?? 0)) }))} /> {t("suRetriesThen")}</label>
      <div className="seg su-then" role="group" aria-label={t("suOnFail")}>
        {(["continue", "stop"] as const).map((th) => <button key={th} data-then={th} className={(of.then ?? "continue") === th ? "on" : ""}
          aria-pressed={(of.then ?? "continue") === th} title={t(th === "stop" ? "suThenStopTip" : "suThenGoOnTip")}
          onClick={() => editStudy((x) => setRunOptions(x, { then: th }))}>{t(th === "stop" ? "suThenStop" : "suThenGoOn")}</button>)}
      </div>
      <TryIt id="failing" />
      {/* the program folder does the same: shown only where a study already says it */}
      {wd.in_program && !wd.per_run && !wd.folder && <label className="su-check" title={t("suInProgramTip")}><input type="checkbox" className="su-in-program" checked
        onChange={() => editStudy((x) => setRunOptions(x, { inProgram: false }))} /> {t("suInProgram")}</label>}
      <label className="su-check" title={t("suWorkdirTip")}><input type="checkbox" className="su-workdir" checked={!!wd.per_run}
        onChange={(e) => editStudy((x) => setRunOptions(x, { perRun: e.target.checked }))} /> {t("suWorkdir")}</label>
      {wd.per_run && <div className="seg su-keep" role="group" aria-label={t("suWorkdir")}>
        {[true, false].map((k) => <button key={String(k)} data-keep={k ? "keep" : "delete"} className={(wd.keep !== false) === k ? "on" : ""}
          aria-pressed={(wd.keep !== false) === k} onClick={() => editStudy((x) => setRunOptions(x, { keep: k }))}>{t(k ? "suKeep" : "suDelete")}</button>)}
      </div>}
      <ByNumber />
    </div>
  );
}

/** SM-E11 (owner: "Program.exe -sweep 1 - the json in permutations maps 1 to its command"): each run started by its
 *  number, the command itself in a file the program reads. */
function ByNumber() {
  const t = useT();
  const b = useStudyPanel((x) => x.study?.launcher?.by_number);
  const set = (o: Parameters<typeof setByNumber>[1]) => editStudy((x) => setByNumber(x, o));
  return (
    <>
      <label className="su-check" title={t("suNumTip")}><input type="checkbox" className="su-by-number" checked={!!b}
        onChange={(e) => set({ on: e.target.checked })} /> {t("suNum")} <TryIt id="by_number" /></label>
      {b && <>
        <label className="su-row">{t("suNumFlag")}
          <Field num value={b.flag ?? BY_NUMBER.flag} label={t("suNumFlag")} className="su-num-flag" onDone={(v) => set({ flag: v })} /></label>
        <label className="su-row" title={t("suNumFileTip")}>{t("suNumFile")}
          <Field num value={b.file ?? BY_NUMBER.file} label={t("suNumFile")} className="su-num-file" onDone={(v) => set({ file: v })} /></label>
        <div className="su-row">{t("suNumFormat")}
          <div className="seg su-num-format" role="group" aria-label={t("suNumFormat")}>
            {(["map", "rows"] as const).map((f) => <button key={f} data-format={f} className={(b.format ?? "map") === f ? "on" : ""} aria-pressed={(b.format ?? "map") === f}
              onClick={() => set({ format: f })}><code dir="ltr">{f === "map" ? '{"1": "-o ..."}' : '[["1", "-o ..."]]'}</code></button>)}
          </div></div>
      </>}
    </>
  );
}

/** What of *More options* is set, in a few words: said on its closed title. */
function MoreOptions() {
  const t = useT();
  const l = useStudyPanel((x) => x.study?.launcher) ?? {};
  const def = defaultWorkers(useStudyPanel((x) => x.loopProgress?.launcher?.default_workers));
  const w = l.local_workers ?? def;
  const said = [w > 1 ? t("suMoreParallel", { n: String(w) }) : t("suOneAtATime"), l.status?.run_timeout_s ? `${t("suTimeLimit")}: ${l.status.run_timeout_s}` : "",
    l.on_fail ? `${t("suOnFail")}: ${l.on_fail.retries ?? 0}` : "", l.workdir?.per_run ? t("suWorkdir") : "", l.by_number ? t("suNum") : ""].filter(Boolean);
  return (
    <details className="su-more">
      <summary>{t("suMore")} <span className="card-meta">{said.join(" · ")}</span></summary>
      <RunOptions />
    </details>
  );
}

/** C2-C5 (and C3: a warning, not a hidden default - a farm's round may rightly take days): how a wrapper's or a farm's
 *  round ends - its time limit; for a farm, what its submit command's return means, a failure marker, the queue check
 *  and the cancel command Stop now runs. Each a key of the study's launcher block (svcore/launcher.py farm_settings). */
function RoundEnds({ farm }: { farm: boolean }) {
  const t = useT();
  const l = useStudyPanel((x) => x.study?.launcher) ?? {};
  const limit = l.status?.timeout_s;
  const poll = typeof l.poll === "object" && !Array.isArray(l.poll) ? l.poll : { command: l.poll, match: undefined };
  const pollText = commandText(poll.command);
  const returns = l.submit_returns ?? "done";
  const set = (o: Parameters<typeof setFarmOptions>[1]) => editStudy((x) => setFarmOptions(x, o));
  return (
    <fieldset className="su-ends">
      <legend>{t("suRoundEnds")}</legend>
      <label className="su-row" title={t("suRoundLimitTip")}>{t("suRoundLimit")}
        <Field num value={limit ? String(limit) : ""} label={t("suRoundLimit")} className="su-round-timeout" ph={t("suNone")}
          onDone={(v) => set({ roundTimeout: n(v) })} /></label>
      {!limit && (!farm || !pollText) && <p className="card-meta sw-error su-round-limit-none" role="note">{t(farm ? "suRoundLimitNoneFarm" : "suRoundLimitNoneWrapper")}</p>}
      {farm && <>
        <div className="su-row">{t("suReturns")}
          <div className="seg su-returns" role="group" aria-label={t("suReturns")}>
            {(["done", "queued"] as const).map((r) => <button key={r} data-returns={r} className={returns === r ? "on" : ""} aria-pressed={returns === r}
              title={t(`suReturnsTip_${r}`)} onClick={() => set({ returns: r })}>{t(`suReturns_${r}`)}</button>)}
          </div></div>
        <label className="su-row" title={t("suFailedGlobTip")}>{t("suFailedGlob")}
          <Field num value={l.status?.failed_glob ?? ""} label={t("suFailedGlob")} className="su-failed-glob" ph="results/{{table}}/{{run_id}}.failed"
            onDone={(v) => set({ failedGlob: v })} /></label>
        <label className="su-wide" title={t("suPollTip")}>{t("suPoll")}
          <Field num value={pollText} label={t("suPoll")} className="su-poll" ph="squeue -h -o %j" onDone={(v) => set({ poll: v })} /></label>
        {!!pollText && <label className="su-row">{t("suPollMatch")}
          <Field num value={poll.match ?? ""} label={t("suPollMatch")} className="su-poll-match" ph="{{run_id}}" onDone={(v) => set({ pollMatch: v })} /></label>}
        <label className="su-wide" title={t("suCancelTip")}>{t("suCancel")}
          <Field num value={commandText(l.cancel)} label={t("suCancel")} className="su-cancel" ph="scancel --name {{run_id}}" onDone={(v) => set({ cancel: v })} /></label>
        <p className="card-meta">{t("suFarmEndsHint")}</p>
      </>}
    </fieldset>
  );
}

/** EV3: where the runs write - a folder and its files (any names, one row or many per file) - and whether it is
 *  emptied before a round (ask / always / never). Each row is given to its run by the server (svcore/launcher.py). */
function ResultsWhere() {
  const t = useT();
  const r = useStudyPanel((x) => x.study?.launcher?.results) ?? {};
  const study = useStudyPanel((x) => x.study);
  const L = study?.launcher;
  const told = !!study && resultsTold(study);
  const typed = !!L?.submit?.length;          // no red before a command is typed: an empty study has nothing wrong yet
  const by = L?.merge?.by ?? "app";
  const said = [r.dir ? `${t("suClean")}: ${t(`suClean_${r.clean ?? "never"}`)}` : "", r.relative ? `${t("suSendPath")}: ${t("suSendRelative")}` : "", by !== "app" ? `${t("suMerge")}: ${t(`suMerge_${by}`)}` : ""].filter(Boolean);
  return (
    <fieldset className="su-results">
      <legend>{t("suResultsWhere")}</legend>
      <label className="su-row" title={t("suResultsDirTip")}>{t("suResultsDir")}
        <Field num value={r.dir ?? ""} label={t("suResultsDir")} className="su-results-dir" ph={study ? resultsRead(study) : ""}
          onDone={(v) => editStudy((x) => setResults(x, { dir: perRound(v) }))} /></label>
      {!!r.dir && <>
        <label className="su-row">{t("suResultsFiles")}
          <Field num value={r.pattern ?? "*.csv"} label={t("suResultsFiles")} className="su-results-pattern"
            onDone={(v) => editStudy((x) => setResults(x, { pattern: v }))} /></label>
      </>}
      {/* the owner (2026-12-14): "how does the exe know it must write there?" - the app tells it only through these
          placeholders (its command line or its parameters file); nothing names the folder: said, before round 1 */}
      {!told && <p className={`card-meta su-results-tell${typed ? " sw-error" : ""}`} data-told="0">{t("suResultsNotTold")}</p>}
      <details className="su-results-more"><summary>{t("suResultsMore")} <span className="card-meta">{said.join(" · ")}</span></summary>
      {!!r.dir && <div className="su-row">{t("suClean")}
          <div className="seg su-clean" role="group" aria-label={t("suClean")}>
            {(["ask", "always", "never"] as const).map((c) => <button key={c} data-clean={c} className={(r.clean ?? "never") === c ? "on" : ""}
              aria-pressed={(r.clean ?? "never") === c} title={t(`suCleanTip_${c}`)} onClick={() => editStudy((x) => setResults(x, { clean: c }))}>{t(`suClean_${c}`)}</button>)}
          </div> <TryIt id="clean_ask" /></div>}
      {study && runWhere(study) === "pc" && <div className="su-row" title={t("suSendPathTip")}>{t("suSendPath")}
        <div className="seg su-send-path" role="group" aria-label={t("suSendPath")}>
          {([false, true] as const).map((v) => <button key={String(v)} data-path={v ? "relative" : "full"} className={!!r.relative === v ? "on" : ""} aria-pressed={!!r.relative === v}
            onClick={() => editStudy((x) => setResults(x, { relative: v }))}>{t(v ? "suSendRelative" : "suSendFull")}</button>)}
        </div></div>}
      <MergeHow />
        <p className="card-meta"><b>{t("suResultsHow")}</b></p>
        <p className="card-meta">{t("suResultsHint")}</p>
        {told && <p className="card-meta su-results-tell" data-told="1">{t("suResultsTold")}</p>}
      </details>
    </fieldset>
  );
}

/** EV4: who makes the round's table - the app (every file of the folder), the wrapper's file, or my program. */
function MergeHow() {
  const t = useT();
  const m = useStudyPanel((x) => x.study?.launcher?.merge) ?? {};
  const by = m.by ?? "app";
  return (
    <>
      <div className="su-row">{t("suMerge")}
        <div className="seg su-merge" role="group" aria-label={t("suMerge")}>
          {(["app", "file", "command"] as const).map((b) => <button key={b} data-merge={b} className={by === b ? "on" : ""} aria-pressed={by === b}
            title={t(`suMergeTip_${b}`)} onClick={() => editStudy((x) => setMerge(x, { by: b }))}>{t(`suMerge_${b}`)}</button>)}
        </div> <TryIt id={by === "file" ? "envelope_json" : "merge_program"} /></div>
      {by === "file" && <label className="su-row">{t("suMergeFile")}
        <Field num value={m.file ?? ""} label={t("suMergeFile")} className="su-merge-file" onDone={(v) => editStudy((x) => setMerge(x, { file: v }))} /></label>}
      {by === "command" && <label className="su-wide">{t("suMergeCommand")}
        <Field num value={joinCommand(m.command ?? [])} label={t("suMergeCommand")} className="su-merge-command"
          onDone={(v) => editStudy((x) => setMerge(x, { command: v }))} /></label>}
      {by !== "app" && <p className="card-meta">{t(by === "file" ? "suMergeFileHint" : "suMergeCommandHint")}</p>}
    </>
  );
}

/** How to run (the study's launcher), in three blocks (SM-E19): where it runs, the command, the folders. */
export function RunHow({ k }: { k: number }) {
  const t = useT();
  const study = useStudyPanel((x) => x.study);
  if (!study) return null;
  const where = runWhere(study), wd = study.launcher?.workdir;
  const path = useStudyPanel.getState().path;
  const edit = (f: Parameters<typeof editStudy>[0]) => editStudy(f);
  const copyWrapper = async () => {
    if (!path) { notify(t("suWrapperSaveFirst"), "error"); return; }
    try { notify(t((await studyApi.copyWrapper(path)).existed ? "suWrapperThere" : "suWrapperCopied")); } catch (e) { notifyError(e); }
  };
  return (
    <div className="su-body su-how">
      <section className="su-block" aria-label={t("lpWhere")}>
        <h4>{t("lpWhere")}</h4>
        <div className="seg su-where">{(["pc", "wrapper", "farm"] as const).map((w) => <button key={w} data-where={w} className={where === w ? "on" : ""} aria-pressed={where === w}
          onClick={() => {
            // D4: this PC takes the farm's keys away (else the server reads the study as a farm's) - said, and undoable
            const gone = w === "pc" ? farmKeys(study).filter((k) => k !== "submit_returns" || study.launcher?.submit_returns !== "done") : [];
            edit((x) => setRun(x, { where: w }));
            if (gone.length) notify(t("suFarmKeysOff", { keys: gone.join(", ") }), "info", 9000);
          }}>{t(w === "pc" ? "suThisPc" : w === "wrapper" ? "suWrapper" : "suFarm")}</button>)}</div>
        {where === "wrapper" && <div className="card-next"><button className="btn outline sm su-wrapper-copy" onClick={() => { void copyWrapper(); }}>{t("suWrapperCopy")}</button></div>}
      </section>
      <section className="su-block" aria-label={t("suBlockCommand")}>
        <h4>{t(where === "pc" ? "suCommand" : where === "wrapper" ? "suCommandWrapper" : "suCommandFarm")}</h4>
        <Field num area value={joinCommand(study.launcher?.submit ?? [])} label={t("suCommand")} className="su-command"
          ph={where === "pc" ? "python sim.py {{params_file}}" : "python sweep_wrapper.py --list {{params_files}}"}
          onDone={(v) => edit((x) => setRun(x, { command: v }))} />
        <CommandPreview k={k} />
        <p className="card-meta">{where === "pc" && study.launcher?.submit?.length && !study.launcher.submit.some((a) => a.includes("{{params_file")) ? "" : t(where === "pc" ? "suRunHint" : where === "wrapper" ? "suWrapperHint" : "suFarmHint")}
          {where !== "farm" && <> <TryIt id={where === "wrapper" ? "wrapper" : (study.launcher?.local_workers ?? defaultWorkers()) > 1 ? "parallel" : "one_at_a_time"} /></>}</p>
        {where !== "pc" && <RoundEnds farm={where === "farm"} />}
      </section>
      <section className="su-block" aria-label={t("suBlockFolders")}>
        <h4>{t("suBlockFolders")}</h4>
        {where === "pc" && <label className="su-row" title={t("suProgramFolderTip")}>{t("suProgramFolder")}
          <Field num value={wd?.per_run ? "" : wd?.folder ?? ""} label={t("suProgramFolder")} className="su-program-folder" ph="C:/Tools/bin"
            onDone={(v) => edit((x) => setRunOptions(x, { folder: v }))} /></label>}
        <ResultsWhere />
      </section>
      {where === "pc" && <MoreOptions />}
    </div>
  );
}
