/* What the rounds so far say, under the answer - one line each: the best so far, with its star when it is proven; the failed
   runs of the last round with what can be done (rule V); a round whose rows came back with other inputs than were sent (B7:
   one example, *Count by number* / *Leave out*); values that came back a little different (B4). The numbers are the server's
   (loop.progress, launcher.status). */
import { joined, marked } from "../../i18n/drawn";
import { writtenRound } from "../../sweeps/writtenRound";
import { said as concludedSaid } from "../../sweeps/conclusion";
import { useState } from "react";
import { fmtInt, fmtNum, useT } from "../../i18n";
import { useApp } from "../../store";
import { useStudyPanel, chooseUnmatched, editStudy, isUnsaved, roundChoice, saveStudyAs } from "../../sweeps/studyStore";
import { notifyError } from "../../sweeps/notify";
import { readThere } from "../../sweeps/mergeRound";
import { termsOf } from "../../sweeps/objective";
import { readable } from "../../sweeps/colRef";
import { iso } from "../../sweeps/runWhy";
import { unproven } from "../../sweeps/coverage";
import { loopAct } from "../../sweeps/loopAct";
import { editBy } from "../../sweeps/useHelp";
import { fixOnePlace } from "../../sweeps/setup";
import type { FailedRound, LoopProgress, NeverSent, RoundReport, Study } from "../../sweeps/studyTypes";
import RunWritten from "./RunWritten";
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
  const written = p?.running ? undefined : writtenRound(study);
  const there = written && p?.written?.round === written.round ? p.written.there : 0;
  const miss = p?.running ? undefined : p?.warnings?.find((w) => w.code === "runs_missing");
  const m = p?.running ? undefined : report?.match;
  const f = p?.running || unmatched ? null : p?.failed_round;
  const failed = f && !roundChoice(study, "gone_on_without").includes(f.round) && !roundChoice(study, "left_out").includes(f.round) ? f : null;
  return (
    <>
      <div className="rc-sofar" data-rounds={n}>
        {p && <StarLine p={p} rounds={n - (written ? 1 : 0)} />}
      </div>
      {written && <p className="card-meta rc-written" role="note">{concludedSaid(t, { code: "h_written", args: { now: written.round, k: written.proposals.length }, text: "" })}. {there > 0 && `${t("rcThere", { n: fmtInt(there, lang), of: fmtInt(written.proposals.length, lang) })} `}<RunWritten table={table} k={written.round} n={written.proposals.length} there={there} main={table.next.t?.total === 0 || !!p?.again} /></p>}
      {failed && <FailedRuns f={failed} table={table} all={!!p?.again} />}
      {miss && !(failed && miss.rounds?.every((k) => k === failed.round)) && <MissingRuns w={miss} p={p!} table={table} />}
      {unmatched && report && <Unmatched r={report} onLeft={() => table.setView("next")} />}
      {m && m.state !== "unmatched" && m.returned && <p className="rl warning rx-returned" role="note" data-n={m.returned.rows}>
        {t("rxReturned", { n: fmtInt(m.returned.rows, lang), run: m.returned.run, col: iso(m.returned.column), sent: iso(m.returned.sent), back: iso(m.returned.back) })}</p>}
      {m?.state === "ok" && m.far > 0 && <p className="rl warning rx-far" role="note" data-n={m.far}>{t("rxFar", { n: fmtInt(m.far, lang) })}{" "}
        {m.example && t("rxExample", { run: m.example.run, col: iso(m.example.column), sent: iso(m.example.sent), back: iso(m.example.back) })}</p>}
      {m?.state === "ok" && m.by_inputs > 0 && <p className="rl rx-by-inputs" role="note">{t("rxByInputs")}</p>}
    </>
  );
}

/** The best's own results, worded as a person would ("miss_m 7.55, flight_s 6"), and its combination; a goal of several
 *  results whose own values are not known: the score, 1 = best. */
