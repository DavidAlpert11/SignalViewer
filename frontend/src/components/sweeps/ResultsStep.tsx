/* Results (rules T - T3): the answer in the order one concludes - what was checked, the best and what it was judged on, solid
   or not, the one picture with the lines that switch it, the choice and its reason. Everything else is one press away: all the
   combinations under the picture's place, the rest in *More*. The conclusion is the server's (sweeps/conclusion.ts). */
import { useMemo, useState } from "react";
import { fmtInt, useT, type TFn } from "../../i18n";
import { useApp } from "../../store";
import { bestIndex, runLeft, runNear, showInData } from "../../sweeps/best";
import { besideRun, canRun, choose, chosenApart, judgeSaid, said, setSaid, useConclusion, val, type Conclusion, type SetValues, type WhatIf } from "../../sweeps/conclusion";
import { heldOf, partOf } from "../../sweeps/coverage";
import { closerWay, leftWords } from "../../sweeps/around";
import { goFlow } from "../../sweeps/goFlow";
import { askClean } from "../../sweeps/askClean";
import { normCenter, type LookCloser, type RunLeft } from "../../sweeps/model";
import { notify, notifyError } from "../../sweeps/notify";
import type { MoreGroup } from "../../sweeps/more";
import { pictureOf, viewOf } from "../../sweeps/pictureOf";
import { recordRuns } from "../../sweeps/record";
import { useRunsOnScreen } from "../../sweeps/runsOnScreen";
import { labelOf } from "../../sweeps/scales";
import { setScreen, useScreen } from "../../sweeps/screen";
import { showPareto } from "../../sweeps/showPareto";
import { rerunCount } from "../../sweeps/split";
import { useSweeps, type Study } from "../../sweeps/state";
import { canTick, goOnWithout, useStrip } from "../../sweeps/strip";
import { isUnsaved, loopAction, rerunRound, useStudyPanel } from "../../sweeps/studyStore";
import AcrossView from "./AcrossView";
import AnswerFrame from "./AnswerFrame";
import AskLines from "./AskLines";
import { headOf, neverSent } from "./resultsHead";
import SmallTable from "./SmallTable";
import { tablesTable, whoTable } from "../../sweeps/smallTable";
import BossPage from "./BossPage";
import { pageKey } from "../../sweeps/bossParts";
import { CheckedBody, CheckedLine } from "./Checked";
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
  const failed = useStudyPanel((x) => x.loopProgress?.failed_round ?? null);
  const { panel, line, along = "", page } = useScreen(study.tableId);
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
  const checked = { study, c, strip, place: "results" as const };
  if (!a) return <AnswerFrame step="results" above={null} title={study.evalError ? t("rvNoAnswer") : t("rvReading")} lead={study.evalError} />;

  const runs = canRun(study), ticked = rerunCount(study) > 0 && panel === "list" && !whole;
  const head = headOf(t, lang, study, c, strip.s, failed, error);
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
      {runs && lostN > 0 && <button className="btn outline" data-act="run-lost" title={failed?.again ? said(t, failed.again) : undefined} onClick={runAgain}>{lostN === 1 ? t("rvRunMissing1") : t("rvRunMissing", { n: fmtInt(lostN, lang) })}</button>}</>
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

  const why = state === "missing" && lost && !whyOpen && <button className="linklike tp-why" onClick={() => setWhy(true)}>{t("tpWhyBtn")}</button>;
  const splitOn = split && study.view.splitValue !== null && study.view.splitValue !== undefined && <span role="status">{t("rvSplitNow", { c: q.split!, v: val(study.view.splitValue) })} <button className="linklike" onClick={() => st.setView({ splitValue: null })}>{t("rvSplitAll")}</button></span>;
  // at most two lines under the headline; what is worth knowing and decides nothing is at the side
  const now = pageKey(study, c), old = page && c && (page.key !== now.key ? t("rhPageChanged") : page.recorded < now.recorded ? t("rhPageRecorded") : "");
  const [one, two] = head.lines, worth = [...(old ? [t("rhPageOld", { time: page!.time, what: old })] : []), ...head.more, ...(splitOn ? [splitOn] : [])];
  return (
    <AnswerFrame step="results" testId={state === "none_holds" ? "sw-best-none" : c?.best && state !== "missing" ? "sw-best" : undefined} above={<CheckedLine {...checked} />} below={<CheckedBody {...checked} />} mark={head.mark} tone={head.tone} title={head.title}
      lead={why ? <>{one} {why}</> : one} acts={acts} more={more} notes={[chosen ? <Decision key="chosen" t={t} study={study} c={c!} /> : two, state === "missing" && lost && whyOpen && <WhyRuns key="why" rounds={lost.rounds ?? []} onClose={() => setWhy(false)} />]}>
      <div className="rv-body" data-state={state} data-panel={whole ? center : panel} data-busy={busy || study.evaluating ? 1 : 0}>
        {whole ? <section className="rv-whole"><div className="fr-bar"><span className="fr-gap" /><button className="btn ghost sm fr-back" data-act="picture" onClick={() => st.setView({ center: "lines" })}>{t("rvBackToPicture")}</button></div>
          {center === "charts" ? <><LinePer study={study} points /><Desk study={study} /></> : <AcrossView study={study} />}</section>
          : (
            <div className="fr-two">
              {panel === "list" ? <section className="fr-card fr-list"><SetsTable study={study} c={c} ranking title={<h2>{t("rvAllTitle", { n: fmtInt(a.counts.sets, lang) })}</h2>} end={<BackToPicture study={study} />} /></section>
                : panel === "recordings" ? <RecordingsList study={study} /> : panel === "record" ? <RecordSetup study={study} />
                : panel === "why" ? <WhyPanel study={study} /> : panel === "goals" ? <GoalsPanel study={study} /> : panel === "choices" ? <ChoicesPanel study={study} />
                : panel === "split" ? <SplitPanel study={study} /> : panel === "journal" ? <JournalPanel study={study} />
                : state === "by_scenario" ? <ScenarioPicture study={study} onPick={open} chosen={chosen?.now?.set} table={c && tablesTable(t, c, c.by_table?.values.map((v) => partOf(study)?.each.find((x) => JSON.stringify(Object.values(x.at)) === JSON.stringify(Object.values(v)))?.best?.goal))} />
                : <section className="fr-card fr-fig" data-testid="sw-picture" data-line={line}>
                  {shown ? <><div className="fr-figbar"><h2>{shown.title}</h2>{inputs.length > 1 && <label title={t("rvAlongTip")}>{t("rvAlongWhich")}<select data-act="along" value={shown.along} onChange={(e) => setScreen(study.tableId, { along: e.target.value })}>{inputs.map((x) => <option key={x} value={x}>{x}</option>)}</select></label>}</div>{shown.note && <p className="fr-small">{shown.note}</p>}
                    <OnePicture picture={shown.picture} label={shown.title} onPick={open} tip={(i) => tipOf(study, c!, t, i)} />{small && <SmallTable table={small} title={false} />}</>
                    : <p className="empty-note">{c || error ? t(q.goal ? "swNoAxes" : "rhPictureGoal") : t("rvWait")}</p>}
                </section>}
              <aside className="fr-side">
                {state === "by_scenario" ? <MissedCard study={study} whole={(c?.by_table?.rows.length ?? 0) > 1} /> : !c && !error ? null : <PlacesList study={study} c={c} closer={apart ? closerOf(closerWay(c?.next), "★", "linklike") : null} />}
                {a.monteCarlo && <div className="fr-card"><McVerdict study={study} /></div>}
                <AskLines study={study} c={c} asked={asked} setAsked={setAsked} />
                {worth.length > 0 && <div className="fr-card fr-worth" data-testid="sw-worth"><h2>{t("rhWorth")}</h2>{worth.map((x, i) => <p key={i}>{x}</p>)}</div>}
              </aside>
            </div>
          )}
      </div>
      {boss && <BossPage study={study} onClose={() => setBoss(false)} />}
    </AnswerFrame>
  );
}

