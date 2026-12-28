/* How a run is started (the owner, 2026-12-28: "the line one edits first, and under it how a single run looks"): the
   command, the folder each run starts in and where the results go, all open - each with its help and what is wrong with it
   beside it; everything else is in *Advanced*. Each field is the study file's own launcher block, edited through
   editStudy - one Undo with the tables. */
import "../../styles/sweeps_columns.css";
import "../../styles/sweeps_command.css";
import { Field } from "./Field";
import { ResultsRow, StudyPlace } from "./Folders";
import { FieldHelp } from "./FieldHelp";
import { Opened } from "./Opened";
import { useT } from "../../i18n";
import { useAdvancedSaid } from "../../sweeps/advancedSaid";
import { pickPath } from "../../store";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { studyApi } from "../../sweeps/studyApi";
import { useCommands } from "../../sweeps/commands";
import { folderOf, programFile, programFolder, sameFolder, setStartsIn } from "../../sweeps/program";
import { notify, notifyError } from "../../sweeps/notify";
import { BY_NUMBER, commandText, defaultWorkers, farmKeys, joinCommand, portableFolder, resultsTold, runWhere, setByNumber, setFarmOptions, setMerge, setResults, setRun, setRunOptions } from "../../sweeps/setup";
import { Example } from "./Example";

const n = (v: string): number | null => (v.trim() === "" || !Number.isFinite(+v) ? null : +v);

/** EV2: how many runs run on this PC at once - one at a time or N (`local_workers`, 1 = one at a time). */
function HowMany() {
  const t = useT();
  const l = useStudyPanel((x) => x.study?.launcher) ?? {};
  // D4: not set - the server's default (this PC's cores less one, launcher.default_workers); a number typed overrides it
  const def = defaultWorkers(useStudyPanel((x) => x.loopProgress?.launcher?.default_workers));
  const workers = l.local_workers ?? def;
  // In parallel is at least two (a 2-core PC gave 1: the button set one at a time and nothing changed)
  const cores = Math.max(2, def);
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
          onDone={(v) => editStudy((x) => setRun(x, { where: "pc", workers: n(v) === null ? null : Math.max(1, Math.round(n(v)!)) }))} />
        <FieldHelp field="workers" onPut={(v) => editStudy((x) => setRun(x, { where: "pc", workers: Number(v) }))} /></label>}
      {!l.local_workers && <p className="card-meta su-workers-default" data-n={def}>{t("suWorkersDefaultHint", { n: def })}</p>}
    </div>
  );
}

/** EV2: a run that fails or takes too long - the time limit, how many tries again, then go on or stop the round. */
function OnFailure() {
  const t = useT();
  const l = useStudyPanel((x) => x.study?.launcher) ?? {};
  const of = l.on_fail ?? {};
  return (
    <div className="su-run-options">
      <label className="su-row" title={t("suTimeLimitTip")}>{t("suTimeLimit")}
        <Field num value={l.status?.run_timeout_s ? String(l.status.run_timeout_s) : ""} label={t("suTimeLimit")} className="su-timeout" ph={t("suNone")}
          onDone={(v) => editStudy((x) => setRunOptions(x, { timeout: n(v) }))} />
        <FieldHelp field="time_limit" onPut={(v) => editStudy((x) => setRunOptions(x, { timeout: n(v) }))} /></label>
      <label className="su-row">{t("suOnFail")}
        <Field num value={String(of.retries ?? 0)} label={t("suRetries")} className="su-retries"
          onDone={(v) => editStudy((x) => setRunOptions(x, { retries: Math.max(0, Math.round(n(v) ?? 0)) }))} /> {t("suRetriesThen")}</label>
      <div className="su-row">{t("suAfter")}
        <div className="seg su-then" role="group" aria-label={t("suAfter")}>
          {(["continue", "stop"] as const).map((th) => <button key={th} data-then={th} className={(of.then ?? "continue") === th ? "on" : ""}
            aria-pressed={(of.then ?? "continue") === th} title={t(th === "stop" ? "suThenStopTip" : "suThenGoOnTip")}
            onClick={() => editStudy((x) => setRunOptions(x, { then: th }))}>{t(th === "stop" ? "suThenStop" : "suThenGoOn")}</button>)}
        </div></div>
    </div>
  );
}

