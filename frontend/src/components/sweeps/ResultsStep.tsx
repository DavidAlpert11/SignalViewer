/* Results (rules T - T3): the answer in the order one concludes - what was checked, the best and what it was judged on, solid
   or not, the one picture with the lines that switch it, the choice and its reason. Everything else is one press away: all the
   combinations under the picture's place, the rest in *More*. The conclusion is the server's (sweeps/conclusion.ts). */
import { useMemo, useState } from "react";
import { fmtInt, useT, type TFn } from "../../i18n";
import { useApp } from "../../store";
import { bestIndex, runLeft, runNear, showInData } from "../../sweeps/best";
import { besideRun, canRun, choose, chosenApart, judgeSaid, said, setSaid, standsSaid, starUnder, useConclusion, val, type Conclusion, type ConclusionPlace, type SetValues, type WhatIf } from "../../sweeps/conclusion";
import { heldOf, leftOutText, missedText, partOf } from "../../sweeps/coverage";
import { closerWay, leftWords } from "../../sweeps/around";
import { goFlow } from "../../sweeps/goFlow";
import { askClean } from "../../sweeps/askClean";
import { normCenter, type LimitLeft, type LookCloser, type RunLeft } from "../../sweeps/model";
import { notify, notifyError } from "../../sweeps/notify";
import type { MoreGroup } from "../../sweeps/more";
import { pictureOf, viewOf } from "../../sweeps/pictureOf";
import { recordRuns } from "../../sweeps/record";
import { useRunsOnScreen } from "../../sweeps/runsOnScreen";
import { labelOf } from "../../sweeps/scales";
import { setScreen, useScreen } from "../../sweeps/screen";
import { showPareto } from "../../sweeps/showPareto";
import { tableOf } from "../../sweeps/readyTables";
import { rerunCount } from "../../sweeps/split";
import { useSweeps, type Study } from "../../sweeps/state";
import { canTick, goOnWithout, useStrip } from "../../sweeps/strip";
import type { NeverSent } from "../../sweeps/studyTypes";
import { isUnsaved, loopAction, rerunRound, useStudyPanel } from "../../sweeps/studyStore";
import AcrossView from "./AcrossView";
import AnswerFrame, { type Mark } from "./AnswerFrame";
import AskLines from "./AskLines";
import SmallTable from "./SmallTable";
import { tablesTable, whoTable } from "../../sweeps/smallTable";
import BossPage from "./BossPage";
import Checked, { Lacking } from "./Checked";
import ChooseOne from "./ChooseOne";
import { LinePer } from "./DataParts";
import Desk from "./Desk";
import ExportBest from "./ExportBest";
import { BackToPicture, RecordSetup, RecordingsList } from "./Recorded";
import McVerdict from "./McVerdict";
import MissedCard from "./MissedCard";
import OnePicture from "./OnePicture";
import PlacesList from "./PlacesList";
import { ScenarioPicture } from "./ScenarioPicture";
import SetsTable from "./SetsTable";
import { saveStudyDialog } from "./StudyPanel";
import WhyRuns from "./WhyRuns";
import { ChoicesPanel, GoalsPanel, JournalPanel, SplitPanel, WhyPanel } from "./ResultsPanels";

