/* Above Data's plot, one line: a line per combination or per run, which of them, + axis, what the colour means, the count,
   and what to do with the selection. Everything about one axis - its scale, colouring by it,
   reversing, hiding, its ranges - is in that axis's own menu (click its name on the plot); the
   axes are reordered by dragging their names. A control lives in one place (CLAUDE.md). */
import { useT } from "../../i18n";
import { FAILS, FLAG_COLS, HOLDS, rampCss } from "../../sweeps/colors";
import { hasFilter } from "../../sweeps/filters";
import { fmtValue, makeScale } from "../../sweeps/scales";
import { useSweeps, type Study } from "../../sweeps/state";
import { axisChoices, axisOptions, colLabel, colourOf, modeColumns, presetChoices, scaleOf, scopeKey, showKeyOf, shownAxes, type ColumnPreset } from "../../sweeps/view";
import ColumnPicker from "./ColumnPicker";
import { LinePer, ShowSets } from "./DataParts";
import { openUnder } from "./exportMenus";
import { PlotShow } from "./Places";
import { roundsOf } from "../../sweeps/rounds";
import type { TKey } from "../../i18n";

export const PRESET_KEY: Record<ColumnPreset, TKey> = { all: "swShowAll", "params-outputs": "swShowParamsOutputs", "params-goal": "swShowParamsGoal",
  params: "swShowParams", scenarios: "swShowScenarios", outputs: "swShowOutputs" };

export default function PlotToolbar({ study, shown, total, what, tools, looking, onKeep, onExclude, onExport }:
  { study: Study; shown: number | null; total: number;
    /** what a line of the plot is - a "?" with the sentence on hover (it was a line of its own above the plot) */
    what: string;
    /** the plot's own tools at the row's end (its zoom) */
    tools?: React.ReactNode;
    /** L4: other than what is counted is on the plot - Keep / Exclude and the combinations' Show are about the counted */
    looking?: boolean;
    onKeep: () => void; onExclude: () => void; onExport: (e: React.MouseEvent) => void }) {
  const t = useT();
  const { setView } = useSweeps.getState();
  const v = study.view;
  const axes = shownAxes(study);
  const nFilters = Object.values(v.filters).filter(hasFilter).length;
  // Keep / Exclude act on what is shown: a filter, or Show (only those that hold, a group...) - owner, 2026-11-17
  const narrows = nFilters > 0 || showKeyOf(study) !== "all";
  const scoped = v.scope.key === scopeKey(study) ? v.scope.steps.length : 0;
  const here = new Set(axisChoices(study));
  const off = (v.axesOff ?? []).filter((a) => here.has(a) && !v.axes.includes(a));
  return (
    <div className="sw-plotbar">
      <LinePer study={study} />
      {!looking && <ShowSets study={study} />}
      <PlotShow study={study} />
      {/* the axes: chosen in one list (type to search, groups as one click); dragged on the plot to reorder */}
      <ColumnPicker options={axisOptions(t, study)} value={axes}
        presets={presetChoices(t, study, axisChoices(study), PRESET_KEY, v.mode === "runs" ? [] : ["scenarios"])}
        label={t("swColumnsAddRemove", { n: axes.length, of: axisChoices(study).length })}
        onChange={(ids) => {
          const here = new Set(axisChoices(study));
          // a scenario axis shown only in All runs, taken off: remembered as off (else it comes back)
          const autoOff = axes.filter((a) => !ids.includes(a) && !v.axes.includes(a));
          useSweeps.getState().setAxes([...ids, ...v.axes.filter((a) => !here.has(a))]);
          if (autoOff.length) useSweeps.getState().setView({ axesOff: [...autoOff, ...(useSweeps.getState().studies[useSweeps.getState().active]?.view.axesOff ?? [])] });
        }} />
      <button className={`btn outline${v.fitAxes ? " on" : ""}`} aria-pressed={!!v.fitAxes} onClick={() => setView({ fitAxes: !v.fitAxes })}
        title={t("swFitAxesHint")}>{t("swFitAxes")}</button>
      <ColourKey study={study} />
      {/* null: All runs above the cap while the count of the brush now is on its way (1.29) */}
      <span className="hint sw-count" data-exact={shown === null ? "0" : "1"}>{shown === null ? "…" : t("swShown", { n: shown.toLocaleString(), of: total.toLocaleString() })}</span>
      {nFilters > 0 && <button className="btn outline" onClick={() => setView({ filters: {}, filterTab: {} })}>{t("swClearFilters", { n: nFilters })}</button>}
      {/* HiPlot's Keep / Exclude / Restore: narrow what is shown to the selection, step by step */}
      <button className="btn outline" disabled={!narrows || looking || shown === 0} onClick={onKeep} title={t("swKeepHint")}>{t("swKeepSel")}</button>
      <button className="btn outline" disabled={!narrows || looking || shown === total} onClick={onExclude} title={t("swExcludeHint")}>{t("swExcludeSel")}</button>
      {scoped > 0 && <>
        <button className="btn outline" onClick={() => useSweeps.getState().restore(false)} title={t("swStepBackHint")}>{t("swStepBack")}</button>
        <button className="btn outline" onClick={() => useSweeps.getState().restore(true)}>{t("swRestore", { n: scoped })}</button>
      </>}
      {/* SM-E20: one Export ▾ for the view (Undo / Redo are the top row's, Ctrl+Z / Ctrl+Y) */}
      <button className="btn outline sw-export-menu" title={t("sfExpHint")} onClick={onExport}>{t("swExportTable")} ▾</button>
      <span className="hint sw-what-line" data-mode={v.mode} title={what} aria-label={what} tabIndex={0}>?</span>
      {tools}
      {/* S15: the axes taken off lately, one click each to bring back */}
      {off.length > 0 && (
        <div className="sw-axes-off" role="group" aria-label={t("swAxesOff")}>
          <span className="hint">{t("swAxesOff")}</span>
          {off.map((a) => <button key={a} className="sw-tag" title={t("swAxisBack")} onClick={() => useSweeps.getState().toggleAxis(a, true)}>+ {colLabel(t, study, a)}</button>)}
          <button className="iconbtn" aria-label={t("swAxesOffForget")} title={t("swAxesOffForget")} onClick={() => setView({ axesOff: [] })}>×</button>
        </div>
      )}
    </div>
  );
}

