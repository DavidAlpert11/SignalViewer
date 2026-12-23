/* What the rounds so far say, above the round's bar - one line each: the best so far with its star, a click leads to
   Results (C1: runs that did not come back - amber, no star, until *Go on without them* is pressed once for the round); a
   round whose rows came back with other inputs than were sent (B7: one example, *Count by number* / *Leave out*); values
   that came back a little different (B4). The numbers are the server's (loop.progress, launcher.status). */
import { useEffect, useState } from "react";
import { fmtInt, fmtNum, useT } from "../../i18n";
import { useApp } from "../../store";
import { Icon } from "../../icons";
import { useStudyPanel, editStudy, isUnsaved, lookAtFile, refreshLoop, roundChoice } from "../../sweeps/studyStore";
import { studyApi } from "../../sweeps/studyApi";
import { notifyError } from "../../sweeps/notify";
import { termsOf } from "../../sweeps/objective";
import { goFlow } from "../../sweeps/goFlow";
import { loopAct } from "../../sweeps/loopAct";
import { iso } from "../../sweeps/runWhy";
import type { LoopProgress, RoundReport } from "../../sweeps/studyTypes";
import { saveStudyDialog } from "./StudyPanel";
import type { TableState } from "./RunTable";

/** The last round's report, read once when it ends or its choice changes (while it runs, the table under it polls). */
function useLastReport(p: LoopProgress | null): RoundReport | null {
  const path = useStudyPanel((x) => x.path);
  const last = useStudyPanel((x) => x.study?.history?.at(-1)?.round ?? 0);
  const key = path && last && !p?.running ? `${path}|${last}|${p?.points.length ?? 0}|${p?.computed_on?.back ?? ""}|${(p?.warnings ?? []).map((w) => w.code).join()}` : "";
  const [got, setGot] = useState<{ key: string; r: RoundReport | null }>({ key: "", r: null });
  useEffect(() => {
    if (!key) return;
    let live = true;
    studyApi.status(path, false).then((st) => { if (live) setGot({ key, r: st.report ?? null }); }).catch(() => { /* no report: nothing to say */ });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the key holds the path
  }, [key]);
  return got.key === key ? got.r : null;
}

export default function RoundNotices({ table }: { table: TableState }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useStudyPanel((s) => s.study)!;
  const p = useStudyPanel((s) => s.loopProgress);
  const report = useLastReport(p);
  const n = study.history?.length ?? 0;
  if (!n && !p?.points.length && !p?.error) return null;
  const miss = p?.running ? undefined : p?.warnings?.find((w) => w.code === "runs_missing");
  const m = p?.running ? undefined : report?.match;
  const out = roundChoice(study, "left_out").includes(report?.round ?? -1);
  return (
    <>
      <div className="rc-sofar" data-rounds={n}>
        {miss ? <MissingRuns w={miss} p={p!} table={table} /> : p && <StarLine p={p} />}
        <span className="spacer" />
        <button className="btn ghost sm lp-reset" disabled={!!p?.running} title={t("lpResetHint")} onClick={() => { void loopAct(t, "reset"); }}><Icon.Reset /> {t("lpStartOverBtn")}</button>
      </div>
      {m?.state === "unmatched" && !out && report && <Unmatched r={report} />}
      {m && m.state !== "unmatched" && m.returned && <p className="rl warning rx-returned" role="note" data-n={m.returned.rows}>
        {t("rxReturned", { n: fmtInt(m.returned.rows, lang), run: m.returned.run, col: iso(m.returned.column), sent: iso(m.returned.sent), back: iso(m.returned.back) })}</p>}
      {m?.state === "ok" && m.far > 0 && <p className="rl warning rx-far" role="note" data-n={m.far}>{t("rxFar", { n: fmtInt(m.far, lang) })}{" "}
        {m.example && t("rxExample", { run: m.example.run, col: iso(m.example.column), sent: iso(m.example.sent), back: iso(m.example.back) })}</p>}
      {m?.state === "ok" && m.by_inputs > 0 && <p className="rl rx-by-inputs" role="note">{t("rxByInputs")}</p>}
    </>
  );
}

