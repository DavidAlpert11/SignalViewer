/* Rules L - O: the strip on top of Data and Results - the one place that says and decides what is computed. A chip per round
   of a study that runs, or per ready table: the whole chip is one tick. From 7 rounds a field (StripField). Under them the
   sentence, every cut of the calculation in it (with a x where it can be taken back), what is not as it should be, and
   *Details*. Looking at what is not counted is the plot's (PlotShow.tsx). The server says it all (/api/sweep/strip). */
import { joined } from "../../i18n/drawn";
import { setSaid } from "../../sweeps/conclusion";
import { useCallback, useEffect, useRef, useState, type ReactNode } from "react";
import { useEscape } from "../Overlays";
import { said as saidBy } from "../../sweeps/conclusion";
import { fmtInt, useT } from "../../i18n";
import { pickPaths, useApp, type MenuItem } from "../../store";
import { Icon } from "../../icons";
import { inHand, askAgain, canTick, changeTable, count, cutsOf, fromRecordings, isLast, type Asked, type useStrip } from "../../sweeps/strip";
import { addReady, joinAll, takeOut, togetherOf } from "../../sweeps/readyTables";
import { assumptionsOf, useSweeps, type Study } from "../../sweeps/state";
import { useStudyPanel } from "../../sweeps/studyStore";
import { notifyError } from "../../sweeps/notify";
import { TABLE_EXTS } from "../../sweeps/studyFile";
import { bestNumber, bestOfNew, noneNew, chipKey, chipName, chipState, cutText, iso, lostText, matchText, onWhat, roundsIn, scored, setText, stem } from "../../sweeps/stripText";
import { setScreen, useScreen, useStripDetails } from "../../sweeps/screen";
import type { Chip, Cut, StripAnswer } from "../../sweeps/stripApi";
import { noStar, partOf } from "../../sweeps/coverage";
import { openMenu } from "../Overlays";
import StripField from "./StripField";
import StripTable from "./StripTable";
import StripDetails from "./StripDetails";
import StripWarnings from "./StripWarnings";
import WhyRuns from "./WhyRuns";

const menuAt = (e: React.MouseEvent, items: Parameters<typeof openMenu>[1]) => {
  const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
  openMenu({ clientX: r.left, clientY: r.bottom + 4, preventDefault() {}, stopPropagation() {} } as React.MouseEvent, items);
};

