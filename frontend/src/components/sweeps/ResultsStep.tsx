/* Results (rules T - T3): the answer in the order one concludes - what was checked, the best and what it was judged on, solid
   or not, the one picture with the lines that switch it, the choice and its reason. Everything else is one press away: all the
   combinations under the picture's place, the rest in *More*. The conclusion is the server's (sweeps/conclusion.ts). */
import { useMemo, useState } from "react";
import { fmtInt, useT, type TFn } from "../../i18n";
import { useApp } from "../../store";
import { bestIndex, runLeft, runNear, showInData } from "../../sweeps/best";
import { fileOf, besideRun, canRun, choose, chosenApart, judgeSaid, said, setSaid, useConclusion, val, type Conclusion, type ConclusionPlace, type SetValues, type WhatIf } from "../../sweeps/conclusion";
import { TOLD } from "../../sweeps/coverage";
import { closerWay, leftWords } from "../../sweeps/around";
import { lacking, missingWords, runMissing } from "../../sweeps/missing";
import { goFlow } from "../../sweeps/goFlow";
import { openPart } from "../../sweeps/columnsPage";
import { askClean } from "../../sweeps/askClean";
import { normCenter, type LookCloser, type RunLeft } from "../../sweeps/model";
import { notify, notifyError } from "../../sweeps/notify";
import type { MoreGroup } from "../../sweeps/more";
import { pictureOf, viewOf } from "../../sweeps/pictureOf";
import { setBetween, shutIn } from "../../sweeps/between";
import { foretoldSaid, hardlySaid, jumpsSaid, widened, withinSaid } from "../../sweeps/knownSaid";
import { useKnows } from "../../sweeps/knows";
import { recordHow, recordingsOf, recordRuns } from "../../sweeps/record";
import { useNextTable } from "../../sweeps/roundTable";
import { nextSaid } from "../../sweeps/nextSaid";
import { useRunsOnScreen } from "../../sweeps/runsOnScreen";
import { cellOf, labelOf } from "../../sweeps/scales";
import { SOURCE, tableOf } from "../../sweeps/readyTables";
import { setScreen, useScreen } from "../../sweeps/screen";
import { resultsTools } from "../../sweeps/resultsMore";
import { betterSaid, betterThanMine, keepMine, stoppedSaid, takeBetter } from "../../sweeps/stoppedSaid";
import { rerunCount } from "../../sweeps/split";
import { useSweeps, type Study } from "../../sweeps/state";
import { chipName } from "../../sweeps/stripText";
import { canTick, countThese, goOnWithout, uncountedOf, useStrip } from "../../sweeps/strip";
import type { NeverSent } from "../../sweeps/studyTypes";
import { chooseUnmatched, editStudy, isUnsaved, loopAction, runLost, useStudyPanel } from "../../sweeps/studyStore";
import AcrossView from "./AcrossView";
import AnswerFrame from "./AnswerFrame";
import AskLines from "./AskLines";
import { headOf } from "./resultsHead";
import SmallTable from "./SmallTable";
import { tablesTable, whoTable } from "../../sweeps/smallTable";
import { ReadAsLine, ReadAsks } from "./FileRead";
import BossPage from "./BossPage";
import { pageKey } from "../../sweeps/bossPage";
import { CheckedBody, CheckedLine } from "./Checked";
import ChooseOne from "./ChooseOne";
import { LinePer } from "./DataParts";
import Desk from "./Desk";
import ExportBest from "./ExportBest";
import { copyCommand } from "../../sweeps/bestAsk";
import { BackToPicture, RecordSetup, RecordingsList } from "./Recorded";
import McVerdict from "./McVerdict";
import MissedCard from "./MissedCard";
import OnePicture from "./OnePicture";
import PlacesList from "./PlacesList";
import { ScenarioPicture } from "./ScenarioPicture";
import SetsTable from "./SetsTable";
import { saveStudyDialog } from "./StudyPanel";
import WhatMatters from "./WhatMatters";
import WhyDifferent, { WhyKept } from "./WhyDifferent";
import WhyRuns from "./WhyRuns";
import { ChoicesPanel, GoalsPanel, JournalPanel, SplitPanel, WhyPanel } from "./ResultsPanels";