export default function ResultsCenter({ study }: { study: Study }) {
  const t = useT(), lang = useApp((s) => s.lang);
  const st = useSweeps.getState(), a = study.answer, q = study.question;
  useRunsOnScreen(study);                    // the charts of a line per run
  const strip = useStrip(study), { c, busy, error } = useConclusion(study);
  const { panel, line, along = "" } = useScreen(study.tableId);
  // *What if…?*: of this answer only - its combinations are numbers of one answer
  const [what, setWhat] = useState<{ at: unknown; w: WhatIf } | null>(null);
  const asked = what && what.at === a?.sets ? what.w : null, setAsked = (w: WhatIf | null) => setWhat(w && { at: a?.sets, w });
  const [boss, setBoss] = useState(false), [whyOpen, setWhy] = useState(false);
  const center = normCenter(study.view.center), whole = center === "charts" || center === "across";
  const view = viewOf(c, line, asked);
  const shown = useMemo(() => (a && c ? pictureOf(t, study, c, view, false, along) : null), [t, study, a, c, line, asked, along]);   // eslint-disable-line react-hooks/exhaustive-deps
  // the inputs the picture can go along, and - with an assumption's card open - who gives what at each of its values
  const inputs = view.k === "main" && c && (c.picture?.kind ?? "one") === "one" && a ? a.sets.filter((x) => x.group === "param" && !x.constant && x.kind === "num").map((x) => x.name) : [];
  const small = c && view.k === "assume" ? whoTable(t, c, q.goal?.column ?? "", view.a) : null;
  const open = (i: number) => st.setView({ pinned: i });
  const checked = <Checked study={study} c={c} strip={strip} place="results" />;
  if (!a) return <AnswerFrame step="results" above={null} title={study.evalError ? t("rvNoAnswer") : t("rvReading")} lead={study.evalError} />;

  const runs = canRun(study), ticked = rerunCount(study) > 0 && panel === "list" && !whole;
  const head = headOf(t, lang, study, c, strip.s, error);
  const chosen = c?.chosen ?? null, best = c?.best ?? null;
  const bestRow = best ? best.set : bestIndex(study);
  // one black button, by the state (T2.5); rows ticked: it is their line's
  const black = !ticked && !(panel === "recordings" || panel === "record");
  const cls = (on: boolean) => `btn ${on && black ? "primary sw-main-act" : "outline"}`;
  const go = (f: () => Promise<unknown>) => () => { void f().catch(notifyError); };
  const record = (set: SetValues) => go(() => recordRuns(t, study, [set], "worst", () => saveStudyDialog(t)));
  const lost = (strip.s?.warnings.find((w) => w.code === "runs_missing"));
  const lostN = lost ? (lost.sent ?? 0) - (lost.back ?? 0) : 0;
  const runAgain = go(async () => { if (isUnsaved() && !(await saveStudyDialog(t))) return; for (const k of lost?.rounds ?? []) await rerunRound(k); goFlow("next"); });
  const again = go(async () => {
    if ((isUnsaved() || !useStudyPanel.getState().path) && !(await saveStudyDialog(t))) return;
    const clean = await askClean(t, true);
    if (clean === null || !best || !c) return;
    const sets = [best.values as SetValues, ...besideRun(c)];
    await loopAction("next", clean ?? undefined, { manual: { sets } });
    if (!useStudyPanel.getState().error) { notify(t("rvAgainSent", { n: sets.length })); goFlow("next"); }
  });
  const complete = go(async () => {
    if ((isUnsaved() || !useStudyPanel.getState().path) && !(await saveStudyDialog(t))) return;
    const clean = await askClean(t, true);
    if (clean === null) return;
    await loopAction("next", clean ?? undefined, { manual: { complete: true } });
    if (!useStudyPanel.getState().error) goFlow("next");
  });
  const pick = (primary: boolean) => <ChooseOne study={study} c={c} primary={primary && black} line={view.k === "prefer" ? view.p.values as SetValues | null : null} />;
  // W4: around the one the headline is about; nothing would be sent - no button. ★'s own is in ★'s line when they differ
  const apart = chosenApart(c), closerOf = (near: LookCloser | null | undefined, mark: "★" | "✓", cls: string) => (runs && near && !near.error && near.runs > 0
    ? <button className={cls} data-act={mark === "★" && apart ? "closer-best" : "closer"} title={t("rvCloserTip")} onClick={() => runNear(study, mark === "✓" ? apart!.values as SetValues : "best")}>{t("rvCloserN", { n: fmtInt(near.runs, lang), mark })}</button> : null);
  const closer = apart ? closerOf(chosen?.next, "✓", "btn outline") : closerOf(closerWay(c?.next), "★", "btn outline");
  // T2: typed combinations no round was sent for come first - the best may be among them; looking closer waits beside it
  // (the server's order: once the last round looked closer they are the second offer)
  const rest = !chosen && runs ? c?.next.find((x): x is RunLeft => x.how === "left") : undefined, top = !!rest && c!.next[0] === rest;
  const leftBtn = rest && <button className={cls(top)} data-act="left" onClick={() => runLeft()}>{leftWords(t, lang, rest)}</button>, left = top && leftBtn, after = !top && leftBtn;
  const limit = (on: boolean) => <button className={cls(on)} data-act="limit" onClick={() => goFlow("columns")}>{t("rvChangeLimit")}</button>;
  const state = head.state;
  const acts = <>
    {state === "missing" ? <>
      {lost && strip.s && canTick(study, strip.s) && <button className="btn outline tp-go-on" onClick={() => goOnWithout(lost)}>{t("tpGoOn")}</button>}
      {runs && lostN > 0 && <button className="btn outline" data-act="run-lost" onClick={runAgain}>{lostN === 1 ? t("rvRunMissing1") : t("rvRunMissing", { n: fmtInt(lostN, lang) })}</button>}</>
      : state === "unproven" ? <>{runs && (neverSent(study)?.next ?? 0) > 0 && <button className={cls(true)} data-act="complete" onClick={complete}>{t("rvCompleteN", { n: fmtInt(neverSent(study)!.next, lang) })}</button>}{pick(!runs)}</>
      : state === "no_goal" ? <button className={cls(true)} data-act="goal" onClick={() => goFlow("columns")}>{t("sfSetGoal")}</button>
      : state === "none_holds" ? <>{left}{runs && <button className={cls(!left)} data-act="between" onClick={() => runNear(study)}>{t("rvBetween")}</button>}{limit(!runs)}</>
      : chosen ? <>{runs ? <button className={cls(true)} data-act="record" onClick={record(chosen.set as SetValues)}>{t("rvRecordAgain")}</button>
        : <button className={`${cls(true)} tp-boss`} data-act="boss" title={t("tpBossTip")} onClick={() => setBoss(true)}>{t("tpBoss")}</button>}{closer}</>
      : state === "luck" && runs ? <>{left}<button className={cls(!left)} data-act="again" onClick={again}>{t("rvAgainBeside")}</button>{pick(false)}</>
      : state === "ok" || state === "luck" || state === "by_scenario" ? <>{left}{pick(!left)}{closer}{after}</> : null}
    <ExportBest study={study} c={c} onBoss={() => setBoss(true)} />
  </>;

  const fails = q.conditions.length ? a.counts.sets - heldOf(study) : 0;
  const to = (p: typeof panel) => () => { if (whole) st.setView({ center: "lines" }); setScreen(study.tableId, { panel: p }); };
  const split = !!q.split && study.columns.some((x) => x.name === q.split && x.role === "hold");
  const systems = useStudyPanel.getState().study?.tables.length ?? 0, common = useStudyPanel.getState().open && !useStudyPanel.getState().demo;
  const more = (): MoreGroup[] => [
    { items: [
      runs ? { label: t("sfPlanRound", { n: fmtInt((useStudyPanel.getState().study?.history?.length ?? 0) + 1, lang) }), cmd: "sw-plan", run: () => goFlow("next") }
        : null,
      bestRow >= 0 && { label: t("rvShowBest"), run: () => showInData(study, bestRow) },
      bestRow >= 0 && { label: t("rvOpenBest"), run: () => open(bestRow) }] },
    { title: t("rvFurther"), items: [
      fails > 0 && !partOf(study) && { label: t("rvWhyOthers", { n: fmtInt(fails, lang) }), run: to("why") },
      q.goals.length > 1 ? { label: t("rvGoals"), run: to("goals") } : q.objectives.length > 1 && { label: t("rvTradeOff"), run: () => showPareto(study) },
      split ? { label: t("rvSplit", { c: q.split! }), run: to("split") } : null,
      !!q.options && { label: t("rvChoices"), run: to("choices") },
      { label: t("rvCharts"), run: () => st.setView({ center: "charts" }) },
      { label: t("rvDecide"), run: () => st.setView({ center: "across" }) },
      common && systems > 1 && { label: t("rvTogether"), run: () => useSweeps.setState({ part: "together" }) },
      { label: t("rvJournal"), run: to("journal") }] },
  ];

  const leftOut = leftOutText(t, study);
  const why = state === "missing" && lost && (whyOpen ? <WhyRuns rounds={lost.rounds ?? []} onClose={() => setWhy(false)} /> : <button className="linklike tp-why" onClick={() => setWhy(true)}>{t("tpWhyBtn")}</button>);
  return (
    <AnswerFrame step="results" testId={state === "none_holds" ? "sw-best-none" : c?.best && state !== "missing" ? "sw-best" : undefined} above={checked} mark={head.mark} tone={head.tone} title={head.title} lead={head.lead} acts={acts} more={more}
      notes={[why, ...head.notes, apart && <span key="best" data-testid="sw-best-is"><span className="fr-star ok">★</span>{t("rvBestIs", { set: setSaid(best!.values), v: val(best!.goal) })} {!!chosen?.why_not?.reasons?.length && t("rvNotTaken", { list: chosen.why_not.reasons.map((x) => said(t, x).replace(/\.$/, "")).join("; ") })} {closerOf(closerWay(c?.next), "★", "linklike")}</span>, state !== "missing" && state !== "unproven" && <Lacking key="lack" study={study} />, ...leftOut.map((x) => <span key={x} className="sw-left-out">{x}</span>),
        split && study.view.splitValue !== null && study.view.splitValue !== undefined && <span key="split" role="status">{t("rvSplitNow", { c: q.split!, v: val(study.view.splitValue) })} <button className="linklike" onClick={() => st.setView({ splitValue: null })}>{t("rvSplitAll")}</button></span>,
        chosen && <Decision key="chosen" t={t} study={study} c={c!} />]}>
      <div className="rv-body" data-state={state} data-panel={whole ? center : panel} data-busy={busy || study.evaluating ? 1 : 0}>
        {whole ? <section className="rv-whole"><div className="fr-bar"><span className="fr-gap" /><button className="btn ghost sm fr-back" data-act="picture" onClick={() => st.setView({ center: "lines" })}>{t("rvBackToPicture")}</button></div>
          {center === "charts" ? <><LinePer study={study} points /><Desk study={study} /></> : <AcrossView study={study} />}</section>
          : (
            <div className="fr-two">
              {panel === "list" ? <section className="fr-card fr-list"><SetsTable study={study} c={c} ranking title={<h2>{t("rvAllTitle", { n: fmtInt(a.counts.sets, lang) })}</h2>} end={<BackToPicture study={study} />} /></section>
                : panel === "recordings" ? <RecordingsList study={study} /> : panel === "record" ? <RecordSetup study={study} />
                : panel === "why" ? <WhyPanel study={study} /> : panel === "goals" ? <GoalsPanel study={study} /> : panel === "choices" ? <ChoicesPanel study={study} />
                : panel === "split" ? <SplitPanel study={study} /> : panel === "journal" ? <JournalPanel study={study} />
                : state === "by_scenario" ? <ScenarioPicture study={study} onPick={open} chosen={chosen?.now?.set} table={c && tablesTable(t, c)} />
                : <section className="fr-card fr-fig" data-testid="sw-picture" data-line={line}>
                  {shown ? <><div className="fr-figbar"><h2>{shown.title}</h2>{inputs.length > 1 && <label title={t("rvAlongTip")}>{t("rvAlongWhich")}<select data-act="along" value={shown.along} onChange={(e) => setScreen(study.tableId, { along: e.target.value })}>{inputs.map((x) => <option key={x} value={x}>{x}</option>)}</select></label>}</div>{shown.note && <p className="fr-small">{shown.note}</p>}
                    <OnePicture picture={shown.picture} label={shown.title} onPick={open} tip={(i) => tipOf(study, c!, t, i)} />{small && <SmallTable table={small} title={false} />}</>
                    : <p className="empty-note">{c || error ? t(q.goal ? "swNoAxes" : "sfNoOptimize") : t("rvWait")}</p>}
                </section>}
              <aside className="fr-side">
                {state === "by_scenario" ? <MissedCard study={study} whole={!!c?.by_table} /> : !c && !error ? null : <PlacesList study={study} c={c} />}
                {a.monteCarlo && <div className="fr-card"><McVerdict study={study} /></div>}
                <AskLines study={study} c={c} asked={asked} setAsked={setAsked} />
              </aside>
            </div>
          )}
      </div>
      {boss && <BossPage study={study} onClose={() => setBoss(false)} />}
    </AnswerFrame>
  );
}