export default function Strip({ study, place, got, lacking, notes = [], told = [] }: { /** the warnings the headline tells by itself */ told?: string[]; /** what the head says may not be missed */ notes?: string[]; study: Study; place: "data" | "results"; got: ReturnType<typeof useStrip>; /** combinations that did not run in every scenario, with the way to complete them */ lacking?: ReactNode }) {
  const t = useT();
  const { s, busy, error } = got;
  const open = useStripDetails((x) => x.open), setOpen = (v: boolean) => useStripDetails.setState({ open: v });
  const [why, setWhy] = useState<number[] | null>(null);
  const [asked, setAsked] = useState<Asked[]>([]);
  // over the page: a press beside it, Escape or another step closes it
  const box = useRef<HTMLElement>(null), shut = useCallback(() => useStripDetails.setState({ open: false }), []);
  useEffect(() => {
    if (!open) return;
    const off = (e: MouseEvent) => { const at = e.target as Element; if (at.closest?.(".fr") && !box.current?.contains(at)) shut(); };
    window.addEventListener("mousedown", off);
    return () => window.removeEventListener("mousedown", off);
  }, [open, shut]);
  useEffect(() => shut, [shut]);
  useEscape(shut, open);
  if (!s) return <section className="tp-strip" data-place={place} data-busy={busy ? "1" : "0"} aria-label={t("tpLabel")}>{!busy && error && <span className="hint">{error}</span>}
    <div className="tp-chips"><AddTable study={study} rounds={false} onAsk={setAsked} /></div></section>;
  const rounds = s.kind === "study" ? s.chips.filter((c) => c.round !== undefined) : [];
  const field = rounds.length > 6;
  // many: the rounds in one field, the tables beside it; more than six tables: the list with a search (Details)
  const manyTables = s.many && !field;
  const chips = field ? s.chips.filter((c) => c.table !== undefined) : manyTables ? [] : s.chips;
  const inPlace = told.length ? { ...s, warnings: s.warnings.filter((w) => !told.includes(w.code)) } : s;
  const amber = notes.length > 0 || inPlace.warnings.length > 0 || cutsOf(s, study).length > 0;       // (there is more to say in the line: how many runs is in the tip)
  const cuts = <Cuts s={s} study={study} />, more = (n: number) => <button className="linklike tp-more" onClick={() => setOpen(true)}>{t("rhMoreIn", { n })} ▾</button>;
  return (
    <section className="tp-strip" ref={box} data-place={place} data-busy={busy ? "1" : "0"} data-kind={s.kind} aria-label={t("tpLabel")}>
      {/* one line, never two: the pills, the worst of what is not as it should be, the rest in Details */}
      <div className="tp-chips">
        {field && <StripField s={s} rounds={rounds} study={study} onDetails={() => setOpen(true)} />}
        {manyTables && <button className="btn outline sm tp-many" onClick={() => setOpen(true)}>{t("tpManyTables", { n: s.chips.filter((c) => c.counted).length, of: s.chips.length })}</button>}
        {chips.map((c) => <StripChip key={chipKey(c)} s={s} c={c} study={study} lean={chips.length > 4 || (chips.length > 2 && amber)} onAsk={(a) => setAsked([a])} />)}
        {!field && !s.all_counted && canTick(study, s) && <button className="btn outline sm tp-all" onClick={() => { void count(s, "all").catch(notifyError); }}>{t("tpAll")}</button>}
        {/* one of several tables is worked on by itself: the way back to all of them */}
        {s.kind === "tables" && !togetherOf(study) && study.tables.filter((x) => !x.merged).length > 1 && <button className="btn outline sm tp-all" onClick={() => { void joinAll().catch(notifyError); }}>{t("tpAll")}</button>}
        <AddTable study={study} rounds={s.kind === "study"} onAsk={setAsked} />
        <button className="btn outline sm tp-details-btn" aria-expanded={open} onClick={() => setOpen(!open)}>{t("tpDetails")} {open ? "▴" : "▾"}</button>
        {!open && <StripWarnings s={inPlace} study={study} onWhy={setWhy} cuts={cuts} notes={notes} lacking={lacking} first={more} />}
      </div>
      {why && <WhyRuns table={study.studyTable} rounds={why} onClose={() => setWhy(null)} />}
      {asked.length > 0 && <StripTable key={asked[0].file + (asked[0].id ?? "")} asked={asked[0]} more={asked.length - 1} study={study} onDone={() => setAsked(asked.slice(1))} />}
      {open && <StripDetails s={s} study={study} place={place} onAsk={(a) => setAsked([a])} top={<>
        <Sentence s={s} study={study} many={field || s.many} onWhy={setWhy} />
        <StripWarnings s={inPlace} study={study} onWhy={setWhy} notes={notes} lacking={lacking} />
        {s.chips.concat(s.one ?? []).filter((c) => c.as === "compare" && c.why === "compare").map((c) => <Beside key={chipKey(c)} c={c} />)}
        {s.chips.filter((c) => c.reservations?.length).map((c) => <p key={chipKey(c)} className="tp-reserved"><b><bdi>{chipName(t, c)}</bdi></b>: {c.reservations!.map((x) => saidBy(t, x)).join(" ")}</p>)}</>} />}
    </section>
  );
}

