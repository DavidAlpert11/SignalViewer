/* RN-2 (the owner, 2026-12-23: "it was hard to find, in all the clutter of Run settings, where each thing goes"): how a
   run is started, as three cards in a row - 1 The program, 2 The command, 3 The results (Folders.tsx) - and everything
   else in one fold, Advanced options, whose closed line says what differs from the usual. Each field is the study file's
   own launcher block, edited through editStudy - one Undo with the tables. */
import { TryIt } from "./CaseChecklist";
import { Field } from "./Field";
import { ResultsCard, StudyPlace } from "./Folders";
import { CommandTools, ReadyCommands } from "./CommandTools";
import { CommandField } from "./CommandField";
import { useRef } from "react";
import { useT } from "../../i18n";
import { pickPath } from "../../store";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { studyApi } from "../../sweeps/studyApi";
import { useCommands } from "../../sweeps/commands";
import { programFolder, programText, restText, setProgram, setRest } from "../../sweeps/program";
import { notify, notifyError } from "../../sweeps/notify";
import { BY_NUMBER, commandText, defaultWorkers, farmKeys, fixOnePlace, joinCommand, resultsTold, runWhere, setByNumber, setFarmOptions, setMerge, setResults, setRun, setRunOptions } from "../../sweeps/setup";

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
      <label className="su-row" title={t("suProgramFolderTip")}>{t("rnStartsIn")}
        <Field num value={programFolder({ launcher: l } as Parameters<typeof programFolder>[0])} label={t("rnStartsIn")} className="su-program-folder" ph={t("rnStartsInPh")}
          onDone={(v) => editStudy((x) => setRunOptions(x, { folder: v }))} /></label>
      {/* the program folder does the same: shown only where a study already says it */}
      {wd.in_program && !wd.per_run && !wd.folder && <label className="su-check" title={t("suInProgramTip")}><input type="checkbox" className="su-in-program" checked
        onChange={() => editStudy((x) => setRunOptions(x, { inProgram: false }))} /> {t("suInProgram")}</label>}
      <label className="su-check" title={t("suWorkdirTip")}><input type="checkbox" className="su-workdir" checked={!!wd.per_run}
        onChange={(e) => editStudy((x) => setRunOptions(x, { perRun: e.target.checked }))} /> {t("suWorkdir")}</label>
      {wd.per_run && <div className="seg su-keep" role="group" aria-label={t("suWorkdir")}>
        {[true, false].map((k) => <button key={String(k)} data-keep={k ? "keep" : "delete"} className={(wd.keep !== false) === k ? "on" : ""}
          aria-pressed={(wd.keep !== false) === k} onClick={() => editStudy((x) => setRunOptions(x, { keep: k }))}>{t(k ? "suKeep" : "suDelete")}</button>)}
      </div>}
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

/** What of Advanced options is not as usual, in a few words: said on its closed title. */
function useSaid(): string[] {
  const t = useT();
  const study = useStudyPanel((x) => x.study);
  const def = defaultWorkers(useStudyPanel((x) => x.loopProgress?.launcher?.default_workers));
  if (!study) return [];
  const l = study.launcher ?? {}, where = runWhere(study), pc = where === "pc", w = l.local_workers ?? def;
  return [where === "wrapper" ? t("suWrapper") : where === "farm" ? t("suFarm") : "",
    pc && l.local_workers ? (w > 1 ? t("suMoreParallel", { n: String(w) }) : t("suOneAtATime")) : "",
    pc && l.status?.run_timeout_s ? `${t("suTimeLimit")}: ${l.status.run_timeout_s}` : "",
    pc && l.on_fail?.retries ? `${t("suOnFail")}: ${l.on_fail.retries}` : "", pc && l.on_fail?.then === "stop" ? t("rnSaidStop") : "",
    pc && l.workdir?.per_run ? t("suWorkdir") : "", pc && l.by_number ? t("suNum") : "", pc && l.results?.relative ? t("rnSaidRelative") : "",
    (l.merge?.by ?? "app") !== "app" ? `${t("suMerge")}: ${t(`suMerge_${l.merge!.by!}`)}` : "", !pc && l.status?.timeout_s ? `${t("suRoundLimit")}: ${l.status.timeout_s}` : ""].filter(Boolean);
}

