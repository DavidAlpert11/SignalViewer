/* Data (SF, owner 2026-12-23): the one place the runs are looked at - one parallel plot, a line per combination or per
   run, with the table of the same lines under it. What is dragged, kept or excluded here changes the picture and what is
   exported, never the ranking (Results). A table with no parameter yet is drawn as it is (RawPlot). */
import { joined, marked } from "../../i18n/drawn";
import { useEffect, useMemo, useState } from "react";
import { onStudy } from "../../sweeps/keptStudies";
import { fmtInt, useT, type TFn, type TKey } from "../../i18n";
import { useApp, type MenuItem } from "../../store";
import { emptyColumns, namesShort, sweepApi } from "../../sweeps/api";
import { bestIndex } from "../../sweeps/best";
import { chosenApart, said, setSaid, useConclusion, val, type Conclusion } from "../../sweeps/conclusion";
import { heldOf, noScenario, noStar, partOf } from "../../sweeps/coverage";
import { setScreen, useScreen } from "../../sweeps/screen";
import { useStrip } from "../../sweeps/strip";
import { hasFilter, keptMask } from "../../sweeps/filters";
import { formulaFrom } from "../../sweeps/formulaPreset";
import { goFlow } from "../../sweeps/goFlow";
import { maskOfKey, setIds } from "../../sweeps/groups";
import { notifyError, say } from "../../sweeps/notify";
import { useRunsOnScreen } from "../../sweeps/runsOnScreen";
import { filterText, labelOf } from "../../sweeps/scales";
import { runSelection, wireFilters } from "../../sweeps/selection";
import { useShown } from "../../sweeps/looking";
import type { Show } from "../../sweeps/stripApi";
import type { Col } from "../../sweeps/model";
import { exportRuns, exportSetTable } from "../../sweeps/setsExport";
import { useSweeps, wireQuestion, type Study, type StudyTable } from "../../sweeps/state";
import { resZoom } from "../../sweeps/tableExport";
import { acrossFilters, filterParts, modeKeep, ownFilters, runsTabAsk, setFilterColumns, setKeep } from "../../sweeps/tabs";
import { colLabel, colourOf, shortLabel, reorderedAxes, scaleOf, scopedColumns, scopeKey, scopeMask, showKeyOf, showMask, shownAxes, tableRows } from "../../sweeps/view";
import { NO_ZOOM } from "../../sweeps/zoom";
import type { MoreGroup } from "../../sweeps/more";
import AnswerFrame from "./AnswerFrame";
import AxisMenu from "./AxisMenu";
import { CheckedBody, CheckedLine } from "./Checked";
import { openUnder, wholeTableItems } from "./exportMenus";
import { exportPlot } from "./exportPlot";
import ParallelPlot from "./ParallelPlot";
import PlotToolbar, { ColourKey, PickBar } from "./PlotToolbar";
import { RawPlot, RawTable, ZoomButtons } from "./RawStep";
import SetsTable from "./SetsTable";

