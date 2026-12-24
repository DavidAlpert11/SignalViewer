/* What to run next: new parameter sets, each with its reason - the edge between holding and
   failing, near the best, where scenarios disagree, the emptiest corners, what is missing, and
   whether the best sets are robust - on every map and as a list, written out as a run list.
   Only the parameters to explore move (S06: all of them, those on the maps, or chosen); the others
   stay at the values of the set a suggestion starts from. The choices and the last answer are kept
   with the study (and go into the report). Nothing runs from here. */
import { useState } from "react";
import { onStudy } from "../../sweeps/keptStudies";
import { pickPath } from "../../store";
import { useT, type TKey } from "../../i18n";
import { openMenu } from "../Overlays";
import { sweepApi, type SuggestKind } from "../../sweeps/api";
import type { NextRuns } from "../../sweeps/model";
import { useSweeps, wireQuestion, type Study } from "../../sweeps/state";
import { notify, notifyError } from "../../sweeps/notify";
import { activeParams, mapList } from "../../sweeps/view";
import ColumnPicker from "./ColumnPicker";
import RerunList from "./RerunList";
import MapsView from "./MapView";
import { KINDS, MARK, stamp } from "../../sweeps/next";
import { copyText } from "../../errorReport";
import { isUnsaved, loopAction, useStudyPanel } from "../../sweeps/studyStore";
import { askClean } from "../../sweeps/askClean";
import { saveStudyDialog } from "./StudyPanel";
import { usePool } from "../../sweeps/pool";

const DEFAULT_KINDS: SuggestKind[] = ["edge", "best", "disagree", "missing"];
/** the run list's formats: a file name's ending, its name in the menu */
const FORMATS: [string, TKey][] = [[".csv", "swFmtCsv"], [".tsv", "swFmtTsv"], [".json", "swFmtJson"], [".m", "swFmtMatlab"], [".py", "swFmtPython"]];

/** What the suggestions answered: the question and the parameters explored. */
const keyOf = (s: Study, focus: string[] | null) => JSON.stringify([wireQuestion(s), focus]);

/** The proposal's state and actions, shared by its settings (side) and its answer (the map and the list) - EV0e:
 *  in a study's Next runs the two are apart (the settings in *The next round*, the answer in the Map tab). */
