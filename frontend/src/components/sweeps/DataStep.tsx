/* Data (SF, owner 2026-12-23): the one place the runs are looked at - one parallel plot, a line per combination or per
   run, with the table of the same lines under it. What is dragged, kept or excluded here changes the picture and what is
   exported, never the ranking (Results). A table with no parameter yet is drawn as it is (RawPlot). */
import { useEffect, useMemo, useState } from "react";
import { useT } from "../../i18n";
import { useApp } from "../../store";
import type { TKey } from "../../i18n";
import { sweepApi } from "../../sweeps/api";
import { bestIndex } from "../../sweeps/best";
import { noScenario, noStar, partOf } from "../../sweeps/coverage";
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
import { colLabel, colourOf, reorderedAxes, scaleOf, scopedColumns, scopeKey, scopeMask, setColumns, showKeyOf, showMask, shownAxes, tableRows } from "../../sweeps/view";
import { NO_ZOOM } from "../../sweeps/zoom";
import AxisMenu from "./AxisMenu";
import { openUnder, wholeTableItems } from "./exportMenus";
import { exportPlot } from "./exportPlot";
import ParallelPlot from "./ParallelPlot";
import { ComputedStrip } from "./Places";
import PlotToolbar from "./PlotToolbar";
import { RawPlot, RawTable, ZoomButtons } from "./RawStep";
import SetsTable from "./SetsTable";

export default function DataCenter({ study }: { study: Study }) {
  const t = useT();
  const tb = study.tables[study.use];
  const waits = !study.answer && study.evaluating;
  return (
    <>
      <DataHead study={study} />
      <ComputedStrip study={study} place="data" />
      {study.answer ? <Lines study={study} tb={tb} /> : waits || !tb ? <p className="empty-note">{t("swReading")}</p> : (
        <>
          {study.columns.some((c) => c.role === "param" && !study.question.removed.includes(c.name)) && study.evalError && <p className="sw-error">{study.evalError}</p>}
          <RawPlot key={tb.id} study={study} tb={tb} />
          <RawTable key={`t${tb.id}`} study={study} tb={tb} select={{ filters: study.view.filters }} />
        </>
      )}
    </>
  );
}

/** The first line: how a ready table's columns were read, or the best so far (a click leads to Results, where it is
 *  decided), and the step's main button. */
function DataHead({ study }: { study: Study }) {
  const t = useT();
  const ownStudy = useSweeps((s) => s.common.open);
  const g = study.question.goals[study.question.active], goal = !!g && (g.optimize.length > 0 || g.conditions.length > 0);
  const m = study.summary, best = partOf(study) || noStar(study) ? -1 : bestIndex(study), cols = setColumns(study), at = cols.get("#goal");
  const count = (one: TKey, many: TKey, n: number) => t(n === 1 ? one : many, { n });
  return (
    <div className="sw-data-head">
      {!ownStudy && !study.recordings && (
        <span className="sw-read-as" data-testid="sw-read-as">{t("sfReadAs", { p: count("sfReadIn1", "sfReadIn", m.params.length), h: count("sfReadScen1", "sfReadScen", m.holds.length), o: count("sfReadOut1", "sfReadOut", m.outputs.length) })}{" "}
          <button className="linklike" onClick={() => goFlow("columns")}>{t("sfReadFix")}</button></span>
      )}
      {best >= 0 && at && study.question.goal && (
        <button className="linklike sw-star-line" data-testid="sw-star-line" title={t("sfStarTip")} onClick={() => goFlow("results")}>
          ★ <bdi dir="ltr">{study.answer!.sets.filter((c) => c.group === "param").map((c) => `${c.name} ${labelOf(c, c.values[best])}`).join(", ")} · {study.question.goal.column} {labelOf(at, at.values[best])}</bdi></button>
      )}
      <button className="btn primary sw-main-act" onClick={() => goFlow(goal ? "results" : "columns")}>{t(goal ? "sfToResults" : "sfSetGoal")}</button>
    </div>
  );
}

function Lines({ study, tb }: { study: Study; tb: StudyTable | undefined }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const st = useSweeps.getState();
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
  const exportMenu = (e: React.MouseEvent) => {
    const order = tableRows(study), n = order.length.toLocaleString();
    openUnder(e, [
      { label: t("sfExpShown"), disabled: exact && shown === 0, run: () => { void exportRuns(t, study, v.mode === "runs" ? { select: runSelection(study) } : { sets: shownSets() }, "_selected", t("sfExpShown")); } },
      ...(v.mode === "sets" ? [{ label: t("swExportSetsN", { n }), disabled: !order.length, run: () => { void exportSetTable(t, study, order); } },
        { label: t("sfExpPlotPage"), run: () => say(exportPlot(t, study, lang)) }] : []),
      ...(tb ? wholeTableItems(t, study, tb).filter((_, i) => i === 0 || v.mode === "runs") : []),
    ]);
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
      <PlotToolbar study={study} shown={exact ? shown : null} total={total}
        what={v.mode === "sets" ? t(noScenario(study) ? "swPerSetHintFlat" : "swPerSetHint") : t("swPerRunHint")}
        tools={<ZoomButtons zoom={zoom} onZoom={(z) => useSweeps.getState().setZoom(zoomKey, z)} />}
        looking={!!look.show} onKeep={() => void narrow("keep")} onExclude={() => void narrow("exclude")} onExport={exportMenu} />
      <AcrossChip study={study} shown={exact ? shown : null} />
      {loading ? <p className="empty-note sw-runs-loading">{look.error || study.evalError || t("swRunsLoading")}</p> : (
        <>
          {v.mode === "runs" && !looked && !study.recordings && study.answer!.counts.rows === study.answer!.counts.sets && <p className="hint">{t("sfRunsSameAsSets")}</p>}
          {runs?.sampled && exact && (runs.kept === undefined || runs.kept > drawnKept) && <p className="hint sw-sampled">{t("swSampled", { n: runs.n.toLocaleString(), of: runs.total.toLocaleString() })}</p>}
          {runs?.density && <p className="hint sw-density">{t("swDensityHint", { of: runs.total.toLocaleString(), n: runs.density.sparse.toLocaleString() })}</p>}
          {axes.length ? (
            <ParallelPlot sliderLabel={(a, b, k) => t("swAxesOnScreen", { a, b, n: k })} cols={cols} n={n} axes={axes} scaleOf={scale} reversed={v.reversed} colorBy={cols.has(colourOf(study) ?? "") ? colourOf(study) : null}
              filters={ownFilters(study)} keep={keep} highlight={highlight} star={star} labelOf={(a) => colLabel(t, study, a)} fit={!!v.fitAxes}
              density={runs?.density ?? null} keptTotal={partial && exact ? shown : undefined}
              zoom={zoom} onZoom={(z) => useSweeps.getState().setZoom(zoomKey, z)}
              onPick={pick}
              onFilter={(name, f) => st.setFilter(name, f)} onAxisMenu={(name, at) => setMenu({ name, at })}
              onMoveAxis={(name, to) => st.setAxes(reorderedAxes(study, name, to))} />
          ) : <p className="empty-note">{t("swNoAxes")}</p>}
        </>
      )}
      {v.mode === "sets" ? <SetsTable study={study} /> : tb && !loading && <RunsTable study={study} tb={tb} looked={looked ? { show: look.show!, cols } : undefined} />}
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
