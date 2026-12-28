/* The status line under the Sweeps area: each fact once (rule T) - the table on screen and its size, the rounds behind it (a study's by the study's name),
   and in a study of several systems how many combinations hold in all of them. The study's name is the top row's, the
   answer's count is Results'. */
import { onStudy } from "../../sweeps/keptStudies";
import { fmtInt, useT, type TKey } from "../../i18n";
import { useApp } from "../../store";
import { hasLimits } from "../../sweeps/setup";
import { useStudy, useSweeps } from "../../sweeps/state";
import { useStudyPanel } from "../../sweeps/studyStore";
import RunningInBackground from "../RunningInBackground";

export default function SweepsStatus() {
  const t = useT();
  const lang = useApp((x) => x.lang);
  const s = useStudy();
  const part = useSweeps((x) => x.part);
  const on = useSweeps(onStudy);                             // (J1: a table beside the study in hand has none of its rounds)
  const st = useStudyPanel((x) => (on ? x.study : null)), res = useStudyPanel((x) => (on ? x.result : null));
  const rounds = useStudyPanel((x) => (on ? x.loopProgress?.round || x.demoProgress?.round || x.study?.history?.length || 0 : 0));
  // (an example by its name in the page's language: the file's own is English)
  const path = useStudyPanel((x) => x.path), mine = useApp((x) => (x.sweepCase && on && x.sweepCase.path === path ? x.sweepCase.id : null));
  // a study made of tables that are there has their runs, and no round of its own
  const there = res && !rounds ? res.tables.reduce((a, x) => a + x.rows, 0) : 0;
  const table = s && part !== "together" ? s : null;
  // (a table or a round is not counted, runs left out: of how many are in the answer)
  const used = table?.answer && !table.evaluating ? table.answer.counts.rows : table?.rows ?? 0;
  // (a study's: runs, one sent again being one - the rows of the table have each send)
  const c = table?.answer && !table.evaluating ? table.answer.computed_on : undefined;
  const all = c?.sent !== undefined ? c.sent + (c.tables ?? []).reduce((n, x) => n + x.rows, 0) : table?.rows ?? 0, inIt = c?.sent !== undefined ? c.runs : used;
  if (!st && !s) return <footer className="status" role="status"><span>{t("swStatusNone")}</span><span style={{ flex: 1 }} /><RunningInBackground /></footer>;
  return (
    <footer className="status" role="status">
      {table && <span>{on && st?.name ? <bdi>{mine ? t("csTitle", { name: t(`csT_${mine}` as TKey) }) : st.name}</bdi>
        : <>{table.savedAs && table.savedAs !== table.name.replace(/\.[^.]+$/, "") ? `${table.savedAs} · ` : ""}<bdi dir="ltr">{table.name}</bdi></>}</span>}
      {table && <span>{t(table.recordings ? "swStRawRec" : inIt < all ? "swStRawOf" : "swStRaw", { k: fmtInt(inIt, lang), rows: fmtInt(all, lang), cols: fmtInt(table.columns.length, lang) })}</span>}
      {rounds > 0 && <span>{t(rounds === 1 ? "flRounds" : "frRounds", { k: fmtInt(rounds, lang) })}</span>}
      {st && !table && !rounds && <span>{there ? t("flRunsReady", { n: fmtInt(there, lang), t: res!.tables.length }) : t("flNoRunsShort")}</span>}
      {(st?.tables.length ?? 0) > 1 && <span>{t("swStatusTables", { n: st!.tables.length })}</span>}
      {(st?.tables.length ?? 0) > 1 && res && <span>{hasLimits(st!) ? t("swStatusStudyHold", { n: fmtInt(res.counts.feasible, lang), of: fmtInt(res.counts.values, lang) }) : t("swStNoGoal", { of: fmtInt(res.counts.values, lang) })}</span>}
      {s?.evaluating && <span>{t("swReading")}</span>}
      <span style={{ flex: 1 }} />
      <RunningInBackground />
    </footer>
  );
}