/** What the colour means - not a second way to choose it (that is "Colour by this" in an axis's
 *  menu): the colours of holds / fails, or the column's scale and range. A click offers the
 *  colourings that are not a column (holds, the Pareto front, one colour). */
function ColourKey({ study }: { study: Study }) {
  const t = useT();
  const v = study.view;
  const { cols } = modeColumns(study);
  const by = colourOf(study), name = by && cols.has(by) ? by : null;
  const c = name ? cols.get(name)! : null;
  const flag = !!name && FLAG_COLS.has(name);
  const menu = (e: React.MouseEvent) => {
    const set = (colorBy: string | null, mode = v.mode) => useSweeps.getState().setView({ colorBy, mode });
    // the round and the table a run came from are the run's: a line per run
    const from = study.columns.find((x) => x.why?.code === "source" && (x.values?.length ?? 0) > 1);
    openUnder(e, [
      { label: t("swHoldsCol"), checked: name === "#holds", run: () => set("#holds") },
      ...(cols.has("#pareto") ? [{ label: t("swParetoCol"), checked: name === "#pareto", run: () => set("#pareto") }] : []),
      ...(cols.has("#partial") ? [{ label: t("swPartialCol"), checked: name === "#partial", run: () => set("#partial") }] : []),
      ...(cols.has("#robustHolds") ? [{ label: t("swRobustHoldsCol"), checked: name === "#robustHolds", run: () => set("#robustHolds") }] : []),
      ...(cols.has("#group") ? [{ label: t("swGroupsCol"), checked: name === "#group", run: () => set("#group") }] : []),
      ...(roundsOf(study).length > 1 ? [{ label: t("sfColourRound"), checked: name === "round", run: () => set("round", "runs") }] : []),
      ...(from ? [{ label: t("sfColourTable"), checked: name === from.name, run: () => set(from.name, cols.has(from.name) ? v.mode : "runs") }] : []),
      { label: t("swColourNone"), checked: !name, run: () => set(null) },
      { label: t("swColourByAxisHint"), disabled: true, run: () => {} },
    ]);
  };
  let key: React.ReactNode;
  if (!c) key = <span className="hint">{t("swColourNone")}</span>;
  else if (flag) key = <><span style={{ color: HOLDS }}>■</span> {name === "#holds" ? t("swHolds") : name === "#pareto" ? t("swParetoCol") : name === "#robustHolds" ? t("swRobustHoldsCol") : t("swPartialCol")}
    <span style={{ color: FAILS }}>■</span> {t("swOthers")}</>;
  else if (c.kind === "num") {
    const sc = makeScale(c, scaleOf(study, c.name, c) === "log" ? "log" : "linear");
    const ends = [sc.inv(0), sc.inv(1)];
    key = <>{colLabel(t, study, c.name)} <span className="hint">{fmtValue(ends[0])}</span><span className="sw-ramp" style={{ background: rampCss }} /><span className="hint">{fmtValue(ends[1])}</span></>;
  } else key = <>{colLabel(t, study, c.name)} <span className="hint">· {t("swDistinct", { n: c.labels?.length ?? 0 })}</span></>;
  return (
    <button className="sw-colour-key" onClick={menu} title={t("swColourKeyHint")} aria-label={t("swColourBy")}>
      <span className="hint">{t("swColourBy")}:</span> {key}
    </button>
  );
}
