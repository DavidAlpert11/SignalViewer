/* Rule L4, in the plot's bar: *Show: what is counted / all / round 2...* - looking only, no number changes, and it says so.
   What to draw then is sweeps/looking.ts useShown(study). Not on Results (nothing there is only looked at). */
import { useEffect } from "react";
import { fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { lookAt, useLooking, type ShownDrawing } from "../../sweeps/looking";
import { roundsOf } from "../../sweeps/rounds";
import { togetherOf } from "../../sweeps/readyTables";
import { useStudyPanel } from "../../sweeps/studyStore";
import { useSweeps, type Study } from "../../sweeps/state";
import { iso, stem } from "../../sweeps/stripText";
import type { Show } from "../../sweeps/stripApi";

const keyOf = (s?: Show): string => (!s ? "" : s === "all" ? "all" : "round" in s ? `round:${s.round}` : `table:${s.table}`);
const showOf = (k: string): Show | undefined => (!k ? undefined : k === "all" ? "all" : k.startsWith("round:") ? { round: Number(k.slice(6)) } : { table: k.slice(6) });

export default function PlotShow({ study, drawn }: { study: Study; drawn?: ShownDrawing | null }) {
  const t = useT();
  const lang = useApp((x) => x.lang);
  const show = useLooking((x) => x.at[study.tableId]);
  const added = useStudyPanel((x) => (study.studyTable ? x.study?.ready_tables : undefined));
  const rounds = roundsOf(study);
  // (one to compare has no row in the study's table: it is told under the strip)
  const tables = study.studyTable ? (added ?? []).filter((x) => x.as !== "compare").map((x) => ({ id: x.id, name: x.name ?? x.id })) : (togetherOf(study)?.names ?? []).map((n) => ({ id: n, name: n }));
  const gone = typeof show === "object" && ("round" in show ? rounds.length > 0 && !rounds.includes(show.round) : !tables.some((x) => x.id === show.table));
  useEffect(() => { if (gone) lookAt(study.tableId); }, [gone, study.tableId]);
  if (rounds.length + tables.length < 2) return null;
  const pick = (k: string) => {
    lookAt(study.tableId, showOf(k));
    if (k && study.view.mode !== "runs") useSweeps.getState().setView({ mode: "runs" });        // what is not counted has no set: a line per run
  };
  const name = !show || show === "all" ? "" : "round" in show ? t("tpRound", { k: show.round }) : iso(stem(tables.find((x) => x.id === show.table)?.name ?? show.table));
  return (
    <span className="tp-show" data-show={keyOf(show)}>
      <label>{t("tpShow")}{" "}
        <select value={keyOf(show)} aria-label={t("tpShow")} onChange={(e) => pick(e.target.value)}>
          <option value="">{t("tpShowCounted")}</option><option value="all">{t("tpShowAll")}</option>
          {rounds.map((k) => <option key={k} value={`round:${k}`}>{t("tpRound", { k })}</option>)}
          {tables.map((x) => <option key={x.id} value={`table:${x.id}`}>{stem(x.name)}</option>)}
        </select></label>
      {show && <span className="tp-show-note" role="status">{show === "all" ? t("tpShowNoteAll") : t("tpShowNote", { what: name })}{" "}
        {drawn && <span className="hint">{t("tpShowN", { n: fmtInt(drawn.total, lang), c: fmtInt(drawn.counted, lang) })} </span>}
        <button className="linklike" onClick={() => lookAt(study.tableId)}>{t("tpShowBack")}</button></span>}
    </span>
  );
}