/** Everything of how a run is started that a first run does not need, in one fold. */
function Advanced() {
  const t = useT();
  const study = useStudyPanel((x) => x.study);
  const path = useStudyPanel((x) => x.path);
  const def = defaultWorkers(useStudyPanel((x) => x.loopProgress?.launcher?.default_workers));
  const said = useSaid();
  if (!study) return null;
  const where = runWhere(study);
  const copyWrapper = async () => {
    if (!path) { notify(t("suWrapperSaveFirst"), "error"); return; }
    try { notify(t((await studyApi.copyWrapper(path)).existed ? "suWrapperThere" : "suWrapperCopied")); } catch (e) { notifyError(e); }
  };
  return (
    <details className="su-more rn-adv">
      <summary>{t("rnAdvanced")} <span className="card-meta su-more-said">{said.length ? said.join(" · ") : t("rnAdvUsual", { n: def })}</span></summary>
      <div className="rn-adv-body">
        <section aria-label={t("lpWhere")}>
          <h4>{t("lpWhere")}</h4>
          <div className="seg su-where">{(["pc", "wrapper", "farm"] as const).map((w) => <button key={w} data-where={w} className={where === w ? "on" : ""} aria-pressed={where === w}
            onClick={() => {
              // D4: this PC takes the farm's keys away (else the server reads the study as a farm's) - said, and undoable
              const gone = w === "pc" ? farmKeys(study).filter((k) => k !== "submit_returns" || study.launcher?.submit_returns !== "done") : [];
              editStudy((x) => setRun(x, { where: w }));
              if (gone.length) notify(t("suFarmKeysOff", { keys: gone.join(", ") }), "info", 9000);
            }}>{t(w === "pc" ? "suThisPc" : w === "wrapper" ? "suWrapper" : "suFarm")}</button>)}</div>
          {where !== "farm" && <TryIt id={where === "wrapper" ? "wrapper" : (study.launcher?.local_workers ?? def) > 1 ? "parallel" : "one_at_a_time"} />}
          {where !== "pc" && <p className="card-meta">{t(where === "wrapper" ? "suWrapperHint" : "suFarmHint")}</p>}
          {where === "wrapper" && <button className="btn outline sm su-wrapper-copy" onClick={() => { void copyWrapper(); }}>{t("suWrapperCopy")}</button>}
          {where !== "pc" && <RoundEnds farm={where === "farm"} />}
        </section>
        {where === "pc" && <section aria-label={t("rnEachRun")}><h4>{t("rnEachRun")}</h4><RunOptions /></section>}
        <section aria-label={t("rnReading")}><h4>{t("rnReading")}</h4><ResultsMore /></section>
        <section aria-label={t("foStudy")}>
          {where === "pc" && <><h4>{t("suNum")}</h4><ByNumber /></>}
          <h4>{t("foStudy")}</h4><StudyPlace />
        </section>
      </div>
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

/** EV3 / SM-E19: how the command gets the results folder (full or relative), who makes the round's table, and how rows are
 *  matched to runs. */
function ResultsMore() {
  const t = useT();
  const study = useStudyPanel((x) => x.study);
  const r = study?.launcher?.results ?? {};
  return (
    <div className="su-results-more">
      {study && runWhere(study) === "pc" && <div className="su-row" title={t("suSendPathTip")}>{t("suSendPath")}
        <div className="seg su-send-path" role="group" aria-label={t("suSendPath")}>
          {([false, true] as const).map((v) => <button key={String(v)} data-path={v ? "relative" : "full"} className={!!r.relative === v ? "on" : ""} aria-pressed={!!r.relative === v}
            onClick={() => editStudy((x) => setResults(x, { relative: v }))}>{t(v ? "suSendRelative" : "suSendFull")}</button>)}
        </div></div>}
      <MergeHow />
      <details><summary className="card-meta">{t("suResultsHow")}</summary>
        <p className="card-meta">{t("suResultsHint")}</p>
        {!!study && resultsTold(study) && <p className="card-meta su-results-tell" data-told="1">{t("suResultsTold")}</p>}</details>
    </div>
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

/** Card 1: the program - one field; its folder is where each run starts. The server says whether it is there. */
function ProgramCard({ k }: { k: number }) {
  const t = useT();
  const study = useStudyPanel((x) => x.study)!;
  const path = useStudyPanel((x) => x.path);
  const { p } = useCommands(true, k);
  const pc = runWhere(study) === "pc", home = path ? p?.folders?.study_dir ?? "" : "";
  const text = programText(study), found = p?.program?.found;
  const browse = async () => {
    const file = await pickPath({ mode: "open", title: t("rnProgramPick"), exts: [""] });      // any file: a program has any ending, or none
    if (file) editStudy((x) => setProgram(x, /\s/.test(file) ? `"${file}"` : file, home));
  };
  const cwd = p?.runs[0]?.cwd ?? "";
  return (
    <section className="card rn-card rn-program" data-found={found === true ? "1" : found === false ? "0" : ""} aria-label={t("rnProgram")}>
      <h4 className="card-title">{t("rnProgram")}</h4>
      <div className="rn-field">
        <Field num value={text} label={t("rnProgram")} className="su-program" ph={pc ? "C:/Tools/bin/Program.exe" : "sbatch"} onDone={(v) => editStudy((x) => setProgram(x, v))} />
        <button className="btn outline sm fo-browse" onClick={() => { void browse(); }}>{t("foBrowse")}</button>
      </div>
      {!text ? <p className="card-meta">{t("rnProgramHint")}</p>
        : !pc ? <p className="card-meta">{t(runWhere(study) === "wrapper" ? "lpWrapper" : "lpFarm")}</p>
          : found === false ? <p className="card-meta sw-error rn-found" role="note">✗ {t("rnNotFound", { p: `\u2068${p?.program?.path ?? ""}\u2069` })}</p>
            : found ? <p className="card-meta rn-found ok">✓ {t("rnFound")}{" "}<code dir="ltr" title={cwd}><bdi>{cwd}</bdi></code></p>
              : <p className="card-meta">{t("rnProgramHint")}</p>}
    </section>
  );
}

/** Card 2: the command - what follows the program, with its helpers. */
function CommandCard({ k }: { k: number }) {
  const t = useT();
  const study = useStudyPanel((x) => x.study)!;
  const place = useCommands(true, k).p?.one_place;
  const caret = useRef<[number, number] | null>(null);
  const where = runWhere(study);
  return (
    <section className="card rn-card rn-command" aria-label={t("rnCommand")}>
      <div className="rn-card-head"><h4 className="card-title">{t(where === "pc" ? "rnCommand" : where === "wrapper" ? "rnCommandWrapper" : "rnCommandFarm")}</h4>
        <CommandTools caret={() => caret.current} onCaret={(at) => { caret.current = at; }} /></div>
      <CommandField onCaret={(at) => { caret.current = at; }} value={restText(study)} label={t("rnCommand")}
        ph={where === "pc" ? "-o {{results_dir}} {{param_pairs}}" : "--list {{params_files}}"}
        onDone={(v) => editStudy((x) => setRest(x, v))} />
      {/* D4: every run would write to one place: said here with what to write instead; the run button is grey meanwhile */}
      {place && <p className="card-meta sw-error rn-one-place" role="alert" data-code={place.code}>
        {t(`opWhy_${place.code}`, { w: `\u2068${place.words}\u2069` })}{" "}
        <button className="btn outline sm rn-one-place-fix" onClick={() => editStudy((x) => fixOnePlace(x, place.fixes))}>
          {t("opFix", { p: `\u2068${place.fixes.map((f) => f.put).join(" ")}\u2069` })}</button></p>}
      {where === "pc" && study.launcher?.submit?.some((a) => a.includes("{{params_file")) && <p className="card-meta">{t("suRunHint")}</p>}
    </section>
  );
}

/** How to run (the study's launcher): the three cards, and the rest folded. */
export function RunHow({ k }: { k: number }) {
  const study = useStudyPanel((x) => x.study);
  if (!study) return null;
  return (
    <div className="rc-how">
      <div className="rn-cards"><ProgramCard k={k} /><CommandCard k={k} /><ResultsCard k={k} /></div>
      <ReadyCommands />
      <Advanced />
    </div>
  );
}
