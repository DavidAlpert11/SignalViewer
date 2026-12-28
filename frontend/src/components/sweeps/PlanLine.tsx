/* SWP-1: the plan line - one sentence of controls under the answer's title: what a round takes and how it is chosen, whether
   the button runs one round or one after another, and then when to stop. What a chosen way still needs (a condition is
   here; a command, a list by hand) stays above the runs (RunPanel's HowChosen). */
import { fmtInt, useT } from "../../i18n";
import { useApp } from "../../store";
import { editStudy, useStudyPanel } from "../../sweeps/studyStore";
import { pickOf, readiness, setNext, setPick } from "../../sweeps/setup";
import type { RoundPick, RoundTable } from "../../sweeps/studyTypes";
import { Field } from "./Field";
import { FieldHelp } from "./FieldHelp";
import { Example } from "./Example";
import { PoolHow, RoundSize, StopWhen, StrategySelect } from "./NextChoice";

const HOWS: { how: RoundPick["how"] | "grid"; key: "tkGrid" | "tkFirst" | "tkSpread" | "tkWhere" | "tkAll"; tip: "tkGridTip" | "tkFirstTip" | "tkSpreadTip" | "tkWhereTip" | "tkAllTip" }[] = [
  { how: "grid", key: "tkGrid", tip: "tkGridTip" }, { how: "first", key: "tkFirst", tip: "tkFirstTip" }, { how: "spread", key: "tkSpread", tip: "tkSpreadTip" },
  { how: "where", key: "tkWhere", tip: "tkWhereTip" }, { how: "all", key: "tkAll", tip: "tkAllTip" },
];
const setTake = (p: RoundPick | null) => editStudy((x) => setPick(x, p));

/** EV1: what round 1 takes from the envelope - the start grid (as before), or the first n / a spread n / where a
 *  condition holds / all of it. */
function TakeFromEnvelope() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const study = useStudyPanel((s) => s.study)!;
  const pick = pickOf(study);
  const how = pick?.how ?? "grid";
  // the grid says how many it is; it has no number to type
  const grid = how === "grid" ? readiness(study) : null;
  const choose = (h: RoundPick["how"] | "grid") => setTake(h === "grid" ? null : { how: h, n: h === "where" ? null : pick?.n ?? 20, where: pick?.where ?? "" });
  return (
    <span className="tk" data-how={how}>
      <select className="tk-how" value={how} aria-label={t("tkTake")} title={t(HOWS.find((h) => h.how === how)!.tip)} onChange={(e) => choose(e.target.value as RoundPick["how"] | "grid")}>
        {HOWS.map((h) => <option key={h.key} value={h.how}>{t(h.key)}</option>)}</select>
      {how === "where" && <Field num value={pick?.where ?? ""} label={t("tkWhere")} className="tk-where" onDone={(v) => setTake({ ...pick!, where: v.trim() })} />}
      {how === "where" && <Example say="where" field="conditions" />}
      {how === "where" && <FieldHelp field="conditions" />}
      {pick && how !== "all" && <Field num value={pick.n ? String(pick.n) : ""} label={t("tkN")} className="tk-n" ph={how === "where" ? "∞" : undefined}
        onDone={(v) => setTake({ ...pick, n: v.trim() && Number.isFinite(+v) ? Math.max(1, Math.round(+v)) : null })} />}
      {pick && how !== "all" && <span>{t("plCombos")}</span>}
      {!!grid && grid.sets > 0 && grid.runs > 0 && <span className="rn-plan-count" data-sets={grid.sets}>{t("plCount", { n: fmtInt(grid.sets, lang) })}</span>}
      {pick && how !== "all" && how !== "where" && <Example say="howMany" text="20" />}
      {pick && how !== "all" && how !== "where" && <FieldHelp field="round_size" onPut={(v) => setTake({ ...pick, n: Number(v) })} />}
    </span>
  );
}

/** k, one: the round the button runs, and whether it is chosen as round 1 is (from the values typed). */
export default function PlanLine({ k, one, nx }: { k: number; one: boolean; nx: RoundTable | null | undefined }) {
  const t = useT();
  const next = useStudyPanel((x) => x.study?.next) ?? {};
  const run = next.run === "converge" ? "converge" : "round";
  const way = next.strategy ?? "near";
  const typed = nx?.typed;
  // a way with no size of its own (all that are left, a list by hand, what was typed, one combination looked at closer)
  const size = !typed?.on && nx?.around?.mode !== "one" && (way === "near" || way === "genetic" || way === "external" || way === "pool");
  return (
    <div className="rn-plan" data-run={run}>
      {one ? <><span className="rn-plan-head">{t("plRound", { k })}</span><TakeFromEnvelope /></> : <>
        <span className="rn-plan-head">{t("plEach")}</span>
        {size && <span className="rn-plan-part"><RoundSize /> {t("plCombos")},</span>}
        <span className="rn-plan-part">{t("plChosen")} <StrategySelect typed={typed} left={nx?.left} around={nx?.around !== undefined} /></span>
        {way === "pool" && !typed?.on && <PoolHow />}
      </>}
      <span className="rn-plan-part"><span aria-hidden="true">·</span> {t("plRun")}
        <select className="lp-run-mode" value={run} aria-label={t("plRun")} onChange={(e) => editStudy((s) => setNext(s, { run: e.target.value as "round" | "converge" }))}>
          <option value="round">{t(one ? "plThisRound" : "plOneRound")}</option><option value="converge">{t("plUntil")}</option></select></span>
      {run === "converge" && <><span aria-hidden="true">·</span><StopWhen /></>}
    </div>
  );
}