export default function ResultsCenter({ study }: { study: Study }) {
  const t = useT(), lang = useApp((s) => s.lang);
  const st = useSweeps.getState(), a = study.answer, q = study.question;
  useRunsOnScreen(study);                    // the charts of a line per run
  const strip = useStrip(study), { c, busy, error } = useConclusion(study);
  const failed = useStudyPanel((x) => (fileOf(study) ? x.loopProgress?.failed_round ?? null : null));
  const loop = useStudyPanel((x) => (fileOf(study) ? x.loopProgress : null));
  const file = useStudyPanel((x) => (fileOf(study) ? x.study : null));
  const nextTable = useNextTable(0), knows = useKnows(canRun(study), a?.sets);
  const { panel, line, along = "", page, choosing } = useScreen(study.tableId);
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
  // the row over a whole screen of charts - also while the answer is on its way: a table that joined took the way back and the point's choice off the screen
  const wholeBar = <><div className="fr-bar"><span className="fr-gap" /><button className="btn ghost sm fr-back" data-act="picture" onClick={() => st.setView({ center: "lines" })}>{t("rvBackToPicture")}</button></div>
    {center === "charts" && <LinePer study={study} points />}</>;
  if (!a) return <AnswerFrame step="results" above={null} title={study.evalError ? t("rvNoAnswer") : t("rvReading")} lead={study.evalError}>
    {whole && <div className="rv-body" data-state="reading" data-panel="reading" data-busy={study.evalError ? 0 : 1}><section className="rv-whole">{wholeBar}</section></div>}</AnswerFrame>;

  const runs = canRun(study), ticked = rerunCount(study) > 0 && panel === "list" && !whole;
  /** A round of these combinations, sent: saved first, the folder emptied if the study asks, and Run opens. */
  const send = (sets: SetValues[], done: string) => () => { void (async () => {
    if ((isUnsaved() || !useStudyPanel.getState().path) && !(await saveStudyDialog(t))) return;
    const clean = await askClean(t, true);
    if (clean === null) return;
    await loopAction("next", clean ?? undefined, { manual: { sets } });
    if (!useStudyPanel.getState().error) { notify(t(done === "nb" ? "rvNbSent" : done === "check" ? "kwSent" : "rvAgainSent", { n: sets.length })); goFlow("next"); }
  })().catch(notifyError); };
  // the neighbours of the one the headline is about that nobody ran: the sentence says how many, this runs them
  const about = c?.chosen && c.head?.mark === "chosen" ? (c.chosen.now as unknown as ConclusionPlace | null) : c?.places[0];
  const unrun = runs && about && about.unrun_runs > 0 && (c?.head?.state === "ok" || c?.head?.state === "luck") ? about : null;
  const head = headOf(t, study, c, error, unrun && <> <button className="linklike rv-run-near" data-act="run-near" onClick={send(unrun.unrun as SetValues[], "nb")}>{unrun.unrun_runs === 1 ? t("rvRunNear1") : t("rvRunNear", { n: fmtInt(unrun.unrun_runs, lang) })}</button></>);
  const chosen = c?.chosen ?? null, best = c?.best ?? null;
  const bestRow = best ? best.set : bestIndex(study);
  // one black button, by the state (T2.5); rows ticked: it is their line's
  const black = !ticked && !(panel === "recordings" || panel === "record" || panel === "differ");
  const cls = (on: boolean) => `btn ${on && black ? "primary sw-main-act" : "outline"}`;
  const go = (f: () => Promise<unknown>) => () => { void f().catch(notifyError); };
  const record = (set: SetValues) => go(() => recordRuns(t, study, [set], "worst", () => saveStudyDialog(t)));
  const lost = c?.counted ? c.counted.missing ?? undefined : strip.s?.warnings.find((w) => w.code === "runs_missing");
  const lostN = lost ? (lost.sent ?? 0) - (lost.back ?? 0) : 0;
  // (as many as are sent: each combination once, whatever rounds it failed in)
  const sendN = lost?.again ?? lostN;
  const runAgain = go(async () => { if (isUnsaved() && !(await saveStudyDialog(t))) return; await runLost(lost?.rounds ?? [], study.studyTable); goFlow("next"); });
  const again = () => { if (best && c) send([best.values as SetValues, ...besideRun(c)], "again")(); };
  const complete = go(async () => {
    if ((isUnsaved() || !useStudyPanel.getState().path) && !(await saveStudyDialog(t))) return;
    const clean = await askClean(t, true);
    if (clean === null) return;
    await loopAction("next", clean ?? undefined, { manual: { complete: true } });
    if (!useStudyPanel.getState().error) goFlow("next");
  });
  const pick = () => <ChooseOne study={study} c={c} primary={main === "choose" && black} line={view.k === "prefer" ? view.p.values as SetValues | null : null} />;
  // W4: around the one the headline is about; nothing would be sent - no button. ★'s own is in ★'s line when they differ
  const apart = chosenApart(c), closerOf = (near: LookCloser | null | undefined, mark: "★" | "✓", cls: string) => (runs && near && !near.error && near.runs > 0
    ? <button className={cls} data-act={mark === "★" && apart ? "closer-best" : "closer"} title={t("rvCloserTip")} onClick={() => runNear(study, mark === "✓" ? apart!.values as SetValues : "best")}>{t("rvCloserN", { n: fmtInt(near.runs, lang), mark })}</button> : null);
  const closer = apart ? closerOf(chosen?.next, "✓", "btn outline") : closerOf(closerWay(c?.next), "★", "btn outline");
  // T2: typed combinations no round was sent for; which of the buttons is the black one is the server's (head.main)
  const rest = !chosen && runs ? c?.next.find((x): x is RunLeft => x.how === "left") : undefined, state = head.state, decided = chosen && c?.head?.mark === "chosen";
  // RES-1 A3: the next step is one - the round Run shows, with its number; after a decision, the page to send
  const step = runs && !chosen && !loop?.converged && !nextTable.busy && (state === "ok" || state === "none_holds" || state === "luck") ? nextSaid(t, lang, file, nextTable.t, loop?.reach) : "";
  const main = decided && chosen?.now ? "boss" : step ? "next" : head.main;
  const recorded = !!recordHow(file) || recordingsOf(file).length > 0;
  const act = (name: NonNullable<typeof main>, on: () => unknown, text: string, more: { className?: string; title?: string; id?: string } = {}) =>
    <button key={name} className={`${cls(main === name)} ${more.className ?? ""}`} data-act={more.id ?? name} title={more.title} onClick={() => { void on(); }}>{text}</button>;
  const leftBtn = rest && act("left", () => runLeft(), leftWords(t, lang, rest));
  const never = a.warnings?.find((w): w is typeof w & NeverSent => w.code === "never_sent"), nomatch = strip.s?.warnings.find((w) => w.code === "round_not_matched")?.round ?? lost?.rounds?.[0];
  const matched = (how: "by_number" | "left_out") => go(async () => { if (isUnsaved() && !(await saveStudyDialog(t))) return; if (nomatch) await chooseUnmatched(nomatch, how); });
  const goOn = lost && !!strip.s?.computed_on.back && strip.s && canTick(study, strip.s) && act("go_on", () => goOnWithout(lost), t("tpGoOn"), { className: "tp-go-on" });
  const lostBtn = runs && sendN > 0 && act("run_again", runAgain, sendN === 1 ? t("rvRunMissing1") : t("rvRunMissing", { n: fmtInt(sendN, lang) }), { id: "run-lost", title: failed?.again ? said(t, failed.again) : undefined });
  // the scenarios that are missing: those that decide the best first; a table alone gets the list of its runs
  const completes = runs && (never?.next ?? 0) > 0 ? act("complete", complete, t("rvCompleteN", { n: fmtInt(never!.next, lang) }))
    : lacking(a.counts) > 0 && act("complete", () => { void runMissing(study, t, () => saveStudyDialog(t)); }, missingWords(t), { title: t("scRunMissingHint") });
  const values = act("scenarios", () => { goFlow("columns"); openPart("scenarios"); }, t("rhScenarios"));
  const limit = act("limit", () => goFlow("columns"), t("rvChangeLimit"));
  const gone = chosen && !chosen.now ? uncountedOf(strip.s, chosen.out) : [];
  const uncounted = gone.length > 0 ? { name: gone.map((x) => chipName(t, x)).join(", "), count: () => { if (strip.s) countThese(strip.s, (x) => x.counted || gone.includes(x)); } } : undefined;
  const acts = <>
    {step && act("next", () => goFlow("next"), step, { title: t("lpNextTip") })}
    {state === "missing" ? <>{goOn}{lostBtn}</>
      : state === "unmatched" ? <>{act("match", matched("by_number"), t("rxByNumber"), { title: t("rxByNumberTip") })}<button className="btn outline" data-act="leave-out" title={t("rxLeaveOutTip")} onClick={matched("left_out")}>{t("rxLeaveOut")}</button></>
      : state === "incomplete" ? <>{lostBtn}{completes}{values}</>
      : state === "never_sent" ? <>{completes}{main === "scenarios" && values}{!!best && pick()}</>
      : state === "so_far" ? act("wait", () => goFlow("next"), t("rhSeeRun"))
      : state === "nothing" ? (main === "start" ? act("start", () => goFlow("next"), t("sfPlanRound", { n: fmtInt((useStudyPanel.getState().study?.history?.length ?? 0) + 1, lang) })) : act("goal", () => goFlow("columns"), t("sfSetGoal")))
      : state === "no_goal" ? act("goal", () => goFlow("columns"), t("sfSetGoal"))
      : state === "none_holds" ? <>{leftBtn}{runs && !step && act("between", () => runNear(study), t("rvBetween"))}{limit}</>
      : decided && !chosen.now ? <>{uncounted && act("tick", uncounted.count, t("rhCountIt", { name: uncounted.name }))}{act("choose", () => setScreen(study.tableId, { choosing: true }), t("rvChoose"), { id: "choose-again" })}</>
      : decided ? <>{act("boss", () => setBoss(true), t("tpBoss"), { className: "tp-boss", title: t("tpBossTip") })}
        {!!study.studyTable && <button className="btn outline" data-act="copy-command" onClick={() => { void copyCommand(t, study, chosen.set).catch(notifyError); }}>{t("rvCopyCommand")}</button>}
        {runs && recorded && act("record", record(chosen.set as SetValues), t("rvRecordAgain"))}{closer}</>
      : state === "luck" && runs ? <>{leftBtn}{act("again", again, t("rvAgainBeside"))}{pick()}</>
      : state === "wait" ? null : <>{leftBtn}{pick()}{closer}</>}
    {/* asked for by its own button (*Choose this* of a ticked or an open one) where nothing is offered to choose from: a person may choose one that fails, with a reason */}
    {choosing && !decided && ["missing", "unmatched", "incomplete", "so_far", "no_goal", "none_holds", ...(best ? [] : ["never_sent"])].includes(state) && <ChooseOne study={study} c={c} primary={false} bare />}
    <ExportBest study={study} c={c} onBoss={() => setBoss(true)} />
  </>;

  // ★ only while the headline has one: with runs missing it is the best so far
  const star = ["missing", "unmatched", "incomplete", "never_sent", "so_far"].includes(state ?? "") ? t("rvTheSoFar") : "★";
  const split = !!q.split && study.columns.some((x) => x.name === q.split && x.role === "hold"), further = () => resultsTools(t, study);
  const more = (): MoreGroup[] => { const { front } = further(); const of = (...ids: string[]) => front.filter((x) => ids.includes(x.id)).map((x) => x.item); return [
    { items: [...of("choices", "why"), bestRow >= 0 && { label: t("rvOpenBest", { b: star }), run: () => open(bestRow) }, ...of("goals")] },
    { title: t("rvFurther"), items: [...front.filter((x) => !x.first).map((x) => x.item),
      bestRow >= 0 && { label: t("rvShowBest", { b: star }), run: () => showInData(study, bestRow) },
      // (the first recording is set up here; once it is, its button stands beside the summary)
      decided && runs && !recorded && { label: t("rvRecordAgain"), run: record(chosen.set as SetValues) },
      runs && { label: t("sfPlanRound", { n: fmtInt((useStudyPanel.getState().study?.history?.length ?? 0) + 1, lang) }), cmd: "sw-plan", run: () => goFlow("next") }] },
  ]; };

  const lacks = state === "missing" || state === "incomplete";
  const why = lacks && lost && !whyOpen && <button className="linklike tp-why" onClick={() => setWhy(true)}>{t("tpWhyBtn")}</button>;
  const splitOn = split && study.view.splitValue !== null && study.view.splitValue !== undefined && <span role="status">{t("rvSplitNow", { c: q.split!, v: val(study.view.splitValue) })} <button className="linklike" onClick={() => st.setView({ splitValue: null })}>{t("rvSplitAll")}</button></span>;
  // at most two lines under the headline; what is worth knowing and decides nothing is at the side
  const now = pageKey(study, c), old = page && c && (page.key !== now.key ? t("rhPageChanged") : page.recorded < now.recorded ? t("rhPageRecorded") : "");
  const ended = stoppedSaid(t, loop, lang), mine = betterSaid(t, lang, c), better = betterThanMine(c);
  // a list shuts the search in: said once the rounds went on, or ended
  const only = runs && (ended || (file?.history?.length ?? 0) > 1) ? shutIn(file) : [];
  const outside = runs ? withinSaid(t, lang, loop) : "", jumps = runs ? jumpsSaid(t, loop) : "", hardly = step && !ended ? hardlySaid(t, lang, loop) : "";
  const widen = () => {
    const next = file && loop?.best ? widened(file, loop.best.values) : null;
    if (!next) { goFlow("columns"); return; }
    editStudy(() => next); notify(t("lpWidened"));
  };
  const banner = (ended || mine || only.length > 0 || outside || jumps || hardly) && <div className="rv-ended" role="status" data-testid="sw-ended">
    {ended && <span className="rv-ended-why">{ended}</span>}
    {mine && <span className="rv-ended-better">{mine}{", "}{t("lpBetterAt")} <bdi className="rv-ended-set">{setSaid(better!.values)}</bdi>{" "}
      <button className="btn outline sm" data-act="take-better" onClick={() => { void takeBetter(study, c!).catch(notifyError); }}>{t("lpTakeIt")}</button>{" "}
      <button className="btn outline sm" data-act="keep-mine" onClick={() => keepMine(study, c!)}>{t("lpKeepMine")}</button></span>}
    {hardly && <span data-hardly="1">{t("lpHardly", { said: hardly })}</span>}
    {outside && <span data-outside="1">{outside}{" "}<button className="btn outline sm" data-act="widen" onClick={widen}>{t("lpWiden")}</button></span>}
    {jumps && <span data-jumps="1">{jumps}{" "}{best && <button className="btn outline sm" data-act="run-best" onClick={send([best.values as SetValues], "again")}>{t("lpRunBest")}</button>}{" "}
      <button className="btn outline sm" data-act="use-mc" onClick={() => { goFlow("columns"); openPart("mc"); }}>{t("lpUseMc")}</button></span>}
    {only.map((x) => <span key={x.name} className="rv-ended-only" data-only={x.name}>{x.values.length > 6 ? t("lpOnlyMany", { name: x.name, n: x.values.length })
      : t("lpOnly", { name: x.name, list: x.values.map((v) => val(v)).reduce((a, b, i, all) => (i === 0 ? b : i === all.length - 1 ? t("lpAnd", { a, b }) : `${a}, ${b}`), "") })}{" "}
      <button className="btn outline sm" data-act="search-between" onClick={() => { setBetween(x.name, true); notify(t("lpBetweenOn", { name: x.name })); }}>{t("lpSearchBetween")}</button></span>)}
  </div>;
  const known = runs ? [foretoldSaid(t, loop, q.goal?.column ?? "")].filter(Boolean) : [];
  const [one, two] = head.lines, worth = [...known, ...(old ? [t("rhPageOld", { time: page!.time, what: old })] : []), ...head.more, ...(splitOn ? [splitOn] : [])];
  return (
    <AnswerFrame step="results" testId={state === "none_holds" ? "sw-best-none" : c?.best && !lacks ? "sw-best" : undefined} above={<CheckedLine {...checked} />} banner={banner} below={<CheckedBody {...checked} notes={head.notes} told={TOLD[head.state]} />} mark={head.mark} tone={head.tone} title={head.title}
      lead={why ? <>{one} {why}</> : one} acts={acts} more={more} tools={() => further().all.map((x) => x.item)} notes={[decided ? <Decision key="chosen" t={t} study={study} c={c!} beside={mine ? undefined : two} uncounted={uncounted} /> : two, lacks && lost && whyOpen && <WhyRuns table={study.studyTable} key="why" rounds={lost.rounds ?? []} onClose={() => setWhy(false)} />]}>
      <ReadAsks study={study} />
      <div className="rv-body" data-state={state} data-panel={whole ? center : panel} data-busy={busy || study.evaluating ? 1 : 0}>
        {whole ? <section className="rv-whole">{wholeBar}{center === "charts" ? <Desk study={study} /> : <AcrossView study={study} />}</section>
          : (
            <div className="fr-two">
              {panel === "list" ? <section className="fr-card fr-list"><SetsTable study={study} c={c} ranking title={<h2>{t("rvAllTitle", { n: fmtInt(a.counts.sets, lang) })}</h2>} end={<BackToPicture study={study} />} /></section>
                : panel === "recordings" ? <RecordingsList study={study} /> : panel === "record" ? <RecordSetup study={study} />
                : panel === "differ" ? <WhyDifferent study={study} />
                : panel === "why" ? <WhyPanel study={study} /> : panel === "goals" ? <GoalsPanel study={study} /> : panel === "choices" ? <ChoicesPanel study={study} />
                : panel === "split" ? <SplitPanel study={study} /> : panel === "journal" ? <JournalPanel study={study} />
                : state === "by_scenario" ? <ScenarioPicture study={study} onPick={open} chosen={chosen?.now?.set} title={c?.head ? c.head.picture_title : undefined} table={c && tablesTable(t, c)} />
                : <section className="fr-card fr-fig" data-testid="sw-picture" data-line={line}>
                  {shown ? <><div className="fr-figbar"><h2>{shown.title}</h2>{inputs.length > 1 && <label title={t("rvAlongTip")}>{t("rvAlongWhich")}<select data-act="along" value={shown.along} onChange={(e) => setScreen(study.tableId, { along: e.target.value })}>{inputs.map((x) => <option key={x} value={x}>{x}</option>)}</select></label>}</div>{shown.note && <p className="fr-small">{shown.note}</p>}
                    <OnePicture waiting={state === "so_far"} picture={shown.picture} label={shown.title} onPick={open} tip={(i) => tipOf(study, c!, t, i)} />{small && <SmallTable table={small} title={false} />}</>
                    : <p className="empty-note">{c || error ? t(q.goal ? "swNoAxes" : "rhPictureGoal") : t("rvWait")}</p>}
                </section>}
              <aside className="fr-side">
                {state === "by_scenario" ? <MissedCard study={study} whole={(c?.by_table?.rows.length ?? 0) > 1} /> : !c && !error ? null : <PlacesList study={study} c={c} closer={apart ? closerOf(closerWay(c?.next), "★", "linklike") : null} />}
                {knows && !loop?.running && c && <WhatMatters study={study} k={knows} onCheck={runs && !nextTable.busy ? (sets) => send(sets, "check")() : undefined} />}
                {a.monteCarlo && <div className="fr-card"><McVerdict study={study} /></div>}
                {!study.studyTable ? null : <WhyKept study={study} />}
                <AskLines study={study} c={c} asked={asked} setAsked={setAsked} />
                {(worth.length > 0 || !study.studyTable) && <div className="fr-card fr-worth" data-testid="sw-worth"><h2>{t("rhWorth")}</h2>{worth.map((x, i) => <p key={i}>{x}</p>)}<ReadAsLine study={study} /></div>}
              </aside>
            </div>
          )}
      </div>
      {boss && <BossPage study={study} onClose={() => setBoss(false)} />}
    </AnswerFrame>
  );
}