/** What was left out by hand, in the one line: the first of it with its × (all of them: the sentence, in Details). */
function Cuts({ s, study }: { s: StripAnswer; study: Study }) {
  const t = useT(), cut = cutsOf(s, study), undo = undoCuts(study);
  const c = cut[0];
  if (!c) return <span className="tp-cut" data-cut="fixed">{t("tpFixed", { n: s.computed_on.fixed ?? 0 })}
    <button className="iconbtn sm tp-x" aria-label={t("tpUndoFixed")} title={t("tpUndoFixed")} onClick={() => useSweeps.getState().editTable({ cells: undefined })}>×</button></span>;
  return <span className="tp-cut" data-cut={c.code}>{cutText(t, c)}{undo[c.code] && <button className="iconbtn sm tp-x" aria-label={t("tpUndoCut")} title={t("tpUndoCut")} onClick={() => undo[c.code]!(c)}>×</button>}</span>;
}
const undoCuts = (study: Study): Partial<Record<Cut["code"], (c: Cut) => void>> => {
  const st = useSweeps.getState();
  return { excluded: () => st.setQuestion({ exclude: [] }), where: () => st.editTable({ rowFilter: undefined }),
    values: (c) => { st.setQuestion({ holdValues: { ...study.question.holdValues, ...Object.fromEntries(Object.keys(c.columns ?? {}).map((k) => [k, []])) } }); st.refreshSummary(); } };
};

/** One round or ready table: the whole of it is one tick. */
function StripChip({ s, c, study, lean, onAsk }: { s: StripAnswer; c: Chip; study: Study; /** many of them: how many runs is in the tip */ lean?: boolean; onAsk: (a: Asked) => void }) {
  const t = useT();
  const lang = useApp((x) => x.lang);
  const name = chipName(t, c), state = chipState(t, c), last = isLast(s, c), can = canTick(study, s);
  const tick = can && c.can_count;
  // C4: no set ran in every scenario - how many hold where they ran is the answer's own count per table
  const part = partOf(study)?.by_table?.find((x) => x.table === c.table);
  const holding = part?.holding ?? c.holding, limits = study.question.conditions.length > 0;
  const size = c.written ? t("nrOnlyWritten", { n: fmtInt(c.written, lang) }) : c.round !== undefined ? t("tpRuns", { n: fmtInt(c.runs, lang) }) : limits && c.as === undefined && (part || !c.part) ? t("tpHold", { n: fmtInt(holding, lang) }) : t("tpRows", { n: fmtInt(c.runs, lang) });
  const said = [lean ? "" : size, c.star && c.best && !noStar(study) ? `★ ${scored(c.best) ? t("tpStarScore", { v: bestNumber(c.best) }) : bestNumber(c.best)}` : noneNew(t, c) ? noneNew(t, c) : c.best && !c.part && bestOfNew(t, c) ? `${bestOfNew(t, c)} ${bestNumber(c.best)}` : c.best && !c.part ? t(scored(c.best) ? "tpBestScore" : "tpBest", { v: bestNumber(c.best) }) : ""].filter(Boolean);
  const alone = tick && s.chips.filter((x) => x.can_count).length > 1 && !(last && c.counted);
  const click = () => {
    if (c.why === "match_columns") { askAgain(c, onAsk); return; }
    if (tick && !last) void count(s, c.counted ? "off" : "on", c).catch(notifyError);
  };
  return (
    <span className={`tp-chip${c.counted ? " on" : ""}${c.as === "compare" ? " beside" : ""}`} data-chip={chipKey(c)} data-counted={c.counted ? "1" : "0"} data-star={c.star ? "1" : undefined}>
      <button role={tick ? "checkbox" : undefined} aria-checked={tick ? c.counted : undefined} aria-disabled={(tick && last) || (!tick && c.why !== "match_columns") || undefined} className="tp-tick" onClick={click}
        title={tick && last ? t("tpLast") : tick ? `${t("tpTick", { name: iso(name), state: state || t("tpCounted") })}${lean ? `\n${size}` : ""}${(c.reservations ?? []).map((x) => `\n${saidBy(t, x)}`).join("")}${c.why_not?.said ? `\n${saidBy(t, c.why_not.said)}` : ""}` : c.missing?.length ? c.missing.join(", ") : undefined}>
        {c.as !== "compare" && <span className="tp-box" aria-hidden="true">{c.counted ? "☑" : "☐"}</span>}
        <span><bdi>{name}</bdi>{[state, ...said].filter(Boolean).map((x) => <span key={x}> · {x}</span>)}</span>
      </button>
      {(alone || (c.table !== undefined && can)) && <button className="iconbtn sm tp-menu" aria-label={t("tpMenu", { name: iso(name) })} title={t("tpMenu", { name: iso(name) })} onClick={(e) => menuAt(e, [
        ...(alone ? [{ label: t("tpOnly"), title: t("tpOnlyTip", { name: iso(name) }), cmd: "tp-only", run: () => { void count(s, "only", c).catch(notifyError); } }] : []),
        ...(c.table !== undefined && can ? tableMenu(t, s, c, onAsk) : [])])}>⋯</button>}
    </span>
  );
}

