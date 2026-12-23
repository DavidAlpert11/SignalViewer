/* Four places of Data and Results that another package fills (rules L, H4-H6): each is used once, its props are all it
   needs, and what it draws now is what the screens had. */
import { useT } from "../../i18n";
import { useApp } from "../../store";
import { putInReport } from "../../sweeps/reportPart";
import type { Study } from "../../sweeps/state";
import { openUnder, rankingItems } from "./exportMenus";
import RoundFilter from "./RoundFilter";

/** STRIP (L, M, N, O) - above the plot in Data and on top of Results: what is computed. Now: the round filter, which is
 *  a filter on the calculation. */
export function ComputedStrip({ study, place }: { study: Study; place: "data" | "results" }) {
  return <div className="sw-strip" data-place={place}><RoundFilter study={study} /></div>;
}

/** SHOW (L4) - in the plot's bar in Data: which rounds or tables are looked at; it changes no number. Now: nothing. */
export function PlotShow({ study }: { study: Study }): React.ReactNode {
  void study;
  return null;
}

/** EXPORT THE BEST (H6) - beside the star in Results. `best`: the set ranked first (-1: none). Now: the best set's runs,
 *  and the ranking as its table shows it. */
export function ExportBest({ study, best }: { study: Study; best: number }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  if (!study.answer) return null;
  return <button className="btn outline" data-act="export" onClick={(e) => openUnder(e, rankingItems(t, study, best, lang))}>{t("swExportTable")} ▾</button>;
}

/** PAGE FOR THE BOSS (F, h3) - beside the star in Results. Now: the report. */
export function BossPage({ study }: { study: Study }) {
  const t = useT();
  if (!study.answer) return null;
  return <button className="btn outline" data-act="report" title={t("swReportHint")} onClick={() => { void putInReport(); }}>{t("swReportBtn")}</button>;
}