type State = Conclusion["state"] | "wait" | "unproven";
const neverSent = (s: Study) => s.answer?.warnings?.find((w): w is typeof w & NeverSent => w.code === "never_sent" && !(w as { star?: boolean }).star);
interface Head { state: State; mark: Mark; tone?: "warn"; title: React.ReactNode; lead?: React.ReactNode; notes: React.ReactNode[] }

/** The answer and its reason, by the conclusion's state. While the conclusion is on its way: the best by the ranking. */
function headOf(t: TFn, lang: "en" | "he", s: Study, c: Conclusion | null, strip: ReturnType<typeof useStrip>["s"], error: string): Head {
  const a = s.answer!, q = s.question, n = (v: number) => fmtInt(v, lang);
  const set = (v: Record<string, unknown>, at?: number) => <><bdi>{setSaid(v)}</bdi>{at !== undefined && tableOf(s, at) && <span className="fr-from"> <bdi>{tableOf(s, at)}</bdi></span>}</>;
  // chosen where nothing ran in every scenario: the chosen one, and where it was measured (R1)
  if (partOf(s) && c?.chosen?.now) return chosenHead(t, c, s, set, c.chosen.now);
  if (partOf(s)) {
    const m = partOf(s)!, h = m.holds.join(" + ");
    return { state: "by_scenario", mark: null, title: t(m.each.reduce((k, x) => k + x.sets, 0) === m.sets ? "rvByScenario" : "rvByScenarioSome", { h }), lead: t("rvByScenarioLead", { h }), notes: [<span key="t" className="sw-missed-line">{missedText(t, s, true)}</span>, ...(c?.facts ?? []).filter((x) => x.code.startsWith("unequal")).map((x) => said(t, x))] };
  }
  if (!q.goal) return { state: "no_goal", mark: null, title: q.conditions.length ? t("rvNoGoalHold", { n: n(a.counts.holding), of: n(a.counts.sets) }) : t("sfNoGoalYet"), lead: q.conditions.length ? t("rvNoGoalLead") : undefined, notes: [] };
  if (!c) {
    const i = bestIndex(s);
    return { state: "wait", mark: i < 0 ? null : "wait", title: i < 0 ? t("rvWait") : set(Object.fromEntries(a.sets.filter((x) => x.group === "param").map((x) => [x.name, labelOf(x, x.values[i])]))), lead: error || "\u00a0", notes: ["\u00a0"] };
  }
  const place = c.places[0], notes = c.said.map((x) => said(t, x)), never = neverSent(s);
  // V4: a scenario value nobody sent to a combination that may be better - no star, and what completes it
  if (never && c.state !== "none_holds") {
    const at = setSaid(Object.fromEntries(Object.entries(never.values).map(([k, v]) => [k, v.map(val).join(", ")]))), v = { completed: n(never.completed), of: n(never.of), values: at };
    if (!never.completed || !c.best) return { state: "unproven", mark: null, tone: "warn", title: t("rvNeverNone", v), notes };
    return { state: "unproven", mark: "circle", title: set(c.best.values, c.best.set), lead: said(t, c.best.judged), notes: [t(never.proves ? "rvNeverBest" : "rvNeverSome", v), ...notes] };
  }
  if (c.state === "missing") {
    const w = strip?.warnings.find((x) => x.code === "runs_missing"), on = strip?.computed_on, sent = on?.sent ?? w?.sent ?? 0, lost = w ? (w.sent ?? 0) - (w.back ?? 0) : sent - (on?.back ?? sent);
    return { state: "missing", mark: "open", tone: "warn", title: lost === 1 ? t("rvMissing1", { of: n(sent) }) : lost > 0 ? t("rvMissing", { n: n(lost), of: n(sent) }) : t("rvMissingAny"),
      lead: c.best ? t("rvMissingBest", { v: val(c.best.goal), set: setSaid(c.best.values) }) : t("rvMissingNoBest"), notes };
  }
  if (c.state === "none_holds") return { state: "none_holds", mark: null, title: t(q.conditions.length === 1 ? "rvNone1" : "rvNone"), lead: c.closest ? said(t, c.closest.said) : undefined, notes };
  if (!c.best || !place) return { state: c.state, mark: null, title: t("rvMissingAny"), notes };
  const judged = said(t, c.best.judged);
  if (c.state === "luck") return { state: "luck", mark: "luck", title: set(c.best.values, c.best.set), lead: judged, notes };
  // T3.11: the heading is the chosen one, once it is
  const d = c.chosen;
  if (d?.now && d.now.set !== c.best.set) return chosenHead(t, c, s, set, d.now);
  if (c.lead && !d) {
    // O9: the lowest is not solid and another place is - both in the headline, with what the solid one costs
    const { best: b, solid, cost } = c.lead, g = `\u2068${q.goal.column === "#score" ? t("cc_score") : q.goal.column}\u2069`, max = q.goal.direction === "max";
    const row = (m: string, p: ConclusionPlace, more: string) => <span key={m} className="rv-both" data-place={p.n}><span className={`fr-star${m === "★" ? " ok" : ""}`}>{m}</span><b><bdi>{setSaid(p.values)}</bdi></b> {[`${g} ${val(p.goal)}`, standsSaid(t, p), more].filter(Boolean).join(" · ")}</span>;
    return { state: c.state, mark: null, title: t(max ? "rvLeadMax" : "rvLead", { v: val(b.goal), solid: val(solid.goal), cost: val(cost) }),
      notes: [row("★", b, ""), row(String(solid.n), solid, t("rvLeadCosts", { cost: val(cost) })), judged, starUnder(t, c), ...near(t, b), ...notes] };
  }
  return { state: c.state, mark: "ok", title: set(c.best.values, c.best.set), lead: judged,
    notes: [[said(t, place.said), starUnder(t, c)].filter(Boolean).join(" "), ...near(t, place), ...notes] };
}

