/* Monte Carlo, beside the good places: is the best really better than the next one? */
import { onStudy } from "../../sweeps/keptStudies";
import { useT } from "../../i18n";
import { fmtValue, labelOf } from "../../sweeps/scales";
import { useSweeps, type Study } from "../../sweeps/state";
import { setColumns } from "../../sweeps/view";
import { moreSamples, runsFromApp } from "../../sweeps/missing";
import { mcOf } from "../../sweeps/setup";
import { saveStudyDialog } from "./StudyPanel";

/** MC (C7): is the best really better? The paired verdict against the runner-up in one sentence, *More samples for the
 *  leaders* beside it while they cannot be told apart (a study run from the app, one run per seed - the loop's other
 *  rounds are sent from Next runs; this one is asked where the doubt is read, as *Run the missing scenarios* is), and
 *  the leading sets' 95 % intervals over their samples. */
export default function McVerdict({ study }: { study: Study }) {
  const t = useT();
  const mc = study.answer!.monteCarlo!;
  const cs = useSweeps((x) => (onStudy(x) && !x.common.demo ? x.common.study : null));
  const cols = setColumns(study);
  const params = study.answer!.sets.filter((c) => c.group === "param").map((c) => c.name);
  const label = (i: number) => params.map((p) => { const c = cols.get(p); return `${p} = ${c ? labelOf(c, c.values[i]) : "–"}`; }).join(", ");
  const c = mc.compare;
  // too few samples to say that a share of them meet a limit (svcore/montecarlo.needs)
  const needed = mc.chance >= 1 ? 1 : Math.ceil(1 / (1 - mc.chance) - 1e-9), few = study.question.conditions.length > 0 && mc.samples.min < needed;
  const canMore = !!c && c.verdict !== "better" && !!cs && mcOf(cs)?.mode === "per_run" && runsFromApp();
  const key = c ? ({ better: "mcBetter", cannot_tell: "mcCannotTell", too_few: "mcTooFew" } as const)[c.verdict] : null;
  return (
    <div className="sw-best-mc" data-verdict={c?.verdict ?? ""}>
      {few && <p className="sw-warn-txt" data-few="1">{t("mcFew", { n: mc.samples.min, pct: Math.round(mc.chance * 100), need: needed })}</p>}
      {mc.note === "pareto" ? <p className="hint">{t("mcPareto")}</p> : c && key && (
        <p className={`mc-verdict ${c.verdict}`} role="status">
          <b>{t(key, { n: c.n })}</b>
          {c.ci_low !== null && c.ci_high !== null && <span className="hint"> <bdi dir="ltr">{t("mcDiff", { lo: fmtValue(c.ci_low), hi: fmtValue(c.ci_high) })}</bdi></span>}
          {canMore && <> <button className="btn outline sm mc-more" title={t("mcMoreHint")}
            onClick={() => { void moreSamples(t, () => saveStudyDialog(t)); }}>{t("mcMore")}</button></>}
        </p>
      )}
      {mc.sets.length > 0 && (
        <table className="sw-table mc-leaders" aria-label={t("mcLeaders")}>
          <caption className="hint">{t("mcLeaders")}</caption>
          <tbody>{mc.sets.slice(0, 5).map((x) => (
            <tr key={x.set} data-rank={x.rank}>
              <td className="num">{x.rank}</td><td><bdi dir="ltr" className="sw-ellipsis">{label(x.set)}</bdi></td>
              <td className="num mc-ci"><bdi dir="ltr">{x.ci_low !== null && x.ci_high !== null ? t("mcInterval", { lo: fmtValue(x.ci_low), hi: fmtValue(x.ci_high) }) : "–"}</bdi></td>
              <td className="hint">{t("mcN", { n: x.n })}</td>
            </tr>
          ))}</tbody>
        </table>
      )}
    </div>
  );
}
