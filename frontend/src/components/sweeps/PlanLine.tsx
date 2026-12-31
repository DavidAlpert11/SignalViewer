/* SWP-5 (owner, 2026-12-28: "should all these settings not be close to the play button?"): the plan, in the run bar, read as a
   sentence - before the button what a round is (*A round: [152] [combinations] × 3 scenarios = 456 runs · chosen [..] · [7] at
   once*), after it how many rounds (*this round | [5] rounds | [2000] runs in all | until it converges*). What a chosen way still
   needs room for (a condition, a command, a list by hand) stays above the runs (RunPanel's HowChosen). */
import { useState } from "react";
import { fmtInt, useT, type TKey } from "../../i18n";
import { useApp } from "../../store";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { defaultWorkers, mcSamples, pickOf, round1Parts, runWhere, setNext, setPick, setRun } from "../../sweeps/setup";
import { usePool } from "../../sweeps/pool";
import { BIG_ROUND, combosFor, differs, endOf, laterSize, smaller, sizeOf, withLater, withSize, type End } from "../../sweeps/plan";
import { atTime, howLong, timeOf } from "../../sweeps/roundNow";
import { beginOf, type When } from "../../sweeps/startWhen";
import { changeRun, heldWords, nameOf, useRunning, type Job } from "../../running";
import type { Estimate, RoundPick, RoundTable } from "../../sweeps/studyTypes";
import { Field } from "./Field";
import { FieldHelp } from "./FieldHelp";
import { StopWhen, StrategySelect } from "./NextChoice";

const HOWS: { how: RoundPick["how"] | "grid"; key: TKey; tip: TKey }[] = [
  { how: "grid", key: "tkGrid", tip: "tkGridTip" }, { how: "first", key: "tkFirst", tip: "tkFirstTip" }, { how: "spread", key: "tkSpread", tip: "tkSpreadTip" },
  { how: "where", key: "tkWhere", tip: "tkWhereTip" }, { how: "all", key: "tkAll", tip: "tkAllTip" },
];
const whole = (v: string): number | null => (v.trim() && Number.isFinite(+v) ? Math.max(1, Math.round(+v)) : null);

export interface PlanProps {
  /** round 1, chosen as round 1 is (from the values typed) */ first: boolean;
  nx: RoundTable | null | undefined;
  /** how many runs the press sends (null: not counted) */ runs: number | null;
  estimate: Estimate | null | undefined;
}

/** Runs per combination (scenarios x seeds), its parts, and what round 1 takes. */
function usePer() {
  const study = useStudyPanel((s) => s.study)!;
  const path = useStudyPanel((s) => s.path);
  const { pool } = usePool(study, path, pickOf(study));
  const seeds = mcSamples(study, pool?.scenarios);
  const per = Math.max(1, pool?.combos ?? 1);
  return { per, scen: round1Parts(1, per, seeds, true).combos, seeds, pool };
}

/** How many at once - the one number there is (`local_workers`, also on the Runs page); while a round runs it is told to the
 *  manager, and taken from the next run that starts. */
export function AtOnce({ job, running }: { job?: Job; running: boolean }) {
  const t = useT();
  const study = useStudyPanel((s) => s.study)!;
  const loop = useStudyPanel((s) => s.loopProgress);
  const def = defaultWorkers(loop?.launcher?.default_workers);
  const cores = useRunning((s) => s.data?.computer.cores ?? 0);
  if (runWhere(study) !== "pc" || (running && job && !job.here)) return null;
  const value = (running ? job?.at_once : null) ?? study.launcher?.local_workers ?? null;
  const held = running && job ? heldWords(job, cores) : "";
  return (
    <span className="rb-at-once">
      <Field num value={value ? String(value) : ""} ph={String(def)} label={t("rnwAtOnce")} className="rb-workers"
        onDone={(v) => { const n = whole(v); if (running && job) void changeRun(job, { at_once: n }); else editStudy((x) => setRun(x, { where: "pc", workers: n })); }} />
      {held ? <span className="hint rnw-may">{held}</span> : <span>{t("rbAlwaysFull")}</span>}
    </span>
  );
}