/** N4: a table's menu - joined, only compared, taken out; the files never change. */
function tableMenu(t: ReturnType<typeof useT>, s: StripAnswer, c: Chip, onAsk: (a: Asked) => void): MenuItem[] {
  const run = (f: () => Promise<void>) => () => { void f().catch(notifyError); };
  if (s.kind === "tables") return [{ label: t("tpTakeOut"), run: run(() => takeOut(c.table!)) }];
  return [
    { label: t("tpJoin"), checked: c.as === "join", run: run(() => changeTable(c, { as_: "join" }, onAsk)) },
    { label: t("tpCompare"), checked: c.as === "compare", run: run(() => changeTable(c, { as_: "compare" }, onAsk)) },
    { label: "", sep: true, run: () => {} },
    { label: t("tpTakeOut"), run: run(() => changeTable(c, { remove: true }, onAsk)) },
  ];
}

/** *+ Table*: a file (several at once), or from the open recordings. Ready tables join at once; a study with rounds asks (N). */
function AddTable({ study, rounds, onAsk }: { study: Study; rounds: boolean; onAsk: (a: Asked[]) => void }) {
  const t = useT();
  const hasRuns = useApp((x) => x.runs.length > 0);
  const inStudy = useStudyPanel((x) => !!x.path && inHand(study));
  const file = async () => {
    const paths = await pickPaths({ mode: "open", title: t("tpAddFiles"), exts: TABLE_EXTS });
    if (!paths.length) return;
    if (inStudy) onAsk(paths.map((p) => ({ file: p }))); else await addReady(paths);
  };
  const asked = useScreen(study.tableId).add;
  useEffect(() => {
    if (!asked) return;
    setScreen(study.tableId, { add: false });
    void file().catch(notifyError);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- once per press
  }, [asked]);
  if (rounds && !inStudy) return null;                       // a study's table opened alone: nothing to add it to
  return <button className="btn outline sm tp-add" title={t("tpAddTip")} onClick={(e) => {
    if (!hasRuns) { void file().catch(notifyError); return; }
    menuAt(e, [{ label: t("tpAddFiles"), run: () => { void file().catch(notifyError); } }, { label: t("tpAddRecordings"), title: t("swFromRecordingsHint"), run: fromRecordings }]);
  }}><Icon.Plus width={13} height={13} /> {t("tpAdd")}</button>;
}

