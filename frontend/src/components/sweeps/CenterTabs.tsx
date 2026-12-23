/* Above the systems of a study together (Results > More > The systems together): the way back to the open table. */
import { useT } from "../../i18n";
import { useSweeps } from "../../sweeps/state";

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