function useNext(study: Study) {
  const t = useT();
  const next = study.view.next ?? {};
  const setNext = (p: Partial<NextRuns>) => useSweeps.getState().setView({ next: { ...(useSweeps.getState().studies[useSweeps.getState().active]?.view.next ?? {}), ...p } });
  const params = activeParams(study);
  const focus = next.focus?.filter((p) => params.includes(p));
  const exploring = focus?.length ? focus : params;
  const robustSet = Object.keys(study.question.robust ?? {}).length > 0;
  const kinds = ((next.kinds as SuggestKind[] | undefined) ?? DEFAULT_KINDS).filter((k) => k !== "robust" || robustSet);
  const split = next.split ?? "equal";
  // manual: each kind's number (missing: an equal share of the budget); their sum is the budget
  const budget0 = next.budget ?? 40;
  const shares = Object.fromEntries(kinds.map((k) => [k, next.shares?.[k] ?? Math.floor(budget0 / Math.max(1, kinds.length))]));
  const sharesSum = Object.values(shares).reduce((a, b) => a + b, 0);
  const budget = split === "manual" ? Math.max(1, sharesSum) : budget0;
  const res = next.result;
  const [busy, setBusy] = useState(false);
  // the runs a set costs: a study's sets run as its Scenarios choice says (SC: every scenario, chosen, sampled); a table
  // alone's run list crosses every combination of the table
  const tableCombos = study.answer?.counts.combos ?? 1;
  const panel = useSweeps((x) => (onStudy(x) && !x.common.demo ? x.common.study : null));
  const panelPath = useSweeps((x) => (onStudy(x) ? x.common.path : ""));
  const { pool } = usePool(panel, panelPath);
  const combos = pool?.scenarios?.per_point ?? tableCombos;
  const onMaps = [...new Set(mapList(study).flatMap((m) => [m.x, m.y]))];
  const run = async () => {
    setBusy(true);
    const f = focus?.length && focus.length < params.length ? focus : null;
    try {
      const r = await sweepApi.suggest(study.tableId, wireQuestion(study), kinds, budget, f, split, split === "manual" ? shares : undefined,
        onStudy(useSweeps.getState()) ? useStudyPanel.getState().path : null);
      setNext({ result: { ...r, at: stamp(), focus: f, key: keyOf(study, f) } });
      useSweeps.getState().journal("suggest", { n: r.suggestions.length });
    } catch (e) { notifyError(e); }
    setBusy(false);
  };
  // the run list (every set x every combination) or the sets alone, in the format chosen (S17)
  const exportList = async (ext: string, combos: boolean) => {
    if (!res) return;
    const name = `${combos ? "next_runs" : "next_sets"}${ext}`;
    const p = await pickPath({ mode: "save", title: t("swNextExport"), exts: [ext], defaultName: name });
    if (!p) return;
    try {
      const r = await sweepApi.suggestExport(study.tableId, wireQuestion(study), res.suggestions.map((s) => s.params), p, combos);
      setNext({ exported: r.path });
      notify(t("swExported", { n: r.rows, path: r.path }));
      useSweeps.getState().journal("export", { path: r.path, n: r.rows });
    } catch (e) { notifyError(e); }
  };
  const exportMenu = (e: React.MouseEvent) => {
    const r = (e.currentTarget as HTMLElement).getBoundingClientRect();
    const formats = (combos: boolean) => FORMATS.map(([ext, key]) => ({ label: t(key), run: () => { exportList(ext, combos); } }));
    const n = res?.suggestions.length ?? 0;
    openMenu({ clientX: r.left, clientY: r.bottom + 4, preventDefault() {}, stopPropagation() {} } as React.MouseEvent, [
      { label: t("swNextRunList", { n: (n * tableCombos).toLocaleString() }), run: () => {}, items: formats(true) },
      { label: t("swNextSetsAlone", { n }), run: () => {}, items: formats(false) },
      { label: t("swNextCopy"), run: () => copySets() },
    ]);
  };
  // the sets as a table to paste into a spreadsheet (tab-separated)
  const copySets = () => {
    if (!res?.suggestions.length) return;
    const cols = Object.keys(res.suggestions[0].params);
    const text = [cols.join("\t"), ...res.suggestions.map((s) => cols.map((c) => s.params[c] ?? "").join("\t"))].join("\n");
    void copyText(text).then((ok) => ok ? notify(t("swNextCopied", { n: res.suggestions.length })) : notifyError(new Error(t("copyTextFailed"))));
  };
  // compact (S17): a parameter with one value in every suggestion is said once, above the table
  const [everyCol, setEveryCol] = useState(false);
  const allCols = Object.keys(res?.suggestions[0]?.params ?? {});
  const same = res && res.suggestions.length > 1 ? allCols.filter((c) => res.suggestions.every((s) => s.params[c] === res.suggestions[0].params[c])) : [];
  const shownCols = everyCol ? allCols : allCols.filter((c) => !same.includes(c));
  const stale = !!res && res.key !== undefined && res.key !== keyOf(study, res.focus);
  const marks = (res?.suggestions ?? []).map((s) => ({ params: s.params, kind: s.kind, param: s.param }));
  return { t, next, setNext, params, focus, exploring, robustSet, kinds, split, shares, sharesSum, budget, res, busy, run, combos, onMaps,
    exportMenu, same, shownCols, everyCol, setEveryCol, stale, marks };
}

/** `extra`: what follows the proposal in the side column (the Next runs step's *Run from the app*, §7a); `lead`: what
 *  comes before it (SF1: the loop's goal while it is missing). A table opened alone. */
