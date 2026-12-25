/* The owner (2026-12-14): "a clear place to see the best run, if a run holds every condition". One card: the head of the study's
   conclusion as Results prints it (W9: which combination, its mark, or why there is none yet), the round it came from, and a button
   that shows it in Results (its table opened, the combination picked). With the rounds in Run, and in Results while no table is open. */
import { useEffect, useState } from "react";
import { fmtInt, useT } from "../../i18n";
import { headLines, headTitle, partsSaid } from "../../sweeps/conclusion";
import type { ConclusionHead } from "../../sweeps/model";
import { studyApi } from "../../sweeps/studyApi";
import { useApp } from "../../store";
import { reqOf, showStudyTable, useStudyPanel } from "../../sweeps/studyStore";
import { hasLimits } from "../../sweeps/setup";
import { useSweeps } from "../../sweeps/state";
import { goFlow } from "../../sweeps/goFlow";
import { notifyError } from "../../sweeps/notify";
import type { CommonRow } from "../../sweeps/studyTypes";
import { putInReport } from "../../sweeps/reportPart";

// the table's answer holds 32-bit floats (Ki 1.44 reads 1.4400000572): equal to six digits
const same = (a: unknown, b: unknown) => (typeof a === "number" && typeof b === "number" ? Math.abs(a - b) <= 1e-6 * Math.max(1, Math.abs(a), Math.abs(b)) : String(a) === String(b));

/** The best set's table opened in Results with the set picked (its row in the sets table, drawn thick). */
async function showBestInResults(row: Pick<CommonRow, "values">): Promise<void> {
  const study = useStudyPanel.getState().study;
  const tb = study?.tables[0];
  if (!tb) return;
  await showStudyTable(tb.id);
  const own = Object.fromEntries(Object.entries(tb.rename ?? {}).map(([raw, shared]) => [shared, raw]));
  const end = Date.now() + 20000;
  while (Date.now() < end) {                          // the table's answer comes from the server
    const st = useSweeps.getState(), s = st.studies[st.active], a = s?.answer;
    if (a) {
      const cols = Object.keys(row.values).map((n) => a.sets.find((c) => c.name === n) ?? a.sets.find((c) => c.name === own[n]));
      const n = a.sets[0]?.values.length ?? 0;
      let at = -1;
      for (let i = 0; i < n && at < 0; i++) {
        if (cols.every((c, k) => c && same(c.kind === "cat" ? c.labels?.[c.values[i]] : c.values[i], Object.values(row.values)[k]))) at = i;
      }
      st.setView({ show: "all", activeGroup: undefined, pinned: at >= 0 ? at : null });
      goFlow("results");
      return;
    }
    await new Promise((r) => window.setTimeout(r, 200));
  }
  goFlow("results");
}

type Head = { head: ConclusionHead | null; /** the combination it stars: of several that give the same, not always the ranking's first */ best: Record<string, number | string> | null };
const NO_HEAD: Head = { head: null, best: null };
/** The study's head, asked again when its ranking is: one answer for the card and for Results (W9). */
function useHead(): Head {
  const result = useStudyPanel((s) => s.result);
  const [got, setGot] = useState<{ of: unknown; h: Head }>({ of: null, h: NO_HEAD });
  useEffect(() => {
    if (!result?.rows.length || !useStudyPanel.getState().study?.history?.length) return;
    let live = true;
    studyApi.head(reqOf()).then((r) => { if (live) setGot({ of: result, h: { head: r.head, best: r.best ?? null } }); }).catch(() => { if (live) setGot({ of: result, h: NO_HEAD }); });
    return () => { live = false; };
  }, [result]);
  return got.of === result ? got.h : NO_HEAD;
}

export default function BestRun() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const result = useStudyPanel((s) => s.result);
  const study = useStudyPanel((s) => s.study);
  const tried = useStudyPanel((s) => s.loopProgress?.tried);
  const { head, best: starred } = useHead();
  if (!result?.rows.length || !study?.history?.length) return null;
  const first = result.rows.find((r) => r.feasible);
  const best = first && starred ? { values: starred } : first;
  const holding = result.counts.feasible, of = result.counts.values;
  if (!head) return null;
  // MS-1: combinations that have no value (made before an input existed, an output not written) are not "close": the reason
  const f = best ? undefined : result.rows.flatMap((r) => r.tables).find((x) => x.failed?.before || x.failed?.no_value)?.failed;
  const lines = [...headLines(t, head), ...head.notes.filter((x) => x.code === "h_written").map((x) => partsSaid(t, [x], true))];        // (no strip beside it to say so)
  if (!best) return (
    <div className="card sw-best-run none" data-testid="sw-best-run" data-holds="0" data-state={head.state}>
      <span className="card-title">{headTitle(t, head)}</span>
      {lines.map((x) => <p key={x} className="card-meta">{x}</p>)}
      {f && <p className="hint sw-best-why">{f.before ? t("cpBefore", { c: f.before }) : t("cpNoValue", { c: f.no_value! })}</p>}
    </div>
  );
  // the round of the one the head is about: the chosen one, when it is that
  const about = head.mark === "chosen" ? (study as { chosen?: { set?: Record<string, number | string> } }).chosen?.set ?? best.values : best.values;
  const round = tried?.find((x) => Object.entries(about).every(([k, v]) => same(x.values[k], v)))?.round;
  const open = head.mark === "none" || head.tone === "warn";
  return (
    <div className={`card sw-best-run${open ? " short" : ""}`} data-testid="sw-best-run" data-holds={holding} data-state={head.state}>
      <span className="card-title">{headTitle(t, head)}</span>
      {lines.map((x) => <p key={x} className="card-meta">{x}</p>)}
      <p className="card-meta">
        {round !== undefined && <>{t("brRound", { k: round })} · </>}
        {hasLimits(study) ? t("brHold", { n: fmtInt(holding, lang), of: fmtInt(of, lang) }) : t("swStNoGoal", { of: fmtInt(of, lang) })}
      </p>
      <div className="card-next">
        <button className="btn primary sw-best-run-show" onClick={() => { void showBestInResults(best).catch(notifyError); }}>{t("brShow")}</button>
        <button className="btn outline sw-best-run-report" title={t("swReportHint")} onClick={() => { void putInReport(); }}>{t("swReportBtn")}</button>
      </div>
    </div>
  );
}
