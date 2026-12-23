/* Rule H6, in Results' first line: the best, the best 10 or all that hold as CSV or Excel - each with its inputs, results,
   rounds, how many scenarios and the command that runs it - and the command of the best alone. The rows are the server's
   (/api/sweep/best). */
import { useT, type TFn } from "../../i18n";
import { pickPath, useApp, type MenuItem } from "../../store";
import { bestIndex } from "../../sweeps/best";
import { heldOf } from "../../sweeps/coverage";
import { notify, notifyError } from "../../sweeps/notify";
import { useSweeps, wireQuestion, type Study } from "../../sweeps/state";
import { useStudyPanel } from "../../sweeps/studyStore";
import { stripApi, type Which } from "../../sweeps/stripApi";
import { iso, stem } from "../../sweeps/stripText";
import { openMenu } from "../Overlays";

const TOP = 10;
const askOf = (study: Study, which: Which, per_run = false) => {
  const c = useStudyPanel.getState();
  return { id: study.tableId, question: wireQuestion(study), which, n: TOP, ...(per_run ? { per_run } : {}), ...(c.open && !c.demo && study.studyTable && c.study ? { study: c.study, study_path: c.path } : {}) };
};
async function save(t: TFn, study: Study, which: Which, ext: ".csv" | ".xlsx", per_run = false): Promise<void> {
  const p = await pickPath({ mode: "save", title: t("tpExport"), exts: [ext], defaultName: `${stem(study.name)}_${per_run ? "best_runs" : which === "top" ? `best_${TOP}` : which}${ext}` });
  if (!p) return;
  const r = await stripApi.bestExport(askOf(study, which, per_run), p);
  notify(t("tpExDone", { n: r.rows, path: r.path }) + (r.problem ? ` ${r.problem}` : ""));
  useSweeps.getState().journal("export", { path: r.path, n: r.rows });
}
async function copyCommand(t: TFn, study: Study): Promise<void> {
  const r = await stripApi.best(askOf(study, "best")), at = r.columns.findIndex((c) => c.group === "command"), cmd = at < 0 ? "" : String(r.rows[0]?.[at] ?? "");
  if (!cmd) { notify(r.problem || t("tpExNoCommand"), "error"); return; }
  await navigator.clipboard.writeText(cmd);
  notify(t("tpExCopied", { cmd: iso(cmd) }), "info", 9000);
}

export default function ExportBest({ study }: { study: Study }) {
  const t = useT();
  const lang = useApp((x) => x.lang);
  const none = !study.answer || bestIndex(study) < 0;
  if (!study.answer || !study.question.goal) return null;
  const run = (f: () => Promise<void>) => () => { void f().catch(notifyError); };
  const both = (which: Which): MenuItem[] => [{ label: t("tpExCsv"), run: run(() => save(t, study, which, ".csv")) }, { label: t("tpExExcel"), run: run(() => save(t, study, which, ".xlsx")) }];
  const items: MenuItem[] = [
    { label: t("tpExBest"), run: () => {}, items: both("best") },
    { label: t("tpExTop", { n: TOP }), run: () => {}, items: both("top") },
    { label: t("tpExHolding", { n: heldOf(study).toLocaleString(lang === "he" ? "he-IL" : "en-US") }), run: () => {}, items: both("holding") },
    { label: t("tpExRuns"), run: run(() => save(t, study, "best", ".csv", true)) },
    { label: t("tpExCopy"), sep: true, run: run(() => copyCommand(t, study)) },
  ];
  return <button className="btn outline tp-export" data-act="export-best" disabled={none} title={none ? t("tpExNone") : undefined} onClick={(e) => {
    const r = e.currentTarget.getBoundingClientRect();
    openMenu({ clientX: r.left, clientY: r.bottom + 4, preventDefault() {}, stopPropagation() {} } as React.MouseEvent, items);
  }}>{t("tpExport")} ▾</button>;
}