/** A run's own windows (the owner, 2026-12-28: they opened and closed all the time): hidden, unless the program asks something. */
function Windows() {
  const t = useT();
  const shown = useStudyPanel((x) => x.study?.launcher?.windows) === "shown";
  return (
    <div className="su-row" title={t("suWindowsTip")}>{t("suWindows")}
      <div className="seg su-windows" role="group" aria-label={t("suWindows")}>
        {[false, true].map((s) => <button key={String(s)} data-windows={s ? "shown" : "hidden"} className={shown === s ? "on" : ""} aria-pressed={shown === s}
          onClick={() => editStudy((x) => setRunOptions(x, { shown: s }))}>{t(s ? "suWindowsShow" : "suWindowsHide")}</button>)}
      </div></div>
  );
}

/** EV2: a work folder per run, kept or deleted. */
function WorkFolder() {
  const t = useT();
  const wd = useStudyPanel((x) => x.study?.launcher?.workdir) ?? {};
  return (
    <div className="su-run-options">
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
        onChange={(e) => set({ on: e.target.checked })} /> {t("suNum")}</label>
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

/** Everything a first run does not need, opened by its button. children: what is of the rounds (RunPanel). */
export function Advanced({ children, onClose }: { children?: React.ReactNode; onClose: () => void }) {
  const t = useT();
  const study = useStudyPanel((x) => x.study);
  const path = useStudyPanel((x) => x.path);
  const said = useAdvancedSaid();
  if (!study) return null;
  const where = runWhere(study);
  const copyWrapper = async () => {
    if (!path) { notify(t("suWrapperSaveFirst"), "error"); return; }
    try { notify(t((await studyApi.copyWrapper(path)).existed ? "suWrapperThere" : "suWrapperCopied")); } catch (e) { notifyError(e); }
  };
  return (
    <Opened title={t("rvAdvanced", { said })} className="su-more rn-adv" onClose={onClose}>
      <div className="rn-adv-body">
        {where === "pc" && <section data-group="how-many" aria-label={t("adHowMany")}><h4>{t("adHowMany")}</h4><HowMany /></section>}
        {where === "pc" && <section data-group="on-fail" aria-label={t("adOnFail")}><h4>{t("adOnFail")}</h4><OnFailure /></section>}
        <section data-group="where" aria-label={t("lpWhere")}>
          <h4>{t("lpWhere")}</h4>
          <div className="seg su-where">{(["pc", "wrapper", "farm"] as const).map((w) => <button key={w} data-where={w} className={where === w ? "on" : ""} aria-pressed={where === w}
            onClick={() => {
              // D4: this PC takes the farm's keys away (else the server reads the study as a farm's) - said, and undoable
              const gone = w === "pc" ? farmKeys(study).filter((k) => k !== "submit_returns" || study.launcher?.submit_returns !== "done") : [];
              editStudy((x) => setRun(x, { where: w }));
              if (gone.length) notify(t("suFarmKeysOff", { keys: gone.join(", ") }), "info", 9000);
            }}>{t(w === "pc" ? "suThisPc" : w === "wrapper" ? "suWrapper" : "suFarm")}</button>)}</div>
          {where !== "pc" && <p className="card-meta">{t(where === "wrapper" ? "suWrapperHint" : "suFarmHint")}</p>}
          {where === "wrapper" && <button className="btn outline sm su-wrapper-copy" onClick={() => { void copyWrapper(); }}>{t("suWrapperCopy")}</button>}
          {where !== "pc" && <RoundEnds farm={where === "farm"} />}
        </section>
        <section data-group="reading" aria-label={t("rnReading")}><h4>{t("rnReading")}</h4><ResultsMore /></section>
        {children}
        {where === "pc" && <section data-group="each-run" aria-label={t("rnEachRun")}><h4>{t("rnEachRun")}</h4><Windows /><WorkFolder /><ByNumber /></section>}
        <section data-group="study" aria-label={t("foStudy")}><h4>{t("foStudy")}</h4><StudyPlace /></section>
      </div>
    </Opened>
  );
}

/** C2-C5 (and C3: a warning, not a hidden default - a farm's round may rightly take days): how a wrapper's or a farm's
 *  round ends - its time limit; for a farm, what its submit command's return means, a failure marker, the queue check
 *  and the cancel command Stop now runs. Each a key of the study's launcher block (svcore/launch/basics.py farm_settings). */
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
          <Field num value={l.status?.failed_glob ?? ""} label={t("suFailedGlob")} className="su-failed-glob"
            onDone={(v) => set({ failedGlob: v })} /><Example say="files" text="results/{{table}}/{{run_id}}.failed" /></label>
        <label className="su-wide" title={t("suPollTip")}>{t("suPoll")}
          <Field num value={pollText} label={t("suPoll")} className="su-poll" onDone={(v) => set({ poll: v })} /><Example say="queue" text="squeue -h -o %j" /></label>
        {!!pollText && <label className="su-row">{t("suPollMatch")}
          <Field num value={poll.match ?? ""} label={t("suPollMatch")} className="su-poll-match" onDone={(v) => set({ pollMatch: v })} /><Example say="match" text="{{run_id}}" /></label>}
        <label className="su-wide" title={t("suCancelTip")}>{t("suCancel")}
          <Field num value={commandText(l.cancel)} label={t("suCancel")} className="su-cancel" onDone={(v) => set({ cancel: v })} /><Example say="cancel" text="scancel --name {{run_id}}" /></label>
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
        </div></div>
      {by === "file" && <label className="su-row">{t("suMergeFile")}
        <Field num value={m.file ?? ""} label={t("suMergeFile")} className="su-merge-file" onDone={(v) => editStudy((x) => setMerge(x, { file: v }))} /></label>}
      {by === "command" && <label className="su-wide">{t("suMergeCommand")}
        <Field num value={joinCommand(m.command ?? [])} label={t("suMergeCommand")} className="su-merge-command"
          onDone={(v) => editStudy((x) => setMerge(x, { command: v }))} /></label>}
      {by !== "app" && <p className="card-meta">{t(by === "file" ? "suMergeFileHint" : "suMergeCommandHint")}</p>}
    </>
  );
}

