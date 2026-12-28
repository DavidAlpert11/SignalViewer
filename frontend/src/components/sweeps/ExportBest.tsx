/* Rule H6, in Results' first line: the page for the boss, the best, the best 10 or all that hold as CSV or Excel - each with its inputs, results,
   rounds, how many scenarios and the command that runs it - and the command of the best alone. The rows are the server's
   (/api/sweep/best). */
import { marked } from "../../i18n/drawn";
import { useT, type TFn } from "../../i18n";
import { pickPath, useApp, type MenuItem } from "../../store";
import { bestIndex } from "../../sweeps/best";
import { heldOf, partOf } from "../../sweeps/coverage";
import { fileOf, setSaid, type Conclusion } from "../../sweeps/conclusion";
import { labelOf } from "../../sweeps/scales";
import { notify, notifyError } from "../../sweeps/notify";
import { useSweeps, wireQuestion, type Study } from "../../sweeps/state";
import { useStudyPanel } from "../../sweeps/studyStore";
import { stripApi, type Which } from "../../sweeps/stripApi";
import { iso, stem } from "../../sweeps/stripText";
import { namedOf } from "../../sweeps/readyTables";
import { atColumn, tableRows } from "../../sweeps/view";
import { openUnder, rankingItems } from "./exportMenus";

const TOP = 10, KINDS = [".csv", ".xlsx"] as const;
const askOf = (study: Study, which: Which, per_run = false, each = false) => {
  const c = useStudyPanel.getState();
  return { id: study.tableId, question: wireQuestion(study), which, n: TOP, ...(per_run ? { per_run } : {}), ...(each ? { each } : {}), ...(fileOf(study) && c.study ? { study: c.study, study_path: c.path } : {}) };
};
async function save(t: TFn, study: Study, which: Which, ext: ".csv" | ".xlsx", per_run = false, each = false): Promise<void> {
  const p = await pickPath({ mode: "save", title: t("tpExport"), exts: [ext, ...KINDS.filter((x) => x !== ext)], defaultName: `${stem(study.savedAs || namedOf(study))}_${per_run ? "best_runs" : each ? `best_${TOP}_each` : which === "top" ? `best_${TOP}` : which}${ext}` });
  if (!p) return;
  const r = await stripApi.bestExport(askOf(study, which, per_run, each), p);
  notify(t("tpExDone", { n: r.rows, path: r.path }) + (r.problem ? ` ${r.problem}` : ""));
  useSweeps.getState().journal("export", { path: r.path, n: r.rows });
}
/** ✓'s command once one is chosen, else ★'s - the menu says whose. */
async function copyCommand(t: TFn, study: Study, set?: Record<string, unknown>): Promise<void> {
  const r = await stripApi.best({ ...askOf(study, "best"), ...(set ? { set } : {}) }), at = r.columns.findIndex((c) => c.group === "command"), cmd = at < 0 ? "" : String(r.rows[0]?.[at] ?? "");
  if (!cmd) { notify(r.problem || t("tpExNoCommand"), "error"); return; }
  await navigator.clipboard.writeText(cmd);
  notify(t("tpExCopied", { cmd: iso(cmd) }), "info", 9000);
}

const starSet = (s: Study): Record<string, unknown> => { const i = bestIndex(s); return i < 0 ? {} : Object.fromEntries((s.answer?.sets ?? []).filter((c) => c.group === "param").map((c) => [c.name, labelOf(c, c.values[i])])); };

export default function ExportBest({ study, c, onBoss }: { study: Study; c?: Conclusion | null; /** *Page for the boss* */ onBoss: () => void }) {
  const t = useT();
  const lang = useApp((x) => x.lang);
  // a best of all is ★; the best ten and all that hold are there also when each was measured in one scenario only (C4)
  const no = !study.answer || bestIndex(study) < 0, where = !!study.answer?.counts.where, none = no && !(where && heldOf(study) > 0);
  const chosen = c?.chosen?.now ? c.chosen : null, ac = atColumn(study), first = ac ? tableRows({ ...study, view: { ...study.view, tableSort: null, show: "all" } }, true).slice(0, TOP).map((i) => labelOf(ac, ac.values[i])) : [];
  const ten = ac && first.length > 1 && first.every((x) => x === first[0]) ? { h: marked`\u2068${ac.column ?? ""}\u2069`, v: first[0] } : null;
  const at = partOf(study)?.holds.join(" + ") ?? "";
  if (!study.answer) return null;
  // (some hold, and there is no star yet: runs did not come back - never "nothing meets the limits")
  const some = heldOf(study) > 0, why = none ? t(some ? "tpExNotYet" : "tpExNone") : undefined;
  const run = (f: () => Promise<void>) => () => { void f().catch(notifyError); };
  const both = (which: Which, each = false): MenuItem[] => [{ label: t("tpExCsv"), run: run(() => save(t, study, which, ".csv", false, each)) }, { label: t("tpExExcel"), run: run(() => save(t, study, which, ".xlsx", false, each)) }];
  const items: MenuItem[] = [
    { label: t("tpBoss"), title: t("tpBossTip"), cmd: "sw-boss", run: onBoss },
    { label: "", sep: true, run: () => {} },
    ...(no && where ? [] : [{ label: t("tpExBest"), disabled: none, why, run: () => {}, items: both("best") }]),
    { label: ten ? t("rhTenAt", { n: TOP, ...ten }) : t("tpExTop", { n: TOP }), disabled: none, why, run: () => {}, items: both("top") },
    ...(where && at ? [{ label: t("rvExTopEach", { n: TOP, h: at }), disabled: none, why, run: () => {}, items: both("top", true) }] : []),
    { label: t("tpExHolding", { n: heldOf(study).toLocaleString(lang === "he" ? "he-IL" : "en-US") }), disabled: !some, why: some ? undefined : t("tpExNone"), run: () => {}, items: both("holding") },
    ...(no && where ? [] : [{ label: t("tpExRuns"), disabled: none, why, run: run(() => save(t, study, "best", ".csv", true)) }]),
    { label: t("tpExRanking"), run: () => {}, items: rankingItems(t, study, -1, lang) },
    // (a ready table has no program: no command to copy)
    ...(study.studyTable ? [{ label: "", sep: true, run: () => {} }, { label: t("rvCopyOf", { mark: chosen ? "✓" : "★", set: chosen ? setSaid(chosen.set, chosen.table) : setSaid(starSet(study)) }), disabled: !chosen && no, why: chosen ? undefined : why, run: run(() => copyCommand(t, study, chosen?.set)) }] : []),
    // SWP-3: File ▾'s Export… where it is used - several files into one folder
    { label: "", sep: true, run: () => {} },
    { label: t("fmExportMore"), title: t("ssSaveExportWhat"), run: () => useSweeps.setState({ exportOpen: true }) },
  ];
  return <button className="btn outline tp-export" data-act="export" onClick={(e) => openUnder(e, items)}>{t("swExportTable")} ▾</button>;
}