export default function DataCenter({ study }: { study: Study }) {
  const t = useT(), lang = useApp((x) => x.lang);
  const tb = study.tables[study.use];
  const waits = !study.answer && study.evaluating;
  const strip = useStrip(study), { c } = useConclusion(study);
  const { tools, groups } = useScreen(study.tableId), ownStudy = useSweeps(onStudy);
  const st = useSweeps.getState(), a = study.answer, n = (v: number) => fmtInt(v, lang);
  const set = (p: Parameters<typeof setScreen>[1]) => () => setScreen(study.tableId, p);
  const g = study.question.goals[study.question.active], goal = !!g && (g.optimize.length > 0 || g.conditions.length > 0);
  const head = headOf(t, n, study, c);
  const more = (): MoreGroup[] => [
    { title: t("dvPlot"), items: [
      !!a && { label: t("dvPerRun"), checked: study.view.mode === "runs", run: () => st.setView({ mode: study.view.mode === "runs" ? "sets" : "runs" }) },
      !!a && { label: t(tools ? "dvHideTools" : "dvTools"), cmd: "sw-tools", run: set({ tools: !tools }) },
      !!a && { label: t(groups ? "dvHideGroups" : "dvGroups"), cmd: "sw-groups", run: set({ groups: !groups }) }] },
    { title: t("dvRest"), items: [
      { label: t("dvTable"), cmd: "sw-table", run: set({ checked: "strip", add: true }) }] },
  ];
  const acts = <>
    {goal ? <StarButton study={study} c={c} /> : <button className="btn primary sw-main-act" onClick={() => goFlow("columns")}>{t("sfSetGoal")}</button>}
    <button className="btn outline sw-export-menu" data-act="export" title={t("sfExpHint")} onClick={(e) => openUnder(e, exportItems(t, study, tb, lang))}>{t("swExportTable")} ▾</button>
  </>;
  return (
    <AnswerFrame step="data" above={<CheckedLine study={study} c={c} strip={strip} place="data" />} below={<CheckedBody study={study} c={c} strip={strip} place="data" />} title={head.title} lead={head.lead}
      notes={[<ReadLine key="r" study={study} read={!ownStudy && !study.recordings} tb={a && tb && study.view.mode === "sets" ? tb : undefined} />]} acts={acts} more={more}>
      {a ? <Lines study={study} tb={tb} c={c} /> : waits || !tb ? <p className="empty-note">{t("swReading")}</p> : (
        <>
          {study.columns.some((x) => x.role === "param" && !study.question.removed.includes(x.name)) && study.evalError && <p className="sw-error">{study.evalError}</p>}
          <RawPlot key={tb.id} study={study} tb={tb} />
          <RawTable key={`t${tb.id}`} study={study} tb={tb} select={{ filters: study.view.filters }} />
        </>
      )}
    </AnswerFrame>
  );
}

/** How many meet the limits - or, when one input decides it, what it takes (the server's: `split`) -, and a value at which none or
 *  all do, by its count. Nothing is said of the rest: it is not known. */
function headOf(t: TFn, n: (v: number) => string, s: Study, c: Conclusion | null): { title: React.ReactNode; lead?: string } {
  const a = s.answer;
  if (!a) return { title: t("dvNoRuns", { n: n(s.rows) }) };
  const of = a.counts.sets, held = heldOf(s), one = s.question.conditions.length === 1, part = !!partOf(s);
  if (!s.question.conditions.length) return { title: t("dvNoLimit", { n: n(of) }) };
  const count = t(part ? (one ? "rhWhere1" : "rhWhere") : onStudy(useSweeps.getState()) ? (one ? "dvMeetTried1" : "dvMeetTried") : one ? "dvMeet1" : "dvMeet", { n: n(part ? of : held), k: n(held), of: n(of) }) + (a.counts.unknown ? ` · ${t("swNotKnown", { k: n(a.counts.unknown) })}` : "");
  if (part || held === of || !held) return { title: count };
  const x = c?.split;
  if (!x || !x.code.startsWith("split")) return { title: count, lead: (c && joined(c.one_value.map((y) => said(t, y)), " ")) || undefined };
  const up = x.code === "split_high", v = (k: string) => (typeof x.args[k] === "number" ? val(x.args[k]) : String(x.args[k])), all = x.args.yes === x.args.of;
  const words = { c: marked`\u2068${v("input")}\u2069`, v: v("value"), yes: v("yes"), of: v("of"), yes2: v("yes2"), of2: v("of2") };
  return { title: t(up ? (all ? "dvAbove" : "dvMostAbove") : all ? "dvBelow" : "dvMostBelow", words), lead: t(up ? "dvReasonAbove" : "dvReasonBelow", words) };
}

/** One line: how the columns were read, and those that are empty. */
function ReadLine({ study, read, tb }: { study: Study; read: boolean; tb?: StudyTable }) {
  return <>{read && <ReadAs study={study} />}{tb && <EmptyColumns tb={tb} />}</>;
}

/** The columns with no value in any run, said until they are hidden (with a line per run the table's own row says it). */
function EmptyColumns({ tb }: { tb: StudyTable }) {
  const t = useT();
  const empty = useMemo(() => emptyColumns(tb.opened.columns), [tb.opened.columns]), hidden = useSweeps((s) => !!s.emptyHidden[tb.id]);
  if (!empty.length || hidden) return null;
  return <span className="sw-empty-said" title={empty.join(", ")}>{t(empty.length === 1 ? "swEmptyN1" : "swEmptyN", { n: empty.length, list: namesShort(empty) })}{" "}
    <button className="linklike" onClick={() => useSweeps.getState().setEmptyHidden(tb.id, true)}>{t(empty.length === 1 ? "swEmptyHide1" : "swEmptyHide")}</button></span>;
}

