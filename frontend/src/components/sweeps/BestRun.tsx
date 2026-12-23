/* The owner (2026-12-14): "a clear place to see the best run, if a run holds every condition". One card, from the
   study's own ranking (the goal as it is now - every round, re-ranked when the goal changes): the best set that holds
   every condition, its value, the round it came from, and a button that shows it in Results (its table opened, the set
   picked). None holds yet: it says so, and the closest set with the condition it fails. At the top of Next runs (every
   tab) and in Results while no table is open. */
import { fmtNum, fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { showStudyTable, useStudyPanel } from "../../sweeps/studyStore";
import { hasLimits } from "../../sweeps/setup";
import { useSweeps } from "../../sweeps/state";
import { goFlow } from "../../sweeps/goFlow";
import { notifyError } from "../../sweeps/notify";
import type { CommonRow, Values } from "../../sweeps/studyTypes";
import { putInReport } from "../../sweeps/reportPart";

const setText = (v: Values) => Object.entries(v).filter(([, x]) => x !== null).map(([k, x]) => `${k} = ${typeof x === "number" ? fmtNum(x, "en", 5) : x}`).join(", ");
// the table's answer holds 32-bit floats (Ki 1.44 reads 1.4400000572): equal to six digits
const same = (a: unknown, b: unknown) => (typeof a === "number" && typeof b === "number" ? Math.abs(a - b) <= 1e-6 * Math.max(1, Math.abs(a), Math.abs(b)) : String(a) === String(b));

/** The best set's table opened in Results with the set picked (its row in the sets table, drawn thick). */
async function showBestInResults(row: CommonRow): Promise<void> {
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

export default function BestRun() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const result = useStudyPanel((s) => s.result);
  const study = useStudyPanel((s) => s.study);
  const tried = useStudyPanel((s) => s.loopProgress?.tried);
  // C1: runs of a counted round did not come back - no star until the user goes on without them
  const short = useStudyPanel((s) => !!s.loopProgress?.warnings?.some((w) => w.code === "runs_missing" || w.code === "round_not_matched"));
  if (!result?.rows.length || !study?.history?.length) return null;
  const best = result.rows.find((r) => r.feasible);
  const holding = result.counts.feasible, of = result.counts.values;
  const tb = result.tables[0];
  if (!best) {
    // the closest: the set whose failing condition misses by the least (the ranking leaves the failing sets unordered)
    const miss = (r: CommonRow) => Math.min(...r.tables.map((x) => (x.failed && x.failed.by !== null ? Math.abs(x.failed.by) : Infinity)));
    const near = result.rows.reduce((a, r) => (miss(r) < miss(a) ? r : a), result.rows[0]);
    const f = near.tables.find((x) => x.failed && x.failed.by !== null)?.failed ?? near.tables.find((x) => x.failed)?.failed;
    const where = f?.scenario ? ` (${setText(f.scenario)})` : "";
    return (
      <div className="card sw-best-run none" data-testid="sw-best-run" data-holds="0">
        <span className="card-title">{t("brNoneTitle")}</span>
        <p className="card-meta">{t("brNone", { n: fmtInt(of, lang) })}</p>
        {/* MS-1: sets that have no value (made before an input existed, an output not written) are not "close": the reason */}
        {f && (f.before || f.no_value) ? <p className="hint sw-best-why">{f.before ? t("cpBefore", { c: f.before }) : t("cpNoValue", { c: f.no_value! })}</p>
          : f && <p className="hint">{t("brClosest")} <bdi dir="ltr">{setText(near.values)}</bdi> · {t("brFails", {
            c: f.constraint, by: f.by === null ? "" : fmtNum(Math.abs(f.by), lang, 4) })}{where}</p>}
      </div>
    );
  }
  const round = tried?.find((x) => Object.entries(best.values).every(([k, v]) => same(x.values[k], v)))?.round;
  // SM-E18: several outputs with weights - the score as Results says it (1 = the best on every one), not the formula
  const weighted = !!tb?.goal;
  const goal = weighted ? t("swScoreOne") : tb?.objective ? `${tb.objective} (${t(tb.sense === "max" ? "brMax" : "brMin")})` : "";
  return (
    <div className={`card sw-best-run${short ? " short" : ""}`} data-testid="sw-best-run" data-holds={holding}>
      <span className="card-title">{!short && "★ "}{t(short ? "brShort" : hasLimits(study) ? "brTitle" : "sfBest")}</span>
      <p className="sw-best-run-set"><bdi dir="ltr">{setText(best.values)}</bdi></p>
      <p className="card-meta">
        {goal && best.score !== null ? <>{goal} = <b>{fmtNum(weighted ? 1 - best.score : best.score, lang, 4)}</b>{weighted && <> <bdi dir="ltr" className="hint">{tb.goal}</bdi></>} · </> : <>{t("brNoObjective")} · </>}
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
