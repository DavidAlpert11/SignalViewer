/* Beside the picture: the good places (T3.5) - each its values, its goal and whether it stands on more than one value -, or the
   first few while there is no best to stand on; and the way to all of them. */
import { fmtInt, useT } from "../../i18n";
import { noStar } from "../../sweeps/coverage";
import { useApp } from "../../store";
import { chosenApart, markOf, placesSaid, standsSaid, val, type Conclusion } from "../../sweeps/conclusion";
import type { ConclusionPlace } from "../../sweeps/conclusion";
import { tableOf, togetherOf } from "../../sweeps/readyTables";
import { labelOf } from "../../sweeps/scales";
import { setScreen } from "../../sweeps/screen";
import { useSweeps, type Study } from "../../sweeps/state";
import { setColumns, tableRows } from "../../sweeps/view";

const FEW = 5, WIDE = 4;               // rows of "the first few"; more inputs than this: a combination is one cell

export default function PlacesList({ study, c }: { study: Study; c: Conclusion | null }) {
  const t = useT(), lang = useApp((x) => x.lang);
  const cols = setColumns(study), a = study.answer!, goal = cols.get("#goal");
  const src = togetherOf(study)?.source;
  const params = a.sets.filter((x) => x.group === "param"), wide = params.length > WIDE;
  // places say something only where a limit judges them; else the first few
  const places = (c?.state === "ok" || c?.state === "luck") && c.places.some((p) => p.stands) && c.state === "ok" ? c.places : null;
  const rows = places ? places.map((p) => p.set) : tableRows({ ...study, view: { ...study.view, show: "all", tableSort: null } }, true).slice(0, FEW);
  const mine = c && !rows.includes(chosenApart(c)?.set ?? -1) ? chosenApart(c) : null;           // chosen, and none of these: its own row, first
  const open = (i: number) => useSweeps.getState().setView({ pinned: i });
  const cells = (i: number) => (wide ? <td><bdi dir="ltr">{params.map((p) => `${p.name} ${labelOf(p, p.values[i])}`).join(", ")}</bdi></td> : params.map((p) => <td key={p.name} className="num">{p.name === src ? tableOf(study, i) : labelOf(p, p.values[i])}</td>));
  const span = (wide ? 1 : params.length) + (goal ? 1 : 0), one = places?.[0];
  const title = places ? placesSaid(t, places) : t(c?.state === "none_holds" ? "rvClosest" : "rvFirst", { n: fmtInt(rows.length, lang) });
  return (
    <div className="fr-card pl-card" data-testid="sw-places">
      <h2>{title}</h2>
      <table className="pl-table">
        <thead><tr><th />{wide ? <th /> : params.map((p) => <th key={p.name}><bdi dir="ltr">{p.name === src ? t("tpDtTable") : p.name}</bdi></th>)}{goal && <th><bdi dir="ltr">{study.question.goal?.column === "#score" ? t("cc_score") : study.question.goal?.column}</bdi></th>}</tr></thead>
        {mine && <tbody data-place="chosen" data-chosen="1" onClick={() => open(mine.set)}>
          <tr className="best mine"><td title={t("rvChosenMark")}>✓</td>{cells(mine.set)}{goal && <td className="num">{val(mine.goal)}</td>}</tr>
          <tr className="pl-say"><td /><td colSpan={span}>{[t("rvChosenMark"), mine.stands ? standsSaid(t, mine as unknown as ConclusionPlace) : ""].filter(Boolean).join(" · ")}</td></tr></tbody>}
        {rows.map((i, k) => (
          <tbody key={i} data-place={k + 1} data-chosen={c?.chosen?.now?.set === i ? 1 : undefined} onClick={() => open(i)}>
            <tr className={k === 0 && c?.state === "ok" && !noStar(study) ? "best" : ""}><td>{markOf(c, i, k === 0 && c?.state === "ok" && !noStar(study) ? 1 : k === 0 ? 0 : k + 1).replace(/^0$/, "1")}</td>{cells(i)}{goal && <td className="num">{val(goal.values[i])}</td>}</tr>
            {places && <tr className="pl-say"><td /><td colSpan={span}>{standsSaid(t, places[k])}</td></tr>}
          </tbody>
        ))}
      </table>
      {places && places.some((p) => p.separate === "unknown") && <p className="fr-note">{t("rvJoinUnknown")}</p>}
      {places?.length === 1 && one?.stands === "solid" && (one.area ?? 0) > 1 && <p className="fr-note">{t("rvArea", { n: fmtInt(one.area! - 1, lang) })}</p>}
      <button className="linklike pl-all" data-act="all" onClick={() => setScreen(study.tableId, { panel: "list" })}>{t("rvAll", { n: fmtInt(a.counts.sets, lang) })}</button>
    </div>
  );
}