/** How a ready table's columns were read, with the way to put it right. */
function ReadAs({ study }: { study: Study }) {
  const t = useT();
  const m = study.summary;
  const count = (one: TKey, many: TKey, n: number) => t(n === 1 ? one : many, { n });
  return <span className="sw-read-as" data-testid="sw-read-as">{t("sfReadAs", { p: count("sfReadIn1", "sfReadIn", m.params.length), h: count("sfReadScen1", "sfReadScen", m.holds.length), o: count("sfReadOut1", "sfReadOut", m.outputs.length) })}{" "}
    <button className="linklike" onClick={() => goFlow("columns")}>{t("sfReadFix")}</button></span>;
}

/** The best so far, by its values; a click leads to Results, where it is decided. */
function StarButton({ study, c }: { study: Study; c: Conclusion | null }) {
  const t = useT();
  const best = partOf(study) || noStar(study) ? -1 : bestIndex(study);
  if (best < 0 || !study.question.goal) return <button className="btn outline sw-main-act" onClick={() => goFlow("results")}>{t("sfToResults")}</button>;
  if (c?.chosen?.now) return <button className="btn outline sw-star-line sw-main-act" data-testid="sw-star-line" data-chosen="1" title={t("sfStarTip")} onClick={() => goFlow("results")}><span className="fr-star check">✓</span><bdi>{setSaid(c.chosen.set)}</bdi></button>;
  const text = study.answer!.sets.filter((c) => c.group === "param").map((c) => labelOf(c, c.values[best])).join(", ");
  return <button className="btn outline sw-star-line sw-main-act" data-testid="sw-star-line" title={t("sfStarTip")} onClick={() => goFlow("results")}><span className="fr-star ok">★</span><bdi dir="ltr">{text}</bdi></button>;
}

/** The combinations Keep / Exclude left, in the table's order (undefined: all of them): a page of the plot has those, with the ranges dragged on it. */
const leftOf = (study: Study): number[] | undefined => { const at = study.view.mode === "sets" ? scopedColumns(study).index : null; return at ? [...at] : undefined; };

/** What the plot shows, or the whole table (Data exports what is in front of you). */
function exportItems(t: TFn, study: Study, tb: StudyTable | undefined, lang: string): MenuItem[] {
  if (!study.answer) return tb ? wholeTableItems(t, study, tb) : [];
  const v = study.view, order = tableRows(study), n = order.length.toLocaleString();
  return [
    { label: t("sfExpShown"), disabled: !order.length, run: () => { void exportRuns(t, study, v.mode === "runs" ? { select: runSelection(study) } : { sets: order }, "_selected", t("sfExpShown")); } },
    ...(v.mode === "sets" ? [{ label: t("swExportSetsN", { n }), disabled: !order.length, run: () => { void exportSetTable(t, study, order); } },
      { label: t("sfExpPlotPage"), run: () => say(exportPlot(t, study, lang, leftOf(study), true)) }] : []),
    ...(tb ? wholeTableItems(t, study, tb).filter((_, i) => i === 0 || v.mode === "runs") : []),
  ];
}