/** Before the button: what a round is and how it is chosen. */
export function PlanSentence({ first, nx, runs }: PlanProps) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useStudyPanel((s) => s.study)!;
  const { per, scen, seeds } = usePer();
  const next = study.next ?? {};
  const way = next.strategy ?? "near", end = endOf(study);
  const pick = pickOf(study), how = pick?.how ?? "grid";
  const unit = next.batch_in === "runs" ? "runs" : "combos";
  // (a number typed as runs is shown as typed while it still makes that many combinations)
  const [typed, setTyped] = useState<number | null>(null);
  const [kept, setKept] = useState(false);
  const typedOn = !!nx?.typed?.on;
  const hasSize = first ? !!pick && how !== "all" : !typedOn && nx?.around?.mode !== "one" && (way === "near" || way === "genetic" || way === "external" || way === "pool");
  const size = sizeOf(study, first);
  const apart = first && hasSize && (kept || differs(study));
  const field = (n: number) => String(unit === "combos" ? n : typed !== null && combosFor(typed, unit, per) === n ? typed : n * per);
  const sets = nx && nx.total > 0 ? nx.counts.sets : null;
  const n = (v: number) => fmtInt(v, lang);
  const write = (v: string, to: (n: number) => void) => { const x = whole(v); if (x === null) return; setTyped(x); to(combosFor(x, unit, per)); };
  const only = hasSize && size !== null && sets !== null && nx!.kind === "new" && !nx!.counts.off && !nx!.counts.added && sets < size ? sets : null;
  const advice = smaller(end, first ? laterSize(study) : size ?? 0, next.rounds ?? 0);
  // round 1 has a number of its own, or none: the rounds after it are typed beside it
  const after = first && end !== "round" && (apart || !hasSize);
  return (
    <div className="rn-plan rb-plan" data-run={end}>
      <span className={first ? "rb-line tk" : "rb-line"} data-how={first ? how : undefined}>
        <span className="rn-plan-head">{apart ? t("plRound", { k: 1 }) : t("rbARound")}</span>
        {first && <select className="tk-how" value={how} aria-label={t("tkTake")} title={t(HOWS.find((h) => h.how === how)!.tip)}
          onChange={(e) => { const h = e.target.value as RoundPick["how"] | "grid"; editStudy((x) => setPick(x, h === "grid" ? null : { how: h, n: h === "where" ? null : pick?.n ?? laterSize(study), where: pick?.where ?? "" })); }}>
          {HOWS.map((h) => <option key={h.how} value={h.how}>{t(h.key)}</option>)}</select>}
        {hasSize ? <>
          <Field num value={size === null ? "" : field(size)} ph={how === "where" && first ? "∞" : undefined} label={t("lpTakeHowMany")} className={`lp-size${first ? " tk-n" : ""}${way === "pool" && !first ? " lp-take-n" : ""}`}
            onDone={(v) => { if (first && !v.trim()) editStudy((x) => setPick(x, { ...pick!, n: null })); else write(v, (c) => editStudy((x) => withSize(x, c, { first, apart }))); }} />
          <select className="rb-unit" value={unit} aria-label={t("rbUnit")} onChange={(e) => { setTyped(null); editStudy((x) => setNext(x, { batchIn: e.target.value as "combos" | "runs" })); }}>
            <option value="combos">{t("plCombos")}</option><option value="runs">{t("rbRuns")}</option></select>
          <FieldHelp field="round_size" onPut={(v) => write(v, (c) => editStudy((x) => withSize(x, c, { first, apart })))} />
        </> : sets !== null && <span className="rn-plan-count" data-sets={sets}>{t("plComboCount", { n: n(sets) })}</span>}
        {scen > 1 && <span className="rb-times">{t("rbTimes", { n: n(scen) })}</span>}
        {seeds > 1 && <span className="rb-times">{t("rbSeeds", { n: n(seeds) })}</span>}
        {runs !== null && <span className="rb-said" data-runs={runs}>= {unit === "runs" && sets !== null ? `${t("plComboCount", { n: n(sets) })}, ` : ""}{runs === 1 ? t("rbRunOne") : t("rbRunsN", { n: n(runs) })}</span>}
      </span>
      <span className="rb-line">
        {!first && <span className="rb-way">{t("plChosen")} <StrategySelect typed={nx?.typed} left={nx?.left} around={nx?.around !== undefined} /></span>}
        <AtOnce running={false} />
        {first && hasSize && (end !== "round" || apart) && <label className="rb-apart"><input type="checkbox" checked={apart}
          onChange={(e) => { setKept(e.target.checked); if (!e.target.checked && size !== null) editStudy((x) => withLater(x, size)); }} /> {t("rbApart")}</label>}
        {after && <label className="rb-after">{t("rbAfter")} <Field num value={String(laterSize(study))} label={t("rbAfter")} className="rb-after-n"
          onDone={(v) => { const x = whole(v); if (x !== null) editStudy((s) => withLater(s, x)); }} /></label>}
      </span>
      {only !== null && <span className="rb-line rb-only" data-only={only}>{only === 1 ? t("rbOnlyOne") : t("rbOnly", { n: n(only) })}</span>}
      {advice && <span className="rb-line rb-advice">{t("rbSmallerFind", { n: BIG_ROUND })}{" "}
        <button type="button" className="linklike rb-smaller" onClick={() => editStudy((x) => {
          const y = first ? withSize(x, advice.size, { first, apart: false }) : withLater(x, advice.size);
          return advice.rounds ? setNext(y, { rounds: advice.rounds }) : y;
        })}>{advice.rounds ? t("rbMakeRounds", { k: n(advice.rounds), n: n(advice.size) }) : t("rbMakeSize", { n: n(advice.size) })}</button></span>}
    </div>
  );
}