/** Where each run starts: the round's own folder, the program's (named), or one chosen - and under the list the folder it
 *  means. The study's one `launcher.workdir.folder`. */
function StartsIn({ k }: { k: number }) {
  const t = useT();
  const study = useStudyPanel((x) => x.study)!;
  const path = useStudyPanel((x) => x.path);
  const { p } = useCommands(true, k);
  const exe = p?.program?.found ? folderOf(p.program.path) : "", full = p?.folders?.program_dir ?? "", home = path ? p?.folders?.study_dir ?? "" : "";
  const folder = programFolder(study), wd = study.launcher?.workdir;
  const own = exe || folderOf(programFile(study));
  const at = folder ? full || folder : "";
  const choice = wd?.per_run ? "" : wd?.in_program && !folder ? "program" : !folder ? "round" : own && sameFolder(at, own) ? "program" : "other";
  // (not saved yet: the round's folder is not known)
  const means = wd?.per_run ? "" : choice === "round" ? (path ? p?.folders?.start ?? "" : "") : at || own;
  const start = (to: string, resolved: string) => editStudy((x) => setStartsIn(x, to, resolved, own));
  const pick = async () => {
    const got = await pickPath({ mode: "folder", title: t("siChooseTitle"), startIn: at || own || home || undefined });
    if (got) start(home ? portableFolder(got, home) : got, got);
  };
  return (
    <div className="rn-row rn-starts">
      <span className="rn-label" title={t("suProgramFolderTip")}>{t("rnStartsIn")} <FieldHelp field="program_folder" /></span>
      <div className="rn-value">
        <select className="su-starts" aria-label={t("rnStartsIn")} data-choice={choice} value={choice}
          onChange={(e) => { const to = e.target.value; if (to === "round") start("", ""); else if (to === "program") start(home ? portableFolder(own, home) : own, own); else if (to === "pick") void pick(); }}>
          {!choice && <option value="">–</option>}
          <option value="round">{t("siRound")}</option>
          {(own || choice === "program") && <option value="program">{t("siProgram")}{own ? ` (${own.replace(/[\\/]+$/, "").split(/[\\/]/).pop()})` : ""}</option>}
          {choice === "other" && <option value="other">{t("siOther")}</option>}
          <option value="pick">{t("siChoose")}</option>
        </select>
        {wd?.per_run ? <span className="hint">{t("siEach")}</span>
          : !!means && <span className="su-starts-run"><span className="card-meta">{t("rxStartsAt")}</span> <code className="su-starts-at" dir="ltr" title={means}><bdi>{means}</bdi></code></span>}
      </div>
    </div>
  );
}

/** How to run (the study's launcher), all of it open: the command (children: CommandRow), where runs start, where the
 *  results go. */
export function RunHow({ k, children }: { k: number; children: React.ReactNode }) {
  const study = useStudyPanel((x) => x.study);
  if (!study) return null;
  return (
    <section className="card rc-how">
      {children}
      {runWhere(study) === "pc" && <StartsIn k={k} />}
      <ResultsRow k={k} />
    </section>
  );
}