function useBest(b: LoopProgress["best"]): { value: string; set: string } {
  const t = useT();
  const o = useStudyPanel((s) => s.study?.tables[0]?.objective);
  if (!b) return { value: "", set: "" };
  const say = (n: string, v: number) => `${n} ${fmtNum(v, "en", 4)}`.trim();
  const own = Object.entries(b.results ?? {});
  return { value: own.length ? joined(own.map(([n, v]) => say(n, v)), ", ") : termsOf(o).length ? say(t("swScoreOne"), 1 - b.score) : say(readable(o?.expr ?? ""), b.score),
    set: Object.entries(b.values).filter(([, v]) => v !== null && v !== undefined).map(([k, v]) => `${k} ${typeof v === "number" ? Number(v.toPrecision(6)) : v}`).join(", ") };
}

const list = (vs: Record<string, (number | string)[]>): string => Object.entries(vs).map(([c, v]) => `${c} ${v.join(", ")}`).join("; ");

/** The best so far. No star while it is not proven the best (coverage.unproven): a round runs, runs did not come back, or a
 *  scenario value was not sent to every combination that may be better - then an open circle, and what it was checked on. */
function StarLine({ p, rounds }: { p: LoopProgress; rounds: number }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const gone = useStudyPanel((s) => !!s.study?.gone_on_without?.length);
  const so = p.so_far, never = p.warnings?.find((w) => w.code === "never_sent") as NeverSent | undefined;
  const part = p.running || !!so || unproven(p.warnings) || !!p.warnings?.some((w) => w.code === "so_far");
  const b = so ? so.best : p.best, best = useBest(b), on = p.computed_on;
  const said = <><bdi dir="ltr">{best.value}</bdi> · <bdi dir="ltr">{best.set}</bdi></>;
  if (part) return !b ? null : <p className="lp-best rx-now">{so ? t("rvBestSoFar", { n: fmtInt(so.back, lang), of: fmtInt(so.sent, lang), best: "" })
    : never && !never.star && never.completed ? <><span aria-hidden="true">○</span> {t("rvBestOf", { n: fmtInt(never.completed, lang), of: fmtInt(never.of, lang), what: marked`\u2066${list(never.values)}\u2069` })}: </> : `${t("rxStar")}: `}{said}</p>;
  // gone on without some of them: what the best stands on
  const back = gone && on && on.back !== on.sent;
  if (!b) return <span className="card-meta">{t("rcSoFar", { n: Math.max(rounds, p.points.length), back: p.runs.done + (p.written?.there ?? 0) })}</span>;
  return <p className="rx-star lp-best"><span className="rx-star-mark" aria-hidden="true">★</span> {back ? t("rvBestBack", { back: fmtInt(on.back, lang), sent: fmtInt(on.sent, lang) }) : t("rxStar")}: {said}</p>;
}

const without = (s: Study, rounds: number[]): Study => ({ ...s, gone_on_without: [...new Set([...roundChoice(s, "gone_on_without"), ...rounds])].sort((a, b) => a - b) });
const toFailed = (table: TableState) => () => { table.setView("sent"); table.setOnly("failed"); };

/** V2, V5: the round's failed runs in one line - how many, the program's own reason, and what can be done. all: nothing of the
 *  round came back (the main button runs it again, and there is nothing to go on without). */