/** The best's value by its name, as Results says it (a weighted goal: the score, 1 = best), and its set. */
function useBest(p: LoopProgress): { value: string; set: string } {
  const t = useT();
  const o = useStudyPanel((s) => s.study?.tables[0]?.objective);
  if (!p.best) return { value: "", set: "" };
  const weighted = termsOf(o).length > 0;
  return { value: `${weighted ? t("swScoreOne") : o?.expr ?? ""} ${fmtNum(weighted ? 1 - p.best.score : p.best.score, "en", 5)}`.trim(),
    set: Object.entries(p.best.values).map(([k, v]) => `${k} = ${typeof v === "number" ? Number(v.toPrecision(6)) : v}`).join(", ") };
}

function StarLine({ p }: { p: LoopProgress }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const best = useBest(p);
  const on = p.computed_on;
  const back = on && <span className="card-meta rx-back">{t("rxStarBack", { back: fmtInt(on.back, lang), sent: fmtInt(on.sent, lang) })}</span>;
  if (!p.best) return back ?? <span className="card-meta">{t("rcSoFar", { n: p.points.length, back: p.runs.done })}</span>;
  return (
    <button className="rx-star lp-best" title={t("rxToResults")} onClick={() => goFlow("results")}>
      <span className="rx-star-mark" aria-hidden="true">★</span> {t("rxStar")}: <b><bdi>{best.value}</bdi></b> · <bdi dir="ltr">{best.set}</bdi> {back}<span className="linklike">{t("rxToResults")} {lang === "he" ? "←" : "→"}</span></button>);
}

function MissingRuns({ w, p, table }: { w: NonNullable<LoopProgress["warnings"]>[number]; p: LoopProgress; table: TableState }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const best = useBest(p);
  const sent = w.sent ?? 0;
  const goOn = () => editStudy((s) => ({ ...s, gone_on_without: [...new Set([...roundChoice(s, "gone_on_without"), ...(w.rounds ?? [])])].sort((a, b) => a - b) }));
  return (
    <p className="rl warning rx-missing" role="status" data-n={sent - (w.back ?? 0)}>
      <b>{t("rxMissing", { n: fmtInt(sent - (w.back ?? 0), lang), sent: fmtInt(sent, lang) })}</b>{" "}
      {p.best && t("rxMissingBest", { best: `\u2068${best.value} (${best.set})\u2069` })}{" "}
      <button className="btn outline sm rx-why" onClick={() => { table.setView("sent"); table.setOnly("failed"); }}>{t("rxWhy")}</button>{" "}
      <button className="btn outline sm rx-go-on" onClick={goOn}>{t("rxGoOn")}</button></p>);
}

/** B7: the choice is written by the server into the study's file (the round's table is made again with it), then read. */
function Unmatched({ r }: { r: RoundReport }) {
  const t = useT();
  const path = useStudyPanel((s) => s.path);
  const [busy, setBusy] = useState(false);
  const m = r.match!, e = m.example;
  const choose = async (c: "by_number" | "left_out") => {
    if (isUnsaved() && !(await saveStudyDialog(t))) return;
    setBusy(true);
    try { await studyApi.unmatched(path, r.round, c); await lookAtFile(); await refreshLoop(); } catch (x) { notifyError(x); } finally { setBusy(false); }
  };
  return (
    <div className="rx-unmatched" role="alert" data-round={r.round}>
      <p><b>{t("rxUnmatched", { k: r.round, far: m.far, rows: m.rows })}</b> {e && t("rxExample", { run: e.run, col: iso(e.column), sent: iso(e.sent), back: iso(e.back) })}</p>
      <p><button className="btn outline sm rx-by-number" disabled={busy} title={t("rxByNumberTip")} onClick={() => { void choose("by_number"); }}>{t("rxByNumber")}</button>{" "}
        <button className="btn outline sm rx-leave-out" disabled={busy} title={t("rxLeaveOutTip")} onClick={() => { void choose("left_out"); }}>{t("rxLeaveOut")}</button></p>
    </div>
  );
}