/** W1 - 2: the headline is the chosen one's with its own facts; the star has a line of its own under it. */
function chosenHead(t: TFn, c: Conclusion, s: Study, set: (v: Record<string, unknown>, at?: number) => React.ReactNode, now: NonNullable<NonNullable<Conclusion["chosen"]>["now"]>): Head {
  const breaks = c.chosen!.changes?.state === "breaks" ? c.chosen!.changes.said.map((x) => said(t, x)) : [];
  return { state: partOf(s) ? "by_scenario" : c.state, mark: "check", title: set(c.chosen!.set, now.set), lead: now.measured?.said ? <>{t("rvIsNow", { c: `\u2068${goalWord(t, s)}\u2069`, v: val(now.goal) })} {said(t, now.measured.said)}</> : now.judged ? said(t, now.judged) : undefined,
    notes: [[said(t, now.said), ...breaks].filter(Boolean).join(" "), ...near(t, now)] };
}
const goalWord = (t: TFn, s: Study): string => (s.question.goal?.column === "#score" ? t("cc_score") : s.question.goal?.column ?? "");
/** A limit that is almost touched: said of the one the headline is about. */
const near = (t: TFn, p: { limits?: LimitLeft[] }): string[] => (p.limits ?? []).filter((x) => x.near && x.said).map((x) => said(t, x.said));

