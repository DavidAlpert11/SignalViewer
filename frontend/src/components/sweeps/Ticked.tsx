/* The combinations ticked in a table (T1.2, T3): run with a recording - which runs of each, the number on the button -, run
   again, or written out. A ready table has nothing that runs: only the list to take elsewhere. */
import { useState } from "react";
import { fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { canRun } from "../../sweeps/conclusion";
import { setsExact } from "../../sweeps/exactSets";
import { notifyError } from "../../sweeps/notify";
import { recordRuns } from "../../sweeps/record";
import { rerunItems, runTicked } from "../../sweeps/rerun";
import { goFlow, stepsNow } from "../../sweeps/goFlow";
import { exportSetTable } from "../../sweeps/setsExport";
import { setScreen } from "../../sweeps/screen";
import { useSweeps, type Study } from "../../sweeps/state";
import { activeColumns } from "../../sweeps/view";
import { openUnder } from "./exportMenus";
import { saveStudyDialog } from "./StudyPanel";

export default function Ticked({ study, n }: { study: Study; n: number }) {
  const t = useT(), lang = useApp((s) => s.lang);
  const [many, setMany] = useState<"worst" | "all">("worst");
  const [busy, setBusy] = useState(false);
  const sets = study.view.rerun, runs = canRun(study) && sets.length > 0, combos = study.answer?.counts.combos ?? 1;
  const holds = activeColumns(study, "hold"), h = holds.length === 1 ? holds[0] : "";
  const words = { worst: h ? t("rvInWorst", { h }) : t("rvInWorstAny"), all: h ? t("rvInAll", { h }) : t("rvInAllAny") };
  const record = async () => {
    setBusy(true);
    try { await recordRuns(t, study, await setsExact(study, sets), many, () => saveStudyDialog(t)); } catch (e) { notifyError(e); } finally { setBusy(false); }
  };
  return (
    <span className="sw-ticked fr-bar" role="status"><b>{t(n === 1 ? "rvTicked1" : "rvTicked", { n: fmtInt(n, lang) })}</b>
      {n <= 5 && !!study.question.goal && <button className={`btn ${runs ? "outline" : "primary sw-main-act"} sw-choose-ticked`} data-act="choose-ticked" onClick={() => { goFlow("results"); setScreen(study.tableId, { choosing: true, want: null }); }}>{t("rvChooseIt")}</button>}
      {runs && sets.length === 2 && n === 2 && !!study.studyTable && <button className="btn primary sw-main-act sw-why-two" onClick={() => { void setsExact(study, sets).then((two) => setScreen(study.tableId, { panel: "differ", differ: { sets: two } })).catch(notifyError); }}>{t("wdTitle")}</button>}
      {runs && <>
        <button className={`btn ${sets.length === 2 && n === 2 && !!study.studyTable ? "outline" : "primary sw-main-act"} sw-record-ticked`} disabled={busy} onClick={() => { void record(); }}>{t("rvRunRecorded", { n: fmtInt(many === "all" ? sets.length * combos : sets.length, lang) })}</button>
        {combos > 1 && <button className="btn outline" title={t("rvWhichScenario")} onClick={(e) => openUnder(e, (["worst", "all"] as const).map((k) => ({ label: words[k], checked: many === k, run: () => setMany(k) })))}>{words[many]} ▾</button>}
        <button className="btn outline sw-run-ticked" onClick={() => { void runTicked(t, study, () => saveStudyDialog(t)); }}>{t("rvRunThem")}</button></>}
      <button className="btn outline sw-export-ticked" onClick={(e) => { if (study.studyTable || stepsNow().includes("next")) openUnder(e, rerunItems(t)); else void exportSetTable(t, study, sets); }}>{study.studyTable || stepsNow().includes("next") ? `${t("rvExportRuns")} ▾` : t("rvExportThem")}</button>
      <button className="linklike" onClick={() => useSweeps.getState().setView({ rerun: [], rerunSplit: [] })}>{t("rvUntick")}</button>
    </span>
  );
}
