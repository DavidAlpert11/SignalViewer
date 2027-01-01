/* SC (owner, 2026-12-17): "must the scenarios all run?" - one control, where the next round's number of runs is said
   (Next runs, *The next round*): every scenario for each proposed point (the default), one scenario per point
   (sampled), or the chosen scenarios; a continuous scenario cannot be crossed - N draws per point, the same draws for
   every point. The cost is said before running ("8 points × 6 scenarios = 48 runs") and a budget of runs as points.
   It holds for every way a round is proposed (round 1, the envelope's next part, near the best, genetic, my
   optimizer, by hand, the suggested sets sent). The study's `next.scenarios` (one Undo); svcore/scenarios.py runs it. */
import { handsBusy } from "../../keys";
import { useEffect, useRef } from "react";
import { fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { pickOf, readiness } from "../../sweeps/setup";
import { usePool } from "../../sweeps/pool";
import { isChosen, nextPoints, pointsFor, scenarioSettings, setScenarios, toggleChosen, SCENARIO_MODES } from "../../sweeps/scenarioChoice";
import { onPlaceRequest, takePlace } from "../../sweeps/studyOpen";
import { openFolds } from "../../sweeps/folds";
import { Field } from "./Field";

const MODE_KEY = { all: "scAll", sample: "scSample", chosen: "scChosen" } as const;
const HINT_KEY = { all: "scHint_all", sample: "scHint_sample", chosen: "scHint_chosen" } as const;

export default function ScenarioChoice({ first }: { first: boolean }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useStudyPanel((s) => s.study)!;
  const path = useStudyPanel((s) => s.path);
  const pick = first ? pickOf(study) : null;
  const { pool } = usePool(study, path, pick);
  const box = useRef<HTMLElement>(null);
  // Ctrl+K "Scenarios for each proposed point" (commands.ts): brought into view and focused - once it is on screen (it
  // waits for the server's count, and since SM-E19 it is inside a fold of the round, opened for it)
  const asked = useRef(false);
  const show = () => {
    if (!asked.current || !box.current) return;
    asked.current = false;
    openFolds(box.current);
    box.current.scrollIntoView({ block: "center" });
    if (!handsBusy(document.activeElement)) box.current.querySelector<HTMLButtonElement>("button.on")?.focus();
  };
  const has = !!pool?.scenarios?.has;
  useEffect(() => {
    const go = () => { if (takePlace("scenarios")) { asked.current = true; window.setTimeout(show, 50); } };
    go();
    return onPlaceRequest(go);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- the request is taken once; show reads refs only
  }, []);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(show, [has]);
  const info = pool?.scenarios;
  if (!info?.has) return null;
  const st = scenarioSettings(study);
  const mode = info.mode;
  const per = info.per_point;
  const points = first ? (pick ? pool?.pick?.sets ?? null : readiness(study).sets || null) : nextPoints(study, null, false);
  const maxRuns = study.next?.stop?.max_runs;
  const cont = info.tables.flatMap((tb) => tb.columns.filter((c) => c.continuous).map((c) => ({ ...c, table: tb.table })));
  const finite = info.tables.flatMap((tb) => tb.columns.filter((c) => c.values).map((c) => ({ ...c, table: tb.table })));
  return (
    <section ref={box} className="sc-choice" data-mode={mode} data-per={per} aria-label={t("scTitle")}>
      <div className="su-row">{t("scTitle")}
        <div className="seg sc-mode" role="group" aria-label={t("scTitle")}>
          {SCENARIO_MODES.map((m) => <button key={m} data-mode={m} className={mode === m ? "on" : ""} aria-pressed={mode === m}
            title={t(HINT_KEY[m])} onClick={() => editStudy((x) => setScenarios(x, { mode: m }))}>{t(MODE_KEY[m])}{m === "chosen" ? (lang === "he" ? " ◂" : " ▸") : ""}</button>)}
        </div></div>
      <p className="card-meta sc-hint">{t(HINT_KEY[mode])}</p>
      {mode === "chosen" && finite.map((c) => (
        <div key={`${c.table}/${c.name}`} className="sc-col" data-col={c.name}>
          <bdi dir="ltr"><b>{c.name}</b></bdi>
          {(c.values ?? []).map((v) => (
            <label key={String(v)} className="sc-val">
              <input type="checkbox" checked={isChosen(study, c.table, c.name, v)}
                onChange={() => editStudy((x) => toggleChosen(x, c.table, c.name, v, c.values ?? []))} />
              <bdi dir="ltr">{String(v)}</bdi></label>))}
        </div>))}
      {cont.length > 0 && <div className="sc-cont">
        <p className="hint">{t("scContinuous", { names: cont.map((c) => `${c.name} (${c.continuous![0]} … ${c.continuous![1]})`).join(", "), n: st.draws })}</p>
        <label className="su-row">{t("scDraws")}
          <Field num value={String(st.draws)} label={t("scDraws")} className="sc-draws"
            onDone={(v) => { const n = Math.round(Number(v)); if (Number.isFinite(n) && n >= 1) editStudy((x) => setScenarios(x, { draws: n })); }} /></label>
      </div>}
      <p className="card-meta sc-cost" data-runs={points !== null ? points * per : ""}>
        {points ? t("scCost", { points: fmtInt(points, lang), per: fmtInt(per, lang), runs: fmtInt(points * per, lang) })
          : t("scPerPoint", { per: fmtInt(per, lang) })}</p>
      {mode === "all" && !info.affordable && <p className="sw-warn sc-many">{t("scMany", { n: fmtInt(info.cross, lang) })}</p>}
      {!!maxRuns && maxRuns > 0 && <p className="hint sc-budget">{t("scBudget", { runs: fmtInt(maxRuns, lang), points: fmtInt(pointsFor(maxRuns, per), lang), per: fmtInt(per, lang) })}</p>}
    </section>
  );
}
