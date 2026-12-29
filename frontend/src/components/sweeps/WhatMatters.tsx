/* FIN-1: what the search's estimates know, beside the picture - which parameter moves the goal or a limit (a bar each), two that matter only
   together, the combinations that cannot be told from the best, and what a limit costs. Its words and numbers: sweeps/knows.ts. */
import { useState } from "react";
import { fmtNum, useT } from "../../i18n";
import { joined } from "../../i18n/drawn";
import { useApp } from "../../store";
import { movedBy } from "../../sweeps/knownSaid";
import { alikeSaid, barsOf, costSaid, isScore, ofGoal, rowsOf, togetherSaid, whyNoBars } from "../../sweeps/knows";
import { notify } from "../../sweeps/notify";
import { setScreen } from "../../sweeps/screen";
import { useSweeps, type Study } from "../../sweeps/state";
import { useStudyPanel } from "../../sweeps/studyStore";
import type { Knows } from "../../sweeps/studyTypes";

export default function WhatMatters({ study, k, onCheck }: { study: Study; k: Knows; /** sends the runs that check a loosened limit; none: nothing can be sent now */ onCheck?: (sets: Record<string, string | number>[]) => void }) {
  const t = useT(), lang = useApp((s) => s.lang), [pick, setPick] = useState("");
  const goalName = study.question.goal?.column, goal = isScore(k) || !goalName || goalName === "#score" ? t("cc_score") : goalName;
  const key = (m: Knows["matters"][number]) => `${m.of}|${m.table ?? ""}`, name = (m: Knows["matters"][number]) => (ofGoal(m.of) ? goal : m.table ? `${m.of} (${m.table})` : m.of);
  const m = k.matters.find((x) => key(x) === pick) ?? k.matters[0], { bars, rest } = barsOf(m.by);
  const said = ofGoal(m.of) ? togetherSaid(t, k, goal) : "", alike = alikeSaid(t, lang, k), cost = costSaid(t, lang, k, goal);
  const show = () => {
    const rows = rowsOf(study.answer!, useStudyPanel.getState().study, study.studyTable, [k.alike!.values, ...k.alike!.others.map((x) => x.values)]);
    useSweeps.getState().setView({ rerun: rows, show: "all", tableSort: null });
    setScreen(study.tableId, { panel: "list" });
    notify(t("kwShown", { n: Math.max(0, rows.length - 1) }));
  };
  return (
    <section className="fr-card km" data-testid="sw-matters" data-of={m.of}>
      <h2 className="km-head"><span>{t("kwTitle")}</span>
        {k.matters.length > 1 ? <select data-act="matters-of" aria-label={t("kwOf")} value={key(m)} onChange={(e) => setPick(e.target.value)}>{k.matters.map((x) => <option key={key(x)} value={key(x)}>{name(x)}</option>)}</select>
          : <bdi>{name(m)}</bdi>}</h2>
      {bars.length === 0 ? <p className="km-none" data-why={m.why}>{whyNoBars(t, m.why)}</p>
        : <ul className="km-bars" aria-label={movedBy(t, lang, name(m), bars.slice(0, 2))}>{bars.map((x) => {
          const pct = fmtNum(Math.round(x.part * 100), lang);
          return <li key={x.name} data-param={x.name} title={t("kwBar", { name: x.name, pct, what: name(m) })}><bdi className="km-name">{x.name}</bdi>
            <span className="km-track" aria-hidden="true"><span className="km-bar" style={{ width: `${(x.part / bars[0].part) * 100}%` }} /></span><bdi dir="ltr" className="km-pct">{pct} %</bdi></li>;
        })}</ul>}
      {bars.length > 0 && rest.length > 0 && <p className="km-rest">{t("kwRest", { list: joined(rest, ", ") })}</p>}
      {said && <p data-km="together">{said}</p>}
      {alike && <p data-km="alike" title={t("kwAlikeTip", { error: fmtNum(k.alike!.error, lang, 2) })}><span className="fr-star ok">★</span>{alike}{" "}{k.alike!.count > 0 && <button className="linklike" data-act="show-alike" onClick={show}>{t("kwShow")}</button>}</p>}
      {cost && <p data-km="cost">{cost}{" "}{onCheck && !k.costs!.measured && <button className="btn outline sm" data-act="check-cost" title={t("kwCheckTip", { n: k.costs!.sets.length })} onClick={() => onCheck(k.costs!.sets)}>{t("kwCheck")}</button>}</p>}
    </section>
  );
}