function FailedRuns({ f, table, all }: { f: FailedRound; table: TableState; all: boolean }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const said = (x: string) => iso(x.replace(/[.\s]+$/, ""));
  const at = f.at, twice = f.twice, one = f.one_file, fix = at?.fix, dot = (x: string) => marked`${x}. `;
  const again = f.offer > 0 && !all && (
    <button className="btn outline sm rx-again" onClick={() => { void loopAct(t, "next", undefined, { failed: { rounds: [f.round] } }); }}>{f.offer === 1 ? t("rvAgainOne") : t("rvAgain", { n: fmtInt(f.offer, lang) })}</button>);
  return (
    <p className="rl warning rx-missing rx-failed" role="status" data-n={f.n} data-round={f.round}>
      {twice && twice.n === f.n && twice.one !== false ? dot(t("rvTwice", { reason: said(twice.reason) }))
        : <>{dot(at && f.said && !f.one ? t("rvLostAt", { n: fmtInt(at.n, lang), column: iso(at.column), value: iso(at.value), why: joined(f.said.map((x) => concludedSaid(t, x)), ", ") }) : at ? t(at.n === 2 ? "rvFailedBoth" : "rvFailedAt", { n: fmtInt(at.n, lang), column: iso(at.column), value: iso(at.value), reason: said(at.reason) })
          : f.said && !f.one && !(f.looked && f.reasons.length < 2) ? t("rvLostOf", { n: fmtInt(f.n, lang), sent: fmtInt(f.sent, lang), why: joined(f.said.map((x) => concludedSaid(t, x)), ", ") }) : f.looked && f.reasons.length < 2 ? t(f.n === f.sent ? "rvNoFileAll" : "rvNoFile", { n: fmtInt(f.n, lang), sent: fmtInt(f.sent, lang) }) : t("rvFailedOf", { n: fmtInt(f.n, lang), sent: fmtInt(f.sent, lang), reason: said(f.reason) }))}
          {twice && dot(twice.one !== false ? t("rvTwice", { reason: said(twice.reason) }) : t("rvTwiceN", { n: fmtInt(twice.n, lang) }))}</>}
      {f.outside && !f.looked && `${t("rvOutside")} `}
      {one ? <span className="rx-one-file" data-file={one.file}>{dot(t("rvOneFile", { f: iso(one.file), d: iso(f.looked ?? "") }))}{one.own_folder ? dot(t("rvOneFileDone")) : one.fix ? "" : dot(t("rvOneFileHow"))}</span>
        : f.looked && dot(t("rvLooked", { d: iso(f.looked) }))}
      {f.elsewhere && dot(t("rvElsewhere", { n: fmtInt(f.elsewhere.n, lang), d: iso(f.elsewhere.folder) }))}
      <span className="rx-acts">
        {f.elsewhere && <button className="btn primary sm rx-read-there" onClick={() => { void readThere(t, f.elsewhere!.dir, f.round); }}>{t("rvReadThere")}</button>}
        {one?.fix && <button className="btn primary sm rx-own-folder" title={t("rvOwnFolderTip", { put: one.fix[0].arg })} onClick={() => editStudy((s) => fixOnePlace(s, one.fix!))}>{t("rvOwnFolder")}</button>}
        {fix && <button className="btn outline sm rx-leave-value" onClick={() => { void editBy(fix.edits, (s) => without(s, [fix.gone_on_without])); }}>{t("rvLeaveOut", { column: iso(at!.column), value: iso(at!.value) })}</button>}
        {again}
        {!fix && !all && <button className="btn outline sm rx-go-on" onClick={() => editStudy((s) => without(s, [f.round]))}>{t("rxGoOn")}</button>}
        <button className="linklike rx-why" onClick={toFailed(table)}>{t("rxWhy")}</button></span></p>);
}

/** C1: runs of earlier rounds with no result, or of this one for another reason than a failure. */
function MissingRuns({ w, p, table }: { w: NonNullable<LoopProgress["warnings"]>[number]; p: LoopProgress; table: TableState }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const sent = w.sent ?? 0;
  const goOn = () => editStudy((s) => without(s, w.rounds ?? []));
  // a round that was stopped: the answer says how many came back, and the main button goes on with the rest - or this
  if (p.interrupted) return !p.computed_on?.back ? null : <p className="card-meta rx-left" data-n={sent - (w.back ?? 0)}><button className="linklike rx-go-on" onClick={goOn}>{t("rxGoOn")}</button></p>;
  return (
    <p className="rl warning rx-missing" role="status" data-n={sent - (w.back ?? 0)}>
      {t("rxMissing", { n: fmtInt(sent - (w.back ?? 0), lang), sent: fmtInt(w.of ?? sent, lang) })}{" "}
      <span className="rx-acts">{!!p.computed_on?.back && <button className="btn outline sm rx-go-on" onClick={goOn}>{t("rxGoOn")}</button>}
        <button className="linklike rx-why" onClick={toFailed(table)}>{t("rxWhy")}</button></span></p>);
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
