/* What the rounds so far say, above the round's bar - one line each: the best so far with its star (C1: runs that did not come back - amber, no star, until *Go on without them* is pressed once for the round); a
   round whose rows came back with other inputs than were sent (B7: one example, *Count by number* / *Leave out*); values
   that came back a little different (B4). The numbers are the server's (loop.progress, launcher.status). */
import { useState } from "react";
import { fmtInt, fmtNum, useT } from "../../i18n";
import { useApp } from "../../store";
import { useStudyPanel, chooseUnmatched, editStudy, isUnsaved, roundChoice, saveStudyAs } from "../../sweeps/studyStore";
import { notifyError } from "../../sweeps/notify";
import { termsOf } from "../../sweeps/objective";
import { iso } from "../../sweeps/runWhy";
import type { LoopProgress, RoundReport } from "../../sweeps/studyTypes";
import { saveStudyDialog } from "./StudyPanel";
import type { TableState } from "./RunTable";

/** report: the last round's (sweeps/lastReport.ts); unmatched: its rows are not its runs', and nothing was chosen about it yet. */
export default function RoundNotices({ table, report, unmatched }: { table: TableState; report: RoundReport | null; unmatched: boolean }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useStudyPanel((s) => s.study)!;
  const p = useStudyPanel((s) => s.loopProgress);
  const n = study.history?.length ?? 0;
  if (!n && !p?.points.length && !p?.error) return null;
  const miss = p?.running ? undefined : p?.warnings?.find((w) => w.code === "runs_missing");
  const m = p?.running ? undefined : report?.match;
  return (
    <>
      <div className="rc-sofar" data-rounds={n}>
        {miss ? <MissingRuns w={miss} p={p!} table={table} /> : p && <StarLine p={p} rounds={n} />}
      </div>
      {unmatched && report && <Unmatched r={report} onLeft={() => table.setView("next")} />}
      {m && m.state !== "unmatched" && m.returned && <p className="rl warning rx-returned" role="note" data-n={m.returned.rows}>
        {t("rxReturned", { n: fmtInt(m.returned.rows, lang), run: m.returned.run, col: iso(m.returned.column), sent: iso(m.returned.sent), back: iso(m.returned.back) })}</p>}
      {m?.state === "ok" && m.far > 0 && <p className="rl warning rx-far" role="note" data-n={m.far}>{t("rxFar", { n: fmtInt(m.far, lang) })}{" "}
        {m.example && t("rxExample", { run: m.example.run, col: iso(m.example.column), sent: iso(m.example.sent), back: iso(m.example.back) })}</p>}
      {m?.state === "ok" && m.by_inputs > 0 && <p className="rl rx-by-inputs" role="note">{t("rxByInputs")}</p>}
    </>
  );
}

/** The best's value by its name, as Results says it (a weighted goal: the score, 1 = best), and its set. */
function useBest(b: LoopProgress["best"]): { value: string; set: string } {
  const t = useT();
  const o = useStudyPanel((s) => s.study?.tables[0]?.objective);
  if (!b) return { value: "", set: "" };
  const weighted = termsOf(o).length > 0;
  return { value: `${weighted ? t("swScoreOne") : o?.expr ?? ""} ${fmtNum(weighted ? 1 - b.score : b.score, "en", 5)}`.trim(),
    set: Object.entries(b.values).map(([k, v]) => `${k} ${typeof v === "number" ? Number(v.toPrecision(6)) : v}`).join(", ") };
}

