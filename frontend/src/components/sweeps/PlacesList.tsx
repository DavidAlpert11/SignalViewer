/* Beside the picture: the good places (T3.5) - each its values, its goal and whether it stands on more than one value -, or the
   first few while there is no best to stand on; and the way to all of them. */
import { joined } from "../../i18n/drawn";
import { useState } from "react";
import { fmtInt, useT } from "../../i18n";
import { noStar } from "../../sweeps/coverage";
import { useApp } from "../../store";
import { chosenApart, markOf, placesListed, placesSaid, said, standsSaid, val, type Conclusion } from "../../sweeps/conclusion";
import type { ConclusionPlace } from "../../sweeps/conclusion";
import { inOrder, nameValue } from "../../sweeps/naming";
import { tableOf, togetherOf } from "../../sweeps/readyTables";
import { cellOf, labelOf } from "../../sweeps/scales";
import { resultsTools } from "../../sweeps/resultsMore";
import { setScreen } from "../../sweeps/screen";
import { useSweeps, type Study } from "../../sweeps/state";
import { firstFew, inPart, setColumns } from "../../sweeps/view";

const FEW = 5, WIDE = 4, FIRST = 3;               // rows of "the first few"; more inputs than this: a combination is one cell

export default function PlacesList({ study, c, closer }: { study: Study; c: Conclusion | null; /** *Look closer around ★*, in ★'s own row once another is chosen */ closer?: React.ReactNode }) {
  const t = useT(), lang = useApp((x) => x.lang);
  const cols = setColumns(study), a = study.answer!, goal = cols.get("#goal"), score = study.question.objectives.length > 1 ? cols.get("#score") : undefined;       // (several goals: what they are ranked by, or the first reads as beaten by the second)
  const others = study.question.objectives.slice(1).flatMap((o, k) => { const col = cols.get(`#obj${k + 1}`); return col ? [{ name: o.column, col }] : []; });       // ... and each goal's own number
  // the limits' own columns beside the goal: what a row meets or breaks them by (none met: what breaks them)
  const limited = study.question.conditions.flatMap((x, k) => {
    const col = x.in ? undefined : cols.get(`#c${k}.worst`);
    return x.column && col && x.column !== study.question.goal?.column && !others.some((o) => o.name === x.column) ? [{ name: x.column, col }] : [];
  }).filter((x, k, xs) => xs.findIndex((y) => y.name === x.name) === k).slice(0, 3);
  const more = [...others, ...limited];
  const src = togetherOf(study)?.source;
  const params = a.sets.filter((x) => x.group === "param"), wide = params.length > WIDE;
  // places say something only where a limit judges them; else the first few
  // the whole front was asked for: the list is it, with the numbers of the picture
  const whole = study.question.rankBy === "pareto" && !!c?.places.length && !cols.has("#apart") ? [...(cols.get("#pareto")?.values ?? [])].filter((v) => v === 1).length : 0;
  const places = placesListed(c) || whole ? c!.places : null;
  const near = c?.state === "none_holds" ? c.closest?.order : undefined;                   // (in the headline's own order: its closest is the first)
  const meet = c?.state === "unranked" ? c.only_known!.filter((x) => x.holds !== false).map((x) => x.set) : null;
  const rows = meet ? meet.slice(0, FEW) : places ? places.map((p) => p.set) : near ? near.slice(0, FEW) : firstFew(study, FEW);
  const part = places || c?.state === "none_holds" ? [] : inPart(study, c?.partly, rows, FIRST);      // measured in some scenarios only: after the ranked, never numbered
  const mine = c && !rows.includes(chosenApart(c)?.set ?? -1) ? chosenApart(c) : null;           // chosen, and none of these: its own row, first
  const [all, setAll] = useState(false), cut = places && !whole && places.length > FIRST && !all ? places.length - FIRST : 0;
  const why = resultsTools(t, study).front.find((x) => x.id === "why");          // (how many do not meet the limits, and by which: asked right beside the best)
  const open = (i: number) => useSweeps.getState().setView({ pinned: i });
  const cells = (i: number) => (wide ? <td><bdi>{inOrder(joined(params.filter((p) => p.name !== src && labelOf(p, p.values[i]) !== "–").map((p) => nameValue(p.name, labelOf(p, p.values[i]))), ", "))}</bdi>{src && <> (<bdi>{tableOf(study, i)}</bdi>)</>}</td> : params.map((p) => <td key={p.name} className="num">{p.name === src ? tableOf(study, i) : labelOf(p, p.values[i])}</td>));
  const span = (wide ? 1 : params.length) + (goal ? 1 : 0) + more.length + (score ? 1 : 0), one = places?.[0];
  const title = whole ? t(whole === 1 ? "rvFrontOf1" : places!.length < whole ? "rvFrontFirst" : "rvFrontOf", { n: fmtInt(whole, lang), k: fmtInt(places!.length, lang) }) : places ? placesSaid(t, places) : meet ? t(study.question.conditions.length ? "rvMeetNoRank" : "rvNoRankList") : t(near ? (rows.length === 1 ? "rvClosest1" : "rvClosest") : rows.length === 1 ? "rvFirst1" : "rvFirst", { n: fmtInt(rows.length, lang) });
  return (
    <div className="fr-card pl-card" data-testid="sw-places">
      <h2 title={places?.some((p) => p.separate === "unknown") ? t("rvJoinUnknown") : undefined}>{title}</h2>
      <div className="pl-wrap"><table className="pl-table">
        <thead><tr><th />{wide ? <th /> : params.map((p) => <th key={p.name}><bdi dir="ltr">{p.name === src ? t("tpDtTable") : p.name}</bdi></th>)}{goal && <th><bdi dir="ltr">{study.question.goal?.column === "#score" ? t("cc_score") : study.question.goal?.column}</bdi></th>}{more.map((x) => <th key={x.name}><bdi dir="ltr">{x.name}</bdi></th>)}{score && <th title={t("rvScoreTip")}>{t("swScoreCol")}</th>}</tr></thead>
        {mine && <tbody data-place="chosen" data-chosen="1" onClick={() => open(mine.set)}>
          <tr className="best mine"><td title={t("rvChosenMark")}>✓</td>{cells(mine.set)}{goal && <td className="num">{val(mine.goal)}</td>}{more.map((x) => <td key={x.name} className="num">{val(x.col.values[mine.set])}</td>)}{score && <td className="num">{val(score.values[mine.set])}</td>}</tr>
          <tr className="pl-say"><td /><td colSpan={span}>{[t("rvChosenMark"), mine.stands ? standsSaid(t, mine as unknown as ConclusionPlace) : ""].filter(Boolean).join(" · ")}</td></tr></tbody>}
        {(cut ? rows.filter((_, k) => k < FIRST || places![k].n === c?.lead?.solid.n || c?.chosen?.now?.set === rows[k]) : rows).map((i) => { const k = rows.indexOf(i); return (
          <tbody key={i} data-place={k + 1} data-chosen={c?.chosen?.now?.set === i ? 1 : undefined} onClick={() => open(i)}>
            <tr className={k === 0 && c?.state === "ok" && !noStar(study) ? "best" : ""}><td>{markOf(c, i, k === 0 && c?.state === "ok" && !noStar(study) ? 1 : k === 0 ? 0 : k + 1).replace(/^0$/, "1")}</td>{cells(i)}{goal && <td className="num">{cellOf(goal, i)}</td>}{more.map((x) => <td key={x.name} className="num">{cellOf(x.col, i)}</td>)}{score && <td className="num">{val(score.values[i])}</td>}</tr>
            {places && <tr className="pl-say"><td /><td colSpan={span}>{places[k].stands ? standsSaid(t, places[k]) : null}{k === 0 && closer && <> · {closer}</>}</td></tr>}
            {!places && c?.partly?.[i] && <tr className="pl-say"><td /><td colSpan={span}>{said(t, c.partly[i])}</td></tr>}
          </tbody>
        ); })}
        {part.map(({ set: i, over }) => (
          <tbody key={i} data-place="part" onClick={() => open(i)}>
            <tr className="muted"><td title={t("rvNoRank")}>–</td>{cells(i)}{goal && <td className="num">{val(goal.values[i])}</td>}{more.map((x) => <td key={x.name} className="num">{cellOf(x.col, i)}</td>)}{score && <td className="num">{val(score.values[i])}</td>}</tr>
            <tr className="pl-say"><td /><td colSpan={span}>{t(over ? "rvPartOver" : "rvPartOpen", { at: said(t, c!.partly![i]) })}</td></tr>
          </tbody>))}
      </table></div>
      {places?.length === 1 && one?.stands === "solid" && (one.area ?? 0) > 1 && <p className="fr-note">{t("rvArea", { n: fmtInt(one.area! - 1, lang) })}</p>}
      {(cut > 0 || (all && !whole && places && places.length > FIRST)) && <button className="linklike pl-all" aria-expanded={all} onClick={() => setAll(!all)}>{all ? t("rhPlacesLess") : t("rhPlacesMore", { n: cut })} {all ? "▴" : "▾"}</button>}
      <button className="linklike pl-all" data-act="all" onClick={() => setScreen(study.tableId, { panel: "list" })}>{t("rvAll", { n: fmtInt(a.counts.sets, lang) })}</button>
      {why && <button className="linklike pl-all" data-act="why" onClick={() => why.item.run()}>{why.item.label}</button>}
    </div>
  );
}