/** When the press begins: now, at a time, or when another study of the Runs page ends. */
export function StartWhen({ when, onWhen, others }: { when: When; onWhen: (w: When) => void; others: Job[] }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const said = beginOf(when, others.map((j) => j.id));
  return (
    <span className="rb-when" data-when={when.kind}>
      <label>{t("rnwStart")}{" "}
        <select className="rb-when-kind" value={when.kind} onChange={(e) => onWhen({ ...when, kind: e.target.value as When["kind"] })}>
          <option value="now">{t("rnwStartNowOpt")}</option><option value="at">{t("rnwStartAt")}</option><option value="after">{t("rnwStartAfter")}</option></select></label>
      {when.kind === "at" && <>
        <input type="time" className="rb-when-time" value={when.time} aria-label={t("rnwTime")} title={t("rnwTime")} onChange={(e) => onWhen({ ...when, time: e.target.value })} />
        <input type="date" className="rb-when-date" value={when.date} aria-label={t("rnwDate")} title={t("rnwDate")} onChange={(e) => onWhen({ ...when, date: e.target.value })} />
        {said && "begin" in said && "at" in said.begin && <span className="rb-when-said" title={t("rnwWaitsTip")}>{t("rnwWillStart", { at: atTime(said.begin.at, lang) })}</span>}</>}
      {when.kind === "after" && (others.length ? <select className="rb-when-which" value={when.after} aria-label={t("rnwWhich")} onChange={(e) => onWhen({ ...when, after: e.target.value })}>
        <option value="">{t("rnwWhichPh")}</option>{others.map((j) => <option key={j.id} value={j.id}>{nameOf(j)}</option>)}</select>
        : <span className="rb-when-said">{t("rnwNoneToWait")}</span>)}
    </span>
  );
}

const ENDS: End[] = ["round", "rounds", "runs", "converge"];

/** After the button: how many rounds one press makes - four equal choices -, what else stops them, and what they come to. */
export function RoundsChoice({ first, runs, estimate }: Omit<PlanProps, "nx">) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useStudyPanel((s) => s.study)!;
  const { per } = usePer();
  const next = study.next ?? {};
  const end = endOf(study);
  const later = laterSize(study) * per, round = runs ?? later;
  const def = { rounds: next.rounds ?? 5, runs: next.runs ?? Math.max(1, later * 10) };
  const choose = (e: End, v?: number) => editStudy((s) => setNext(s, { run: e, ...(e === "rounds" ? { rounds: v ?? def.rounds } : e === "runs" ? { runs: v ?? def.runs } : {}) }));
  const total = end === "rounds" ? round + (def.rounds - 1) * later : end === "runs" ? def.runs : null;
  // (one round: what the server expects of it, when a run was timed before)
  const time = total ? timeOf(t, estimate, total) : end === "round" && estimate?.left_s ? howLong(t, estimate.left_s) : "";
  return (
    <div className="rb-ends">
      <span className="lp-run-mode" role="radiogroup" aria-label={t("plRun")}>
        <span className="rb-long">{t("plRun")}</span>
        {ENDS.map((e) => <label key={e} className={`rb-end${end === e ? " on" : ""}`} data-run={e}>
          <input type="radio" name="rb-end" value={e} checked={end === e} onChange={() => choose(e)} />
          {(e === "rounds" || e === "runs") && <Field num value={String(def[e])} label={t(e === "rounds" ? "rbRounds" : "rbInAll")} className={`rb-${e}-n`}
            onDone={(v) => { const x = whole(v); if (x !== null) choose(e, x); }} />}
          <span>{t(e === "round" ? (first ? "plThisRound" : "plOneRound") : e === "rounds" ? "rbRounds" : e === "runs" ? "rbInAll" : "plUntil")}</span>
        </label>)}
      </span>
      {end !== "round" && <StopWhen only={end === "converge" ? undefined : ["target", "hours"]} />}
      {total === null && time && <span className="rb-time">{time}</span>}
      {total !== null && <span className="rb-total" data-runs={total}>{end === "rounds" ? t("rbTotal", { k: fmtInt(def.rounds, lang), n: fmtInt(total, lang) }) : t("rbTotalRuns", { k: fmtInt(Math.ceil(total / Math.max(1, later)), lang), n: fmtInt(total, lang) })}
        {time && `, ${time}`}</span>}
    </div>
  );
}
