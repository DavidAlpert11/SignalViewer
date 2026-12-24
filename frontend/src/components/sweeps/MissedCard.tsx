/* C4: Results of a ready table where no combination ran in every scenario - a row per scenario with its own best (a star in
   each, none over all), and per table when several were put together. */
import { useT } from "../../i18n";
import { goalsText, partOf, scenarioText, withTable } from "../../sweeps/coverage";
import { setSaid } from "../../sweeps/conclusion";
import { setScreen } from "../../sweeps/screen";
import type { MissedBest } from "../../sweeps/model";
import type { Study } from "../../sweeps/state";

export default function MissedCard({ study, whole }: { study: Study; /** each table at each scenario is told under the picture */ whole?: boolean }) {
  const t = useT();
  const m = partOf(study);
  if (!m) return null;
  const goals = study.question.objectives;            // (several: the best of them together, by their weights - the one shown when that value is pressed)
  const limits = study.question.conditions.length > 0;
  const count = (x: { sets: number; holding: number }) => (limits ? t("rvHoldOf", { k: x.holding.toLocaleString(), n: x.sets.toLocaleString() }) : t("rvCombos", { n: x.sets.toLocaleString() }));
  const row = (key: string, attr: Record<string, string>, name: string, x: { sets: number; holding: number; best?: MissedBest | null }, set: string, star: boolean) => (
    <tbody key={key} {...attr}>
      <tr className="best"><td colSpan={2} style={{ whiteSpace: "nowrap" }}><bdi dir="ltr">{name}</bdi></td>{m.goal && <td className="num">{star && x.best && <span className="fr-star ok">★</span>}<bdi dir="ltr">{goalsText(x.best)}</bdi></td>}</tr>
      <tr className="pl-say"><td colSpan={3}>{x.best ? <><bdi>{set}</bdi> · </> : m.goal ? `${t("swMissedNone")} · ` : ""}{count(x)}</td></tr>
    </tbody>
  );
  return (
    <section className="fr-card pl-card pl-each" data-testid="sw-missed">
      <h2>{m.goal && goals.length > 1 ? t("rvBestEachOf", { list: goals.map((o) => o.column).join(" + "), h: m.holds.join(" + ") }) : m.goal ? t(study.question.goal?.direction === "max" ? "rvBestEachMax" : "rvBestEach", { c: m.goal, h: m.holds.join(" + ") }) : m.holds.join(" + ")}</h2>
      <table className="pl-table">{m.each.map((x) => row(scenarioText(x.at), { "data-at": Object.values(x.at).join(",") } as Record<string, string>, scenarioText(x.at), x, x.best ? withTable(x.best.params, study).replace(/ = /g, " ") : "", true))}</table>
      {m.by_table && !whole && <><h2>{t("swMissedTable")}</h2>
        <table className="pl-table sw-missed-tables">{m.by_table.map((x) => row(x.table, { "data-table": x.table }, x.table, x, x.best ? `${setSaid(x.best.params)} · ${scenarioText(x.best.at ?? {})}` : "", false))}</table></>}
      <button className="linklike pl-all" data-act="all" onClick={() => setScreen(study.tableId, { panel: "list" })}>{t("rvAll", { n: m.sets.toLocaleString() })}</button>
    </section>
  );
}