/** What the numbers are computed on: it adds up, and every cut is named. */
function Sentence({ s, study, many, onWhy }: { s: StripAnswer; study: Study; many: boolean; onWhy: (rounds: number[]) => void }) {
  const t = useT();
  const lang = useApp((x) => x.lang);
  const on = s.computed_on, n = (v?: number) => fmtInt(v ?? 0, lang);
  const st = useSweeps.getState();
  const failed = (on.per_round ?? []).filter((r) => r.counted && r.failed + r.not_run + r.unmatched).map((r) => r.round);
  const outFailed = (on.per_round ?? []).filter((r) => !r.counted && r.failed);
  const lost = lostText(t, on);
  const whyOf = (rounds: number[]) => (useStudyPanel.getState().path && inHand(study) ? <button className="linklike tp-why" onClick={() => onWhy(rounds)}>{t("tpWhyBtn")}</button> : null);
  const off = on.tables_not_counted ?? [], assumed = new Set(assumptionsOf(study));
  const undo = undoCuts(study);
  return (
    <p className="tp-sentence" data-runs={on.runs}>
      {on.table && <b><bdi>{on.table}</bdi>: </b>}<span>{t("tpOn", { what: onWhat(t, on, many) })}</span>{" "}
      {on.sent !== undefined ? on.rounds.length > 0 && <span className="tp-back">{t("tpBack", { back: n(on.back), sent: n(on.sent) })}
        {lost.map((x) => <span key={x}>, {x}</span>)}{lost.length > 0 && failed.length > 0 ? <>: {whyOf(failed)}</> : "."}</span>
        : <span className="tp-read">{t(on.no_result ? "tpRead" : "tpReadAll", { n: n(on.rows), e: n(on.no_result) })}</span>}{" "}
      {on.written && <span className="tp-written">{t("tpWritten", { list: roundsIn(on.written.rounds), n: n(on.written.runs) })} </span>}
      {on.not_counted.length === 1 && outFailed.length === 1 ? <span className="tp-out">{t("tpOutFailed", { k: outFailed[0].round, n: n(outFailed[0].failed), sent: n(outFailed[0].sent) })} {whyOf([outFailed[0].round])} </span>
        : on.not_counted.length > 0 && <span className="tp-out">{t(on.not_counted.length === 1 ? "tpOut" : "tpOuts", { list: roundsIn(on.not_counted) })} </span>}
      {off.length > 0 && <span className="tp-out">{t("tpTablesOut", { list: joined(off.map((x) => iso(stem(x.name)) + (x.why && x.why !== "unticked" ? ` (${t(`tpWhy_${x.why}` as "tpWhy_file")})` : "")), ", ") })} </span>}
      {on.cut.length > 0 && <span className="tp-calc">{t("tpInCalc", { n: n(on.runs) })}{" "}
        {on.cut.map((c) => <span key={c.code} className="tp-cut" data-cut={c.code}>{cutText(t, c)}
          {/* an assumption's other values are left out by what it is: nothing to take back here */}
          {undo[c.code] && !(c.code === "values" && Object.keys(c.columns ?? {}).every((k) => assumed.has(k))) && <button className="iconbtn sm tp-x" aria-label={t("tpUndoCut")} title={t("tpUndoCut")} onClick={() => undo[c.code]!(c)}>×</button>}</span>)}. </span>}
      {!!on.fixed && <span className="tp-cut" data-cut="fixed">{t("tpFixed", { n: n(on.fixed) })}
        <button className="iconbtn sm tp-x" aria-label={t("tpUndoFixed")} title={t("tpUndoFixed")} onClick={() => st.editTable({ cells: undefined })}>×</button></span>}
      {on.doubles?.said.filter((x) => !x.code.startsWith("double_inside")).map((x) => <span key={x.code} className="tp-doubles">{matchText(t, x, "tpDb")} </span>)}
    </p>
  );
}

/** N1: a table only compared stands apart - its best beside the study's, over the scenarios both have. */
function Beside({ c }: { c: Chip }) {
  const t = useT();
  const name = iso(chipName(t, c)), b = c.beside;
  return (
    <div className="tp-beside" data-table={c.table}>
      {b && (b.best || c.best) ? t(b.of > b.scenarios ? "tpBeside" : "tpBesideAll", { name, a: bestNumber(c.best), b: bestNumber(b.best), n: b.scenarios, of: b.of }) : t("tpBesideNone", { name })}
      {!!c.best && Object.keys(c.best.values).length > 0 && <> <span className="hint">{t("rvItsBest", { set: setSaid(c.best.values) })}</span></>}
      {!!c.not_checked?.length && <> <span className="hint">{t("tpNotChecked", { list: iso(c.not_checked.join(", ")) })}</span></>}
      {b?.each && <table className="sw-table"><thead><tr><th>{t("tpBesideAt")}</th><th><bdi>{chipName(t, c)}</bdi></th><th>{t("tpBesideStudy")}</th></tr></thead>
        <tbody>{b.each.map((x) => <tr key={JSON.stringify(x.at)}><td><bdi dir="ltr">{setText(x.at)}</bdi></td><td className="num" title={x.best ? setText(x.best.values) : undefined}>{bestNumber(x.best)}</td><td className="num">{bestNumber(x.study)}</td></tr>)}</tbody></table>}
    </div>
  );
}
