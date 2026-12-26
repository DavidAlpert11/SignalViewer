/* What Results' *More* leads to: what people need, in front; what is a second way to something on the screen, or that nobody
   missed when five people tested it, under *All tools…* (the owner, 2026-12-25). Nothing that cannot apply to the study in hand is in
   either. The command palette has all of it by the same names (SweepsArea). */
import { fmtInt, type TFn } from "../i18n";
import { useApp, type MenuItem } from "../store";
import { heldOf, partOf } from "./coverage";
import { onStudy } from "./keptStudies";
import { compared } from "./readyTables";
import { setScreen, type Panel } from "./screen";
import { showChart, showPareto } from "./showPareto";
import { useSweeps, type Study } from "./state";
import { useStudyPanel } from "./studyStore";

/** Decide goes column by column: is there one to decide by - an assumption, a scenario, the table? (An input is *What if…?* and the design choices.) */
export const decidesBy = (s: Study): boolean => compared(s) || s.columns.some((c) => c.role === "hold" && !s.question.removed.includes(c.name) && c.distinct > 1);

export type ToolId = "choices" | "why" | "goals" | "tradeoff" | "decide" | "split" | "together" | "charts" | "journal" | "som" | "pca";
export interface Tool { id: ToolId; item: MenuItem; /** needed: beside the best's own line, before *Look further* */ first?: boolean }

export function resultsTools(t: TFn, study: Study): { front: Tool[]; all: Tool[] } {
  const q = study.question, a = study.answer, lang = useApp.getState().lang;
  if (!a) return { front: [], all: [] };
  const view = (center: "lines" | "charts" | "across") => useSweeps.getState().setView({ step: "results", center });
  const to = (panel: Panel) => () => { view("lines"); setScreen(study.tableId, { panel }); };
  const fails = q.conditions.length ? (a.counts.judged ?? a.counts.sets) - heldOf(study) : 0;
  const split = !!q.split && study.columns.some((x) => x.name === q.split && x.role === "hold");
  const file = useStudyPanel.getState(), together = onStudy(useSweeps.getState()) && !file.demo && (file.study?.tables.length ?? 0) > 1;
  const decide: Tool = { id: "decide", item: { label: t("rvDecide"), run: () => view("across") } }, byColumn = decidesBy(study);
  const front: (Tool | false)[] = [
    !!q.options && { id: "choices", first: true, item: { label: t("rvChoices"), run: to("choices") } },
    fails > 0 && !partOf(study) && { id: "why", first: true, item: { label: t("rvWhyOthers", { n: fmtInt(fails, lang) }), run: to("why") } },
    q.goals.length > 1 && { id: "goals", first: true, item: { label: t("rvGoals"), run: to("goals") } },
    q.objectives.length > 1 && { id: "tradeoff", item: { label: t("rvTradeOff"), run: () => showPareto(study) } },
    byColumn && decide,
    split && { id: "split", item: { label: t("rvSplit", { c: q.split! }), run: to("split") } },
    together && { id: "together", item: { label: t("rvTogether"), run: () => useSweeps.setState({ part: "together" }) } },
    { id: "charts", item: { label: t("rvCharts"), run: () => view("charts") } },
  ];
  const all: (Tool | false)[] = [
    !byColumn && decide,
    { id: "journal", item: { label: t("rvJournal"), run: to("journal") } },
    { id: "pca", item: { label: t("swPanePca"), run: () => showChart(study, "pca") } },
    { id: "som", item: { label: t("swPaneSom"), run: () => showChart(study, "som") } },
  ];
  const there = (x: (Tool | false)[]) => x.filter((y): y is Tool => !!y);
  return { front: there(front), all: there(all) };
}
