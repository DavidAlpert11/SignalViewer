/* The parts of Columns a table has, the same for a ready table (RolesStep) and a study's own (PlanColumns). */
import { marked } from "../../i18n/drawn";
import type { TFn } from "../../i18n";
import type { PagePart } from "../../sweeps/columnsPage";
import type { Study } from "../../sweeps/state";
import { ResultsOnly } from "./ColumnCells";
import { goalName, GoalTabs } from "./GoalsStep";
import { Conditions, NewColumns } from "./RolesStep";
import TableTools from "./TableTools";

/** Several goals of a table: which one is on when there are. */
export function goalsPart(t: TFn, study: Study): PagePart {
  const q = study.question;
  return { id: "goals", title: t("ecGoals"), tip: t("ecTip_goals"), add: t("ecAdd_goals"), used: q.goals.length > 1 ? t("ecUseGoals", { n: q.goals.length, v: goalName(t, q.goals[q.active], q.active) }) : "", body: () => <GoalTabs study={study} /> };
}

/** What a table has beside its columns' kinds: which scenario values count, its new columns, its tools. `mark`: a study's
 *  own table - what only the results use is marked. */
export function tableParts(t: TFn, study: Study, mark = false): PagePart[] {
  const q = study.question, of = (n: string) => study.columns.find((c) => c.name === n)?.distinct ?? 0;
  const some = Object.entries(q.holdValues).filter(([, v]) => v?.length).map(([c, v]) => `${c} ${t("swKeptOf", { n: v.length, of: of(c) })}`);
  const tools = (q.rowFilter ? 1 : 0) + Object.keys({ ...(q.labels ?? {}), ...(q.units ?? {}) }).length + (q.cells ?? []).length + q.removed.length;
  return [
    { id: "scenarios", title: t("ecScenarioValues"), tip: t("ecTip_scenarios"), add: t("ecAdd_scenarios"), used: some.length ? t("ecUseScenarios", { v: some.join("; ") }) : "", body: () => <Conditions study={study} /> },
    { id: "new", title: t("swNewColumns"), tip: t("ecTip_new"), add: t("ecAdd_new"), used: q.derived.length ? t("ecUseNew", { v: marked`\u2068${q.derived.map((d) => d.name).join(", ")}\u2069` }) : "", body: () => <NewColumns study={study} mark={mark} /> },
    { id: "tools", title: t("swTableTools"), tip: t("ecTip_tools"), add: t("ecAdd_tools"), used: tools ? t("ecUseTools", { n: tools }) : "", mark: mark && <ResultsOnly />, body: () => <TableTools study={study} /> },
  ];
}