export default function NextRunsView({ study, extra, lead }: { study: Study; extra?: React.ReactNode; lead?: React.ReactNode }) {
  return (
    <div className="sw-next">
      <div className="sw-next-side">
        {lead}
        <ProposeSide study={study} />
        {extra}
      </div>
      <div className="sw-next-main"><ProposeMain study={study} /></div>
    </div>
  );
}

/** The suggested runs' settings: the re-run list, what to explore, the budget, the kinds and Suggest. */
export function ProposeSide({ study }: { study: Study }) {
  const { t, setNext, params, exploring, robustSet, kinds, split, shares, sharesSum, budget, res, busy, run, combos, onMaps } = useNext(study);
  return (
    <section className="sw-propose" aria-label={t("nxPropose")}>
      {/* CC3: the explanations as tooltips - the words left on screen are the ones acted on (counts, budget) */}
      <h3 className="sw-run-title" title={t("nxProposeHint")}>{t("nxPropose")}</h3>
      <RerunList study={study} />
      <h3>{t("swSuggestedRuns")}</h3>
      <div className="sw-field" title={t("swExploreHint")}>{t("swExplore")}
        <ColumnPicker options={params.map((p) => ({ id: p, label: p, group: t("swRoleParam") }))} value={exploring}
          onChange={(ids) => setNext({ focus: ids.length && ids.length < params.length ? ids : undefined })}
          presets={[{ label: t("swExploreAll"), ids: params }, ...(onMaps.length ? [{ label: t("swExploreMaps"), ids: onMaps }] : [])]}
          label={exploring.length === params.length ? t("swExploreAllN", { n: params.length }) : t("swExploreN", { n: exploring.length, of: params.length })} />
      </div>
      <label className="sw-row">{t("swBudget")}
        <input type="number" min={1} max={2000} value={budget} disabled={split === "manual"} title={split === "manual" ? t("swSplitManualHint", { n: sharesSum, b: budget }) : undefined}
          onChange={(e) => setNext({ budget: Math.max(1, Number(e.target.value) || 1) })} style={{ width: 70 }} />
      </label>
      <span className="hint">{t("swBudgetUpTo", { n: budget, c: combos.toLocaleString(), r: (budget * combos).toLocaleString() })}</span>
      {KINDS.map(({ k, title, hint }) => {
        const off = k === "robust" && !robustSet;
        return (
          <label key={k} className={`sw-kind${off ? " off" : ""}`} title={off ? t("swNextRobustOff") : t(hint)}>
            <input type="checkbox" disabled={off} checked={kinds.includes(k)}
              onChange={(e) => setNext({ kinds: e.target.checked ? [...kinds, k] : kinds.filter((x) => x !== k) })} />
            {split === "manual" && kinds.includes(k) && (
              <input type="number" min={0} max={2000} className="sw-share" aria-label={t("swShareOf", { k: t(title) })} value={shares[k] ?? 0}
                onClick={(e) => e.preventDefault()}
                onChange={(e) => setNext({ shares: { ...shares, [k]: Math.max(0, Number(e.target.value) || 0) } })} />)}
            <span><b className={`sw-mark-${k}`}>{MARK[k]} {t(title)}</b>
              {res && res.available[k] !== undefined && <span className="hint"> · {t("swFoundTaken", { f: res.available[k], n: res.taken?.[k] ?? 0 })}</span>}
              {off && <><br /><span className="hint">{t("swNextRobustOff")}</span></>}</span>
          </label>
        );
      })}
      <label className="sw-row" title={t(split === "equal" ? "swBudgetShare" : split === "proportional" ? "swSplitPropHint" : "swSplitManualHint", { n: sharesSum, b: budget })}>{t("swSplit")}
        <select value={split} aria-label={t("swSplit")} onChange={(e) => setNext({ split: e.target.value as typeof split })}>
          <option value="equal">{t("swSplitEqual")}</option><option value="proportional">{t("swSplitProp")}</option><option value="manual">{t("swSplitManual")}</option>
        </select></label>
      {split === "manual" && <span className="hint">{t("swSplitManualHint", { n: sharesSum, b: budget })}</span>}
  
      <button className="btn primary" disabled={busy || !kinds.length} onClick={run}>{t("swSuggest")}</button>
    </section>
  );
}