/** The decision under the answer, and what it is worth now. */
function Decision({ t, study, c }: { t: TFn; study: Study; c: Conclusion }) {
  const d = c.chosen!, beaten = d.said && d.said.code !== "chosen_stands";
  return (
    <span className="rv-chosen" data-testid="sw-chosen"><b>✓ {t("rvChosen")}</b> <span className={d.why ? "rv-why" : "hint"}>{d.why || t("rvChosenNoWhy")}</span>{" "}
      <button className="linklike" data-act="edit" onClick={() => setScreen(study.tableId, { choosing: true })}>{t("rvEdit")}</button>{" "}
      <button className="linklike" data-act="unchoose" onClick={() => { void choose(study, null).catch(notifyError); }}>{t("rvTakeBack")}</button>
      {useScreen(study.tableId).choosing && <ChooseOne study={study} c={c} primary={false} bare />}
      {beaten && <span className="rv-beaten" role="status">{said(t, d.said)}</span>}</span>
  );
}

function tipOf(s: Study, c: Conclusion, t: TFn, i: number): string {
  const a = s.answer!, goal = a.sets.find((x) => x.name === "#goal"), j = judgeSaid(t, c);
  return [...a.sets.filter((x) => x.group === "param").map((x) => `${x.name} ${labelOf(x, x.values[i])}`), ...(goal ? [`${s.question.goal?.column ?? ""} ${labelOf(goal, goal.values[i])}${j ? ` (${j})` : ""}`] : [])].join("\n");
}