/** Row E of a decision, only while the headline is the chosen one (its reason is about no other, J13): why, and what the best is beside it (the head's second line) - amber when what came since is better, or it no longer meets the limits. */
function Decision({ t, study, c, beside, uncounted }: { uncounted?: { name: string; count: () => void }; t: TFn; study: Study; c: Conclusion; beside: React.ReactNode }) {
  const d = c.chosen!, why = c.head?.why ?? d.why, beaten = d.said && d.said.code !== "chosen_stands";
  return (
    <span className="rv-chosen" data-testid="sw-chosen"><b>{t("rhWhy")}</b> <span className={why ? "rv-why" : "hint"} title={why || undefined}>{why ? `"${why}"` : t("rvChosenNoWhy")}</span>{" "}
      <button className="linklike" data-act="edit" onClick={() => setScreen(study.tableId, { choosing: true })}>{t("rvEdit")}</button>{" "}
      <button className="linklike" data-act="unchoose" onClick={() => { void choose(study, null).catch(notifyError); }}>{t("rvTakeBack")}</button>
      {useScreen(study.tableId).choosing && <ChooseOne study={study} c={c} primary={false} bare uncounted={uncounted} />}
      {beside && <span className={`rv-other${beaten ? " rv-beaten" : ""}`} data-testid="sw-best-is" role={beaten ? "status" : undefined} title={[d.why_not?.said, beaten ? d.said : null].map((x) => said(t, x)).filter(Boolean).join("\n")}>{beside}</span>}</span>
  );
}

function tipOf(s: Study, c: Conclusion, t: TFn, i: number): string {
  const a = s.answer!, goal = a.sets.find((x) => x.name === "#goal"), j = judgeSaid(t, c);
  // one that breaks a limit says which, and by what value
  const broken = a.sets.find((x) => x.name === "#holds")?.values[i] === 0 ? a.sets.filter((x) => x.part === "margin" && x.values[i] < 0).map((x) => { const w = a.sets.find((y) => y.name === `#c${x.condition}.worst`); return t("rvBroken", { limit: x.label ?? "", v: w ? cellOf(w, i) : "" }); }) : [];
  return [...a.sets.filter((x) => x.group === "param" && labelOf(x, x.values[i]) !== "–").map((x) => (x.name === SOURCE ? tableOf(s, i) : `${x.name} ${labelOf(x, x.values[i])}`)), ...(goal ? [`${s.question.goal?.column ?? ""} ${cellOf(goal, i)}${j ? ` (${j})` : ""}`] : []), ...broken].join("\n");
}