function Lines({ study, tb, c }: { study: Study; tb: StudyTable | undefined; c: Conclusion | null }) {
  const t = useT();
  const st = useSweeps.getState();
  const { tools } = useScreen(study.tableId);
  const [menu, setMenu] = useState<{ name: string; at: DOMRect } | null>(null);
  const v = study.view;
  // L4: the plot may look at what is not counted too (every run of it, a line each) - the numbers stay the answer's
  const look = useShown(study), looked = v.mode === "runs" ? look.drawn : null;
  const { cols, n, index } = useMemo(() => (looked ? { cols: looked.cols, n: looked.n, index: null } : scopedColumns(study)), [study, looked]);
  const axes = shownAxes(study);
  const scale = useMemo(() => (name: string) => scaleOf(study, name, cols.get(name)), [study, cols]);
  // the open set drawn thick: its line, or every run of it
  const setOfRow = (r: number) => (v.mode === "sets" ? (index ? index[r] : r) : (cols.get("#set")?.values[r] ?? -1));
  // the lines kept: the axes' filters and Show (all, those that hold, a group...) - as the table
  const showM = useMemo(() => showMask(study), [study]);
  // FT9: each filter by the tab it was made in (sweeps/tabs.ts) - those made in All runs keep, in Parameter sets, the
  // sets with a run that passes: the server says which (asked when they change)
  const tabAsk = runsTabAsk(study)?.key ?? "";
  useEffect(() => { if (tabAsk) st.refreshRunsTab(); }, [tabAsk]);   // eslint-disable-line react-hooks/exhaustive-deps
  const keep = useMemo(() => {
    if (looked) return keptMask(cols, Object.fromEntries(Object.entries(v.filters).filter(([c]) => cols.has(c))), n);
    const m = modeKeep(study, cols, n, index);
    if (showM) for (let i = 0; i < n; i++) if (m[i] && !showM[setOfRow(i)]) m[i] = 0;
    return m;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [cols, v.filters, v.filterTab, n, showM, index, v.mode, study.runsTab, study.answer]);
  const tabPending = v.mode === "sets" && setKeep(study).pending;
  const drawnKept = useMemo(() => { let k = 0; for (let i = 0; i < n; i++) k += keep[i]; return k; }, [keep, n]);
  const { runs: counted, partial: some, wantKey } = useRunsOnScreen(study);
  const runs = looked ? { ...looked, selKey: wantKey, density: looked.density ?? undefined } : counted, partial = looked ? looked.sampled || !!looked.density : some;
  const exact = (!partial || runs!.selKey === wantKey) && !tabPending;
  const shown = partial && runs!.kept !== undefined ? runs!.kept : drawnKept;
  const total = partial ? runs!.total : n;
  // the open set drawn thick; else (SX7) the active group's sets - a click on a group shows them
  // (not when the group is what Show ▾ shows: every line drawn would be thick - no mark at all)
  const showing = showKeyOf(study);
  const groupM = useMemo(() => (study.answer && v.activeGroup && v.activeGroup !== "all" && v.activeGroup !== (showing === "fail" ? "fails" : showing)
    ? maskOfKey(study.answer, v.groups ?? [], v.activeGroup, v.rerun, [], setIds(study.answer)) : null),
    [study.answer, v.activeGroup, v.groups, v.rerun, showing]);
  const highlight = useMemo(() => {
    if ((v.pinned === null && !groupM) || !n) return null;
    const h = new Uint8Array(n);
    for (let i = 0; i < n; i++) { const s = setOfRow(i); if (v.pinned !== null ? s === v.pinned : !!groupM![s]) h[i] = 1; }
    return h;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [v.pinned, v.mode, cols, n, index, groupM]);
  // what is selected now. Parameter sets: the lines every filter keeps (every set is drawn). All runs: the
  // runs drawn are a sample above the cap, so the server resolves the brush on the whole table (1.29)
  const shownSets = () => {
    const sets = new Set<number>();
    for (let i = 0; i < n; i++) if (keep[i]) sets.add(setOfRow(i));
    return [...sets];
  };
  const narrow = async (kind: "keep" | "exclude") => {
    const key = scopeKey(study);
    try {
      const sets = v.mode === "runs" ? (await sweepApi.select(study.tableId, wireQuestion(study), runSelection(study))).sets : shownSets();
      st.narrow(kind, sets, key);
    } catch (e) { notifyError(e); }
  };
  const menuCol = menu ? cols.get(menu.name) : undefined;
  const zoomKey = resZoom(study);
  const zoom = useSweeps((s) => s.zooms[zoomKey]) ?? NO_ZOOM;
  const star = useMemo(() => {
    const best = partOf(study) || noStar(study) ? -1 : bestIndex(study);
    if (best < 0) return null;
    const m = new Uint8Array(n);
    for (let i = 0; i < n; i++) if (setOfRow(i) === best) m[i] = 1;
    return m;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [study.answer, v.mode, cols, n, index]);
  const mine = chosenApart(c)?.set ?? -1;
  const chosen = useMemo(() => {
    if (mine < 0) return null;
    const m = new Uint8Array(n);
    for (let i = 0; i < n; i++) if (setOfRow(i) === mine) m[i] = 1;
    return m;
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [mine, v.mode, cols, n, index]);
  // each limit on the axis of what it judges, however that axis is named
  const limits = useMemo(() => {
    const out: Record<string, number[]> = {}, q = study.question;
    for (const a of axes) {
      const c = cols.get(a), i = c?.condition, col = a === "#goal" ? q.goal?.column : i !== undefined && c?.part === "worst" ? q.conditions[i]?.column : a.startsWith("#") ? q.objectives[Number(a.slice(4))]?.column : a;
      const at = q.conditions.filter((x) => x.column === col && !x.in && ["<=", ">=", "<", ">"].includes(x.op)).map((x) => x.value);
      if (at.length) out[a] = at;
    }
    return out;
  }, [axes, cols, study.question]);
  const waits = v.mode === "runs" && !!look.show && !looked;             // what is looked at is on its way: never the counted under its name
  const loading = waits || v.mode === "runs" && !study.answer!.runs;
  // a line per run clicked: its set opens, and its row is marked in the table
  const pick = (r: number) => {
    const row = v.mode === "runs" ? cols.get("#row")?.values[r] : undefined;
    if (tb && row !== undefined) st.setRawView(tb.id, { ...(useSweeps.getState().rawViews[tb.id] ?? { axes: [], colorBy: null, scales: {}, reversed: {} }), picked: row });
    const set = setOfRow(r);
    st.setView({ pinned: set < 0 ? null : set });                // (a run that is not counted is in no set of the answer)
  };
  return (
    <>
      {/* (a round only looked at, or a line per run chosen elsewhere: the row that says so is in sight) */}
      {(tools || !!look.show) && <PlotToolbar study={study} shown={exact ? shown : null} total={total} looking={!!look.show}
        what={v.mode === "sets" ? t(noScenario(study) ? "swPerSetHintFlat" : "swPerSetHint") : t("swPerRunHint")}
        tools={<ZoomButtons zoom={zoom} onZoom={(z) => useSweeps.getState().setZoom(zoomKey, z)} />} />}
      <AcrossChip study={study} shown={exact ? shown : null} />
      <section className="fr-card sw-plotcard">
      <PickBar study={study} shown={exact ? shown : null} total={total} looking={!!look.show} onKeep={() => void narrow("keep")} onExclude={() => void narrow("exclude")}
        end={!!colourOf(study) && colourOf(study) !== "#holds" && !tools ? <ColourKey study={study} /> : undefined} />
      {loading ? <p className="empty-note sw-runs-loading">{look.error || study.evalError || t("swRunsLoading")}</p> : (
        <>
          {v.mode === "runs" && !looked && !study.recordings && study.answer!.counts.rows === study.answer!.counts.sets && <p className="hint">{t("sfRunsSameAsSets")}</p>}
          {runs?.sampled && exact && (runs.kept === undefined || runs.kept > drawnKept) && <p className="hint sw-sampled">{t("swSampled", { n: runs.n.toLocaleString(), of: runs.total.toLocaleString() })}</p>}
          {runs?.density && <p className="hint sw-density">{t("swDensityHint", { of: runs.total.toLocaleString(), n: runs.density.sparse.toLocaleString() })}</p>}
          {axes.length ? (
            <ParallelPlot sliderLabel={(a, b, k) => t("swAxesOnScreen", { a, b, n: k })} cols={cols} n={n} axes={axes} scaleOf={scale} reversed={v.reversed} colorBy={cols.has(colourOf(study) ?? "") ? colourOf(study) : null}
              limits={limits} limitLabel={t("rvLimitLine")} filters={ownFilters(study)} keep={keep} highlight={highlight} star={star} chosen={chosen} labelOf={(a) => shortLabel(t, study, a)} fit={!!v.fitAxes}
              density={runs?.density ?? null} keptTotal={partial && exact ? shown : undefined}
              zoom={zoom} onZoom={(z) => useSweeps.getState().setZoom(zoomKey, z)}
              onPick={pick}
              onFilter={(name, f) => st.setFilter(name, f)} onAxisMenu={(name, at) => setMenu({ name, at })}
              onMoveAxis={(name, to) => st.setAxes(reorderedAxes(study, name, to))} />
          ) : <p className="empty-note">{t("swNoAxes")}</p>}
        </>
      )}
      </section>
      {v.mode === "sets" ? <SetsTable study={study} c={c} /> : tb && !loading && <RunsTable study={study} tb={tb} looked={looked ? { show: look.show!, cols } : undefined} />}
      {menu && menuCol && (
        <AxisMenu col={menuCol} label={colLabel(t, study, menu.name)} at={menu.at} scale={scale(menu.name)} reversed={!!v.reversed[menu.name]}
          filter={ownFilters(study)[menu.name]} colouring={v.colorBy === menu.name}
          onScale={(s) => st.setScale(menu.name, s)}
          onReverse={() => st.setView({ reversed: { ...v.reversed, [menu.name]: !v.reversed[menu.name] } })}
          onColour={() => st.setView({ colorBy: menu.name })}
          onHide={() => { st.toggleAxis(menu.name, false); setMenu(null); }}
          onFilter={(f) => st.setFilter(menu.name, f)} onClose={() => setMenu(null)}
          onFormula={() => { setMenu(null); formulaFrom(menu.name); }} />
      )}
    </>
  );
}

/** The rows of the lines per run on screen, every column of the table: the server picks them on the whole table. */
function RunsTable({ study, tb, looked }: { study: Study; tb: StudyTable; looked?: { show: Show; cols: Map<string, Col> } }) {
  const select = useMemo(() => (looked ? { filters: wireFilters(looked.cols, study.view.filters) } : runSelection(study)), [study, looked]);
  const question = useMemo(() => wireQuestion(study), [study]);
  return <RawTable key={tb.id} study={study} tb={tb} question={question} select={select} looked={looked?.show} />;
}

/** FT9: one line above the plot - the filters made in the other tab that apply here, and what they keep (owner,
 *  2026-11-17): in All runs, those made in Parameter sets keep sets - every run of them; in Parameter sets, those made
 *  in All runs keep the sets with a run that passes. × clears them. */
function AcrossChip({ study, shown }: { study: Study; shown: number | null }) {
  const t = useT();
  const across = acrossFilters(study);
  const names = Object.keys(across);
  const a = study.answer;
  if (!names.length || !a) return null;
  const runsMode = study.view.mode === "runs";
  const cols = runsMode ? setFilterColumns(study) : new Map((a.runs?.columns ?? []).map((c) => [c.name, c]));
  const what = names.map((c) => `${colLabel(t, study, c)} ${filterText(across[c], cols.get(c) ?? a.sets.find((x) => x.name === c))}`).join("; ");
  // what is on screen now, with every filter, Show and the keep / exclude steps - the plot's own count (owner, 2026-11-17)
  let text: string;
  if (runsMode) {
    const nSets = a.sets[0]?.values.length ?? 0, m = setKeep(study).mask, scope = scopeMask(study), show = showMask(study);
    let k = 0;
    for (let i = 0; i < nSets; i++) if (m[i] && (!scope || scope[i]) && (!show || show[i] === 1)) k++;
    const own = Object.values(filterParts(study).runs).some(hasFilter);        // runs filtered within those sets too
    const n = k.toLocaleString(), r = shown === null ? "…" : shown.toLocaleString();
    text = own ? t("swAcrossSetsSome", { what, n, r }) : shown === null ? t("swAcrossSets", { what, n }) : t("swAcrossSetsRuns", { what, n, r });
  } else {
    text = shown === null ? t("swAcrossRunsWait", { what }) : t("swAcrossRuns", { what, n: shown.toLocaleString() });
  }
  const clear = () => {
    const v = study.view, filters = { ...v.filters }, filterTab = { ...v.filterTab };
    for (const c of names) { delete filters[c]; delete filterTab[c]; }
    useSweeps.getState().setView({ filters, filterTab });
  };
  return (
    <div className="sw-across" role="status">
      <span>{text}</span>
      <button className="iconbtn" aria-label={t("swAcrossClear")} title={t("swAcrossClear")} onClick={clear}>×</button>
    </div>
  );
}
