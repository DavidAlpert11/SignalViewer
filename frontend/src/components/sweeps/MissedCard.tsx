/* C4: Results of a ready table where no parameter set ran in every scenario - a line per scenario (how many hold there,
   its best) and per table when several were put together. No star over all: nothing was measured everywhere. */
import { useT } from "../../i18n";
import { missedText, partOf, scenarioText, setText, withTable } from "../../sweeps/coverage";
import { fmtValue } from "../../sweeps/scales";
import type { Study } from "../../sweeps/state";

export default function MissedCard({ study }: { study: Study }) {
  const t = useT();
  const m = partOf(study);
  if (!m) return null;
  const limits = study.question.conditions.length > 0;
  const count = (x: { sets: number; holding: number }) => (limits ? t("swMissedOf", { k: x.holding.toLocaleString(), n: x.sets.toLocaleString() }) : x.sets.toLocaleString());
  const goal = (v: number | null | undefined) => (typeof v === "number" ? fmtValue(v) : "–");
  return (
    <section className="sw-best-card sw-best sw-missed" data-testid="sw-missed">
      <p>{missedText(t, study)}</p>
      <table className="sw-table">
        <thead><tr><th>{m.holds.join(" + ")}</th><th>{limits ? t("swMissedHolding") : t("swSets")}</th>{m.goal && <th>{t("swMissedBest", { c: m.goal })}</th>}{m.goal && <th />}</tr></thead>
        <tbody>{m.each.map((x) => (
          <tr key={scenarioText(x.at)} data-at={Object.values(x.at).join(",")}>
            <td><bdi dir="ltr">{scenarioText(x.at)}</bdi></td><td>{count(x)}</td>
            {m.goal && <td className="num">{x.best && "★ "}<b>{goal(x.best?.goal)}</b></td>}
            {m.goal && <td><bdi dir="ltr">{x.best ? withTable(x.best.params, study) : t("swMissedNone")}</bdi></td>}
          </tr>))}</tbody>
      </table>
      {m.by_table && (
        <table className="sw-table sw-missed-tables">
          <thead><tr><th>{t("swMissedTable")}</th><th>{limits ? t("swMissedHolding") : t("swSets")}</th>{m.goal && <th>{t("swMissedBest", { c: m.goal })}</th>}{m.goal && <th />}</tr></thead>
          <tbody>{m.by_table.map((x) => (
            <tr key={x.table} data-table={x.table}>
              <td><bdi>{x.table}</bdi></td><td>{count(x)}</td>
              {m.goal && <td className="num"><b>{goal(x.best?.goal)}</b></td>}
              {m.goal && <td><bdi dir="ltr">{x.best ? `${setText(x.best.params)} · ${scenarioText(x.best.at ?? {})}` : t("swMissedNone")}</bdi></td>}
            </tr>))}</tbody>
        </table>
      )}
    </section>
  );
}
