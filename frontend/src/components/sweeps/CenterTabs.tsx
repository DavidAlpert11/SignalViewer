/* Results' views (SF): the ranking, charts made from the columns, Decide, and - in a study of several systems - the
   systems together (PLAN 2026-11-16 §7a). The lines are Data's: one plot, one place. */
import { useT } from "../../i18n";
import { normCenter } from "../../sweeps/model";
import { runMore, runStepOf } from "../../sweeps/goFlow";
import { useSweeps, type Study } from "../../sweeps/state";

/** The study file's systems together - a tab of Results when it has two or more (not the demo: its page is one). */
function useTogether(): boolean {
  return useSweeps((s) => s.common.open && !s.common.demo && (s.common.study?.tables.length ?? 0) >= 2);
}

export default function CenterTabs({ study }: { study: Study }) {
  const t = useT();
  const v = study.view;
  const st = useSweeps.getState();
  const c = normCenter(v.center);
  const together = useTogether();
  const tab = (key: string, on: boolean, label: string, go: () => void) => (
    <button key={key} role="tab" data-tab={key} aria-selected={on} className={on ? "on" : ""} onClick={go}>{label}</button>
  );
  const runs = useSweeps(runStepOf);
  return (
    <div className="sw-center-tabs" role="tablist">
      {tab("ranking", c === "lines", t("sfRanking"), () => st.setView({ center: "lines" }))}
      {tab("charts", c === "charts", t("swCenterCharts"), () => st.setView({ center: "charts" }))}
      {tab("across", c === "across", t("swTabAcross"), () => st.setView({ center: "across" }))}
      {together && tab("together", false, t("flTogether"), () => useSweeps.setState({ part: "together" }))}
      {!runs && !study.recordings && <button className="linklike sw-run-more" title={t("sfRunMoreTip")} onClick={runMore}>{t("sfRunMore")}</button>}
    </div>
  );
}

/** Above the systems together: back to the open table's views. */
export function TogetherTabs() {
  const t = useT();
  const study = useSweeps((s) => s.studies[s.active]);
  if (!study) return null;
  const back = () => useSweeps.setState({ part: "table" });
  return (
    <div className="sw-center-tabs sw-together-tabs" role="tablist">
      <button role="tab" data-tab="ranking" aria-selected={false} onClick={back}>{t("flThisTable", { n: study.name })}</button>
      <button role="tab" data-tab="together" aria-selected className="on">{t("flTogether")}</button>
    </div>
  );
}
