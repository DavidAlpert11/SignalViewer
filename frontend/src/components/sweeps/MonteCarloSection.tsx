/* MC (C7): the Monte Carlo section of Columns - ONE component for both screens, beside the linked parameters / design
   choices (PlanColumns, a study run from the app) and beside the design choices (RolesStep, a table opened).
   - A study file open (either screen): its `monte_carlo` block - on / off, samples per set, the seeds (as typed, checked;
     empty: 1..count), who runs the samples (one run per seed / my program), more samples for the leaders (adaptive). The
     seed column is the app's: on, the definition's table shows it as a fixed row (PlanColumns).
   - A table opened alone: the samples are in the table already - nothing to choose here; the column that has the role
     (Columns' radio) and how many samples per set and scenario were found.
   The statistic is the Goal step's (a control in one place): named here, read only. Every edit is editStudy (one Undo). */
import { useState } from "react";
import { onStudy } from "../../sweeps/keptStudies";
import { fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { mcOf, mcWarnings, readSeeds, seedsText, setMonteCarlo } from "../../sweeps/setup";
import { usePool } from "../../sweeps/pool";
import { goFlow, runStepOf } from "../../sweeps/goFlow";
import { useSweeps, type Study } from "../../sweeps/state";
import { Field } from "./Field";

const num = (v: string): number | null => (v.trim() === "" || !Number.isFinite(+v) ? null : Math.round(+v));

export default function MonteCarloSection({ table }: { table?: Study }) {
  const cs = useSweeps((x) => (onStudy(x) && !x.common.demo ? x.common.study : null));
  const program = useSweeps(runStepOf);
  if (!cs || (table && !program)) return table ? <TableSamples study={table} /> : null;
  return <StudyMonteCarlo table={table} />;
}

/** The samples a table holds: the seed column (its role is chosen in the table) and the samples per set and scenario. */
function Found({ study }: { study: Study }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const col = study.columns.find((c) => c.role === "mc_seed" && !study.question.removed.includes(c.name));
  const s = study.answer?.monteCarlo?.samples;
  if (!col) return null;
  if (!s) return <p className="hint mc-found">{col.name}</p>;
  return <p className="hint mc-found" data-min={s.min} data-max={s.max}>{s.min === s.max ? t("mcFound", { col: col.name, n: fmtInt(s.max, lang) })
    : t("mcFoundRange", { col: col.name, lo: fmtInt(s.min, lang), hi: fmtInt(s.max, lang) })}</p>;
}

/** The statistic, read only: it is set in Goal. */
function StatLine({ stat, goal }: { stat: string; goal: () => void }) {
  const t = useT();
  return (
    <p className="su-row mc-stat" data-stat={stat}>{t("mcStatistic")}:{" "}
      <button className="linklike mc-to-goal" onClick={goal}>{t("mcStatSetInGoal", { stat: t(`mcStat_${stat}` as never) })}</button></p>
  );
}

function TableSamples({ study }: { study: Study }) {
  const t = useT();
  const on = study.columns.some((c) => c.role === "mc_seed" && !study.question.removed.includes(c.name));
  return (
    <details className="sw-fold mc-section" data-on={on ? "1" : "0"} open={on}>
      <summary><b>{t("mcTitle")}</b> <span className="hint">{on ? "✓" : ""}</span></summary>
      {on ? <>
        <Found study={study} />
        <StatLine stat={study.question.monteCarlo?.statistic ?? "mean"} goal={() => useSweeps.getState().setView({ step: "roles" })} />
      </> : <p className="hint mc-none">{t("mcNoColumn")}</p>}
    </details>
  );
}

/** What the server says cannot work as meant (an up_to too small for a verdict, adaptive with the program's samples) - on
 *  the page, whether the part is open or not: nobody would look for it. */
export function McWarnings() {
  const t = useT();
  const study = useStudyPanel((x) => (x.open && !x.demo ? x.study : null)), path = useStudyPanel((x) => x.path);
  const { pool } = usePool(study && mcOf(study) ? study : null, path || null);
  return <>{mcWarnings(pool?.scenarios?.monte_carlo?.warnings).map((w, i) => <p key={i} className="sw-warn mc-warn" role="alert">{"text" in w ? w.text
    : w.key === "mcWarnUpTo" ? t("mcWarnUpTo", { up: w.upTo, stat: t(`mcStat_${w.stat}` as never), need: w.need }) : t("mcWarnInside")}</p>)}</>;
}

function StudyMonteCarlo({ table }: { table?: Study }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useStudyPanel((x) => x.study)!;
  const [bad, setBad] = useState(false);
  const mc = mcOf(study);
  const b = study.monte_carlo ?? {};
  const set = (o: Parameters<typeof setMonteCarlo>[1]) => editStudy((x) => setMonteCarlo(x, o));
  const goal = () => (table ? useSweeps.getState().setView({ step: "roles" }) : goFlow("columns"));
  return (
    <details className="sw-fold mc-section" data-on={mc ? "1" : "0"} open={!!mc}>
      <summary><b>{t("mcTitle")}</b> <span className="hint">{mc ? t("mcN", { n: fmtInt(mc.count, lang) }) : ""}</span></summary>
      <label className="su-check"><input type="checkbox" className="mc-on" checked={!!mc} onChange={(e) => set({ on: e.target.checked })} /> {t("mcOn")}</label>
      {table && <Found study={table} />}
      {!mc ? <p className="hint">{t("mcOffHint")}</p> : <>
        {table && <p className="hint">{t("mcStudyRuns")}</p>}
        <label className="su-row">{t("mcCount")}
          <Field num value={String(mc.count)} label={t("mcCount")} className="mc-count"
            onDone={(v) => { const n = num(v); if (n && n >= 1) set({ count: n }); }} /></label>
        <label className="su-row">{t("mcSeeds")}
          <Field num value={typeof b.seeds === "string" ? b.seeds : ""} label={t("mcSeeds")} className={`mc-seeds${bad ? " bad" : ""}`}
            ph={seedsText(mc.seeds)} onDone={(v) => { const ok = !v.trim() || !!readSeeds(v)?.length; setBad(!ok); if (ok) set({ seeds: v }); }} /></label>
        {bad ? <p className="sw-warn mc-seeds-bad" role="alert">{t("mcSeedsBad")}</p> : <p className="hint">{t("mcSeedsHint")}</p>}
        <div className="su-row">{t("mcMode")}
          <div className="seg mc-mode" role="group" aria-label={t("mcMode")}>
            {(["per_run", "inside"] as const).map((m) => <button key={m} data-mode={m} className={mc.mode === m ? "on" : ""} aria-pressed={mc.mode === m}
              onClick={() => set({ mode: m })}>{t(`mcMode_${m}`)}</button>)}
          </div></div>
        <p className="hint mc-mode-hint" dir="auto">{t(`mcModeHint_${mc.mode}`)}{mc.mode === "per_run" ? ` · ${t("mcRunsEach", { n: fmtInt(mc.count, lang) })}` : ""}</p>
        <StatLine stat={mc.statistic} goal={goal} />
        {mc.mode === "per_run" && <>
          <label className="su-check" title={t("mcAdaptiveHint")}><input type="checkbox" className="mc-adaptive" checked={!!mc.adaptive}
            onChange={(e) => set({ adaptive: e.target.checked })} /> {t("mcAdaptive")}</label>
          {mc.adaptive ? <>
            <label className="su-row">{t("mcTop")}
              <Field num value={String(mc.adaptive.top)} label={t("mcTop")} className="mc-top"
                onDone={(v) => { const n = num(v); if (n && n >= 2) set({ adaptive: { top: n } }); }} /></label>
            <label className="su-row">{t("mcUpTo")}
              <Field num value={String(mc.adaptive.up_to)} label={t("mcUpTo")} className="mc-up-to"
                onDone={(v) => { const n = num(v); if (n && n >= 1) set({ adaptive: { up_to: Math.max(n, mc.count) } }); }} /></label>
          </> : <p className="hint">{t("mcAdaptiveHint")}</p>}
        </>}
      </>}
    </details>
  );
}