/** The suggested runs on the maps and as a list (exported to run outside). */
export function ProposeMain({ study }: { study: Study }) {
  const { t, res, run, combos, exportMenu, same, shownCols, everyCol, setEveryCol, stale, marks } = useNext(study);
  // the owner (2026-12-14: "how do I take THIS suggestion, not the algorithm above it"): in a study run from the app,
  // the sets listed here are the next round as they are (the strategy chosen above is not asked this time)
  const runsHere = useSweeps((s) => onStudy(s) && !s.common.demo && !!s.common.study?.launcher?.submit?.length);
  const running = useStudyPanel((s) => !!s.loopProgress?.running);
  const sendThese = async () => {
    if (!res?.suggestions.length) return;
    if (isUnsaved() || !useStudyPanel.getState().path) { if (!(await saveStudyDialog(t))) return; }
    let clean: boolean | null | undefined;
    try { clean = await askClean(t, true); } catch (e) { notifyError(e); return; }
    if (clean === null) return;
    try {
      await loopAction("next", clean ?? undefined, { manual: { sets: res.suggestions.map((x) => x.params) } });
      if (!useStudyPanel.getState().error) notify(t("swNextSent", { n: res.suggestions.length }));
    } catch (e) { notifyError(e); }
  };
  return (
    <>
    {stale && <div className="sw-banner" role="status">{t("swNextStale")}<button className="btn primary" onClick={run}>{t("swSuggest")}</button></div>}
    <MapsView study={study} marks={marks} />
    {res && (
      <>
        <div className="sw-row"><b>{t("swSuggested", { n: res.suggestions.length })}</b>
          <span className="hint">= {t("swRunsOf", { n: res.suggestions.length, c: combos.toLocaleString(), r: (res.suggestions.length * combos).toLocaleString() })}</span>
          {res.budget !== undefined && res.suggestions.length < res.budget &&
            <span className="hint sw-fewer">{t("swFewerFound", { n: res.suggestions.length, b: res.budget })}</span>}
          {res.focus && <span className="hint">{t("swExploredOnly", { list: res.focus.join(", ") })}</span>}
          <button className="btn outline" disabled={!res.suggestions.length} onClick={exportMenu}>{t("swNextExport")} ▾</button>
          {runsHere && <button className="btn primary sw-next-send" disabled={!res.suggestions.length || running || stale} title={t(stale ? "swNextStale" : "swNextSendHint")}
            onClick={() => { void sendThese(); }}>{t("swNextSend", { n: res.suggestions.length })}</button>}</div>
        {same.length > 0 && <p className="hint sw-next-same">
          {t("swSameInAll", { n: res.suggestions.length })} <b>{same.map((c) => `${c} = ${res.suggestions[0].params[c] ?? "–"}`).join(", ")}</b>
          {" · "}<button className="linklike" onClick={() => setEveryCol(!everyCol)}>{t(everyCol ? "swNextCompact" : "swNextEveryCol")}</button></p>}
        <div className="sw-table-wrap">
          <table className="sw-table">
            <thead><tr><th>{t("swWhyCol")}</th>{shownCols.map((c) => <th key={c}>{c}</th>)}</tr></thead>
            <tbody>{res.suggestions.map((s, i) => (
              <tr key={i}><td className={`sw-mark-${s.kind}`}>{MARK[s.kind]} {t(KINDS.find((k) => k.k === s.kind)?.title ?? "swNextGaps")}{s.param ? ` · ${s.param}` : ""}</td>
                {shownCols.map((c) => { const v = s.params[c]; return <td key={c} className={`${typeof v === "number" ? "num" : ""}${s.param === c ? " sw-moved" : ""}`}>{v === null || v === undefined ? "–" : String(v)}</td>; })}</tr>
            ))}</tbody>
          </table>
        </div>
      </>
    )}
    </>
  );
}
