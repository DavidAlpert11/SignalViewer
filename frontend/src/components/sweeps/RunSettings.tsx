/* EV0c (owner, 2026-12-12: "the goal is not chosen yet - why send a round from Columns?"): how a run is started is
   Next runs' (step 5, after Columns and Goal) - this PC / a wrapper / a farm, the command, the workers. It was part 3
   of *Send runs* (SetupView, gone: parts 1-2 are the Columns grid, Send round 1 the Next round card's button). Each
   field is the study file's own launcher block, edited through editStudy - one Undo with the tables. */
import { useT } from "../../i18n";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { studyApi } from "../../sweeps/studyApi";
import { notify, notifyError } from "../../sweeps/notify";
import { joinCommand, runWhere, setRun } from "../../sweeps/setup";

/** A text field written when it is left; it shows the stored value again after an undo (key = the value). */
export function Field({ value, onDone, label, ph, className, num }: { value: string; onDone: (v: string) => void; label: string; ph?: string; className?: string; num?: boolean }) {
  return <input key={value} className={`su-in${num ? " num" : ""}${className ? " " + className : ""}`} defaultValue={value} aria-label={label} placeholder={ph}
    dir={num ? "ltr" : undefined} onBlur={(e) => { if (e.target.value !== value) onDone(e.target.value); }}
    onKeyDown={(e) => { if (e.key === "Enter") (e.target as HTMLInputElement).blur(); }} />;
}
const n = (v: string): number | null => (v.trim() === "" || !Number.isFinite(+v) ? null : +v);

/** How to run (the study's launcher): this PC, a wrapper or a farm, the command, the workers - Send runs' part 3. */
export function RunHow() {
  const t = useT();
  const study = useStudyPanel((x) => x.study);
  if (!study) return null;
  const where = runWhere(study);
  const path = useStudyPanel.getState().path;
  const edit = (f: Parameters<typeof editStudy>[0]) => editStudy(f);
  const copyWrapper = async () => {
    if (!path) { notify(t("suWrapperSaveFirst"), "error"); return; }
    try { notify(t((await studyApi.copyWrapper(path)).existed ? "suWrapperThere" : "suWrapperCopied")); } catch (e) { notifyError(e); }
  };
  return (
    <div className="su-body su-how">
      <div className="seg su-where">{(["pc", "wrapper", "farm"] as const).map((w) => <button key={w} data-where={w} className={where === w ? "on" : ""} aria-pressed={where === w}
        onClick={() => edit((x) => setRun(x, { where: w }))}>{t(w === "pc" ? "suThisPc" : w === "wrapper" ? "suWrapper" : "suFarm")}</button>)}</div>
      <label className="su-wide">{t(where === "pc" ? "suCommand" : where === "wrapper" ? "suCommandWrapper" : "suCommandFarm")}
        <Field num value={joinCommand(study.launcher?.submit ?? [])} label={t("suCommand")} className="su-command"
          ph={where === "pc" ? "python sim.py {{params_file}}" : "python sweep_wrapper.py --list {{params_files}}"}
          onDone={(v) => edit((x) => setRun(x, { command: v }))} /></label>
      {where === "pc" && <label className="su-row">{t("suWorkers")}
        <Field num value={String(study.launcher?.local_workers ?? 2)} label={t("suWorkers")} className="su-workers"
          onDone={(v) => edit((x) => setRun(x, { where: "pc", workers: Math.max(1, Math.round(n(v) ?? 2)) }))} /></label>}
      <p className="card-meta">{t(where === "pc" ? "suRunHint" : where === "wrapper" ? "suWrapperHint" : "suFarmHint")}</p>
      {where === "wrapper" && <div className="card-next"><button className="btn outline sm su-wrapper-copy" onClick={() => { void copyWrapper(); }}>{t("suWrapperCopy")}</button></div>}
    </div>
  );
}