/** While a round runs - and while runs it did not run are left - the best is only the best so far, and said as such: no star (U5). */
function StarLine({ p, rounds }: { p: LoopProgress; rounds: number }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const so = p.so_far, part = p.running || !!so || !!p.warnings?.some((w) => w.code === "so_far");
  const b = so ? so.best : p.best, best = useBest(b), on = p.computed_on;
  const said = <><bdi>{best.value}</bdi> · <bdi dir="ltr">{best.set}</bdi></>;
  if (part) return !b ? null : <p className="rx-star lp-best rx-now">{so ? t("rvBestSoFar", { n: fmtInt(so.back, lang), of: fmtInt(so.sent, lang), best: "" }) : `${t("rxStar")}: `}{said}</p>;
  // all of them came back: nothing to say about it
  const back = on && on.back !== on.sent && <span className="card-meta rx-back">{t("rxStarBack", { back: fmtInt(on.back, lang), sent: fmtInt(on.sent, lang) })}</span>;
  if (!b) return back || <span className="card-meta">{t("rcSoFar", { n: Math.max(rounds, p.points.length), back: p.runs.done })}</span>;
  return <p className="rx-star lp-best"><span className="rx-star-mark" aria-hidden="true">★</span> {t("rxStar")}: {said} {back}</p>;
}

function MissingRuns({ w, p, table }: { w: NonNullable<LoopProgress["warnings"]>[number]; p: LoopProgress; table: TableState }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const best = useBest(p.best);
  const sent = w.sent ?? 0;
  const goOn = () => editStudy((s) => ({ ...s, gone_on_without: [...new Set([...roundChoice(s, "gone_on_without"), ...(w.rounds ?? [])])].sort((a, b) => a - b) }));
  return (
    <p className="rl warning rx-missing" role="status" data-n={sent - (w.back ?? 0)}>
      {!p.interrupted && <b>{t("rxMissing", { n: fmtInt(sent - (w.back ?? 0), lang), sent: fmtInt(sent, lang) })}</b>}{" "}
      {p.best && t("rxMissingBest", { best: `\u2068${best.value} (${best.set})\u2069` })}{" "}
      <button className="btn outline sm rx-why" onClick={() => { table.setView("sent"); table.setOnly("failed"); }}>{t("rxWhy")}</button>{" "}
      <button className="btn outline sm rx-go-on" onClick={goOn}>{t("rxGoOn")}</button></p>);
}

/** B7: what to do with a round whose rows have other inputs than were sent. */
function Unmatched({ r, onLeft }: { r: RoundReport; onLeft: () => void }) {
  const t = useT();
  const path = useStudyPanel((s) => s.path);
  const [busy, setBusy] = useState(false);
  const m = r.match!, e = m.example;
  const choose = async (c: "by_number" | "left_out") => {
    if (isUnsaved() && !(await saveStudyDialog(t))) return;
    setBusy(true);
    try {
      // the choice is an edit of the study here (one Undo), saved; the server then makes the round's table again by it
      editStudy((s) => {
        const x = { ...s, [c]: [...new Set([...roundChoice(s, c), r.round])].sort((a, b) => a - b) };
        const other = c === "by_number" ? "left_out" : "by_number", rest = roundChoice(s, other).filter((k) => k !== r.round);
        if (rest.length) x[other] = rest; else delete x[other];
        return x;
      });
      if (!(await saveStudyAs(path))) return;
      await chooseUnmatched(r.round, c);
      if (c === "left_out") onLeft();
    } catch (x) { notifyError(x); } finally { setBusy(false); }
  };
  return (
    <div className="rx-unmatched" role="alert" data-round={r.round}>
      <p><b>{t("rxUnmatched", { k: r.round, far: m.far, rows: m.rows })}</b> {e && t("rxExample", { run: e.run, col: iso(e.column), sent: iso(e.sent), back: iso(e.back) })}</p>
      <p><button className="btn outline sm rx-by-number" disabled={busy} title={t("rxByNumberTip")} onClick={() => { void choose("by_number"); }}>{t("rxByNumber")}</button>{" "}
        <button className="btn outline sm rx-leave-out" disabled={busy} title={t("rxLeaveOutTip")} onClick={() => { void choose("left_out"); }}>{t("rxLeaveOut")}</button></p>
    </div>
  );
}