/** Row E of a decision: why, and - when it is another - what ★ is; amber when what came since is better, or it no longer meets them. */
function Decision({ t, study, c }: { t: TFn; study: Study; c: Conclusion }) {
  const d = c.chosen!, beaten = d.said && d.said.code !== "chosen_stands", apart = chosenApart(c), place = c.places[0], max = study.question.goal?.direction === "max";
  // measured in some scenarios only: compared with the best of the same ones, never with another's
  const at = d.now?.measured?.at, there = partOf(study)?.each.find((x) => at?.length === 1 && Object.entries(x.at).every(([k, v]) => String(at[0][k]) === String(v)))?.best;
  const best = there ? { values: there.params as SetValues, goal: there.goal } : c.best, lower = there && there.goal !== null && d.now?.goal !== null && there.goal !== d.now?.goal;
  const how = there ? "" : place?.stands === "edge" ? t("rhSensitive") : place?.stands === "single" ? t("rhSingle") : "";
  return (
    <span className="rv-chosen" data-testid="sw-chosen"><b>{t("rhWhy")}</b> <span className={d.why ? "rv-why" : "hint"}>{d.why ? `"${d.why}"` : t("rvChosenNoWhy")}</span>{" "}
      <button className="linklike" data-act="edit" onClick={() => setScreen(study.tableId, { choosing: true })}>{t("rvEdit")}</button>{" "}
      <button className="linklike" data-act="unchoose" onClick={() => { void choose(study, null).catch(notifyError); }}>{t("rvTakeBack")}</button>
      {useScreen(study.tableId).choosing && <ChooseOne study={study} c={c} primary={false} bare />}
      {(there ? lower : apart) && best && <span className={`rv-other${beaten ? " rv-beaten" : ""}`} data-testid="sw-best-is" role={beaten ? "status" : undefined} title={[setSaid(best.values), said(t, d.why_not?.said), beaten ? said(t, d.said) : ""].filter(Boolean).join("\n")}>
        {t(max ? "rhStarHigher" : "rhStarLower", { v: `\u2068${val(best.goal)}\u2069` })}{how && `, ${how}`}</span>}
      {beaten && !apart && <span className="rv-beaten" role="status">{said(t, d.said)}</span>}</span>
  );
}

function tipOf(s: Study, c: Conclusion, t: TFn, i: number): string {
  const a = s.answer!, goal = a.sets.find((x) => x.name === "#goal"), j = judgeSaid(t, c);
  return [...a.sets.filter((x) => x.group === "param").map((x) => `${x.name} ${labelOf(x, x.values[i])}`), ...(goal ? [`${s.question.goal?.column ?? ""} ${labelOf(goal, goal.values[i])}${j ? ` (${j})` : ""}`] : [])].join("\n");
}
