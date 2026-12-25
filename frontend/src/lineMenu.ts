/* DS2 (the discoverability audit's design (a), owner 2026-12-16: "no hidden abilities"): a legend chip's right-click in
   named groups, at most 12 rows a user can click - the selection's operations first (or one greyed row that says how
   to get them), Find ▸, this line, its place, change / create, Remove (all the selected ones when several are). The
   parts are also the second lists of the registry's commands (commands.ts: line-moveto, line-display...), so Ctrl+K and
   the menu run the same code. Every item names its command (`cmd`). */
import { translate, type TKey } from "./i18n";
import { actions, activeTab, colorLines, comparesRecordings, coveredCells, plotHasContent, signalName, useApp, type MenuItem, type Plot } from "./store";
import { labelsOf } from "./values";
import { clickable, flatSub } from "./menuRows";
import { quickOpItems } from "./quickOps";
import { findMenu } from "./findOnLine";
import { laneMenuItems } from "./lanes";
import { fxMenuItems } from "./fxActions";
import { createSignalItem } from "./createSignalMenu";
import { sameFrom } from "./peers";
import { listRecordings, recordingsOf } from "./recordings";

/** The most rows a menu shows a user (headings and separators are not counted); the rest go into named submenus. */
export const MENU_ROWS = 12;

const st = () => useApp.getState();
const tr = (k: TKey, p?: Record<string, string | number>) => translate(st().lang, k, p);
const sep = (): MenuItem => ({ label: "", run: () => {}, sep: true });
const head = (label: string): MenuItem => ({ label, run: () => {}, heading: true });

const plotOf = (plotId: string): { plot: Plot; tabId: string } | null => {
  for (const tb of st().ws.tabs) { const p = tb.plots.find((x) => x.id === plotId); if (p) return { plot: p, tabId: tb.id }; }
  return null;
};

/** The other plots a line can go to, named "Tab · Plot r,c" (any tab). */
export function otherPlotsOf(plotId: string): { p: Plot; label: string }[] {
  return st().ws.tabs.flatMap((tb, n) => {
    const cov = coveredCells(tb);
    return tb.plots.map((p, k) => ({ tb, n, p, k })).filter(({ k, p }) => !cov.has(k) && p.id !== plotId)
      .map(({ tb: t, n: i, p, k }) => ({ p, label: `${t.name || `${tr("tab")} ${i + 1}`} · ${p.title || tr("plotCell", { r: Math.floor(k / Math.max(1, t.cols)) + 1, c: (k % Math.max(1, t.cols)) + 1 })}`
        + (plotHasContent(p) ? "" : ` (${tr("plotEmpty")})`) }));
  });
}

/** Move to ▸ / Copy to ▸: up / down in the legend (move), the other plots, + New plot (beside this one). */
export function moveItems(plotId: string, sig: string, copy: boolean): MenuItem[] {
  const pl = plotOf(plotId)?.plot;
  if (!pl) return [];
  const i = pl.signals.findIndex((x) => x.sig === sig);
  const cmd = copy ? "line-copyto" : "line-moveto";
  const targets = otherPlotsOf(plotId);
  return [
    ...(!copy && pl.signals.length > 1 ? [head(tr("mnOrder")),
      { cmd: "line-up", label: tr("moveUp"), run: () => actions.moveSignal(plotId, sig, -1), disabled: i === 0 },
      { cmd: "line-down", label: tr("moveDown"), run: () => actions.moveSignal(plotId, sig, 1), disabled: i === pl.signals.length - 1 },
      sep()] : []),
    ...targets.map(({ p, label }): MenuItem => ({ cmd, label, run: () => actions.dropSignal(plotId, sig, p.id, null, copy),
      disabled: p.signals.some((x) => x.sig === sig) })),
    ...(targets.length ? [sep()] : []),
    // LY4: + New plot (beside this one) - also when there is no other plot
    { cmd: "line-tonewplot", label: `+ ${tr("ly4NewPlot")}`, run: () => { actions.lineToNewPlot(plotId, sig, copy); } },
  ];
}

/** ANB F13: B's line beside A's in this plot (the selected chips: all of them) - one Undo, coloured by recording. */
export function sameFromItem(plotId: string, ids: string[]): MenuItem | null {
  const pl = plotOf(plotId)?.plot;
  if (!pl) return null;
  const from = sameFrom(st().runs, ids, pl.signals.map((x) => x.sig));
  return from.length ? { cmd: "line-samefrom", label: ids.length > 1 ? tr("anbSameFromMany", { n: ids.length }) : tr("anbSameFrom"), run: () => {},
    items: from.map(({ rec, pairs }): MenuItem => ({ cmd: "line-samefrom", label: `${rec.tag ? `${rec.tag} · ` : ""}${rec.label}`, run: () => actions.addSameFrom(plotId, pairs) })) } : null;
}

/** MR3: the recordings of a plot's lines, and *Highlight one recording* (UI only) - two or more recordings, a time plot. */
export function highlightItems(plotId: string): MenuItem[] {
  const pl = plotOf(plotId)?.plot;
  if (!pl || (pl.mode ?? "time") !== "time") return [];
  const runs = st().runs;
  const recs = recordingsOf(runs, pl.signals.filter((s) => !s.state).map((s) => s.sig));
  if (recs.length < 2) return [];
  const hl = st().highlightRec[plotId];
  const setHl = (r: string | null) => { const { [plotId]: _, ...rest } = st().highlightRec; useApp.setState({ highlightRec: r ? { ...rest, [plotId]: r } : rest }); };
  return [
    { cmd: "plot-highlight", label: tr("mrcHighlightNone"), checked: !hl, run: () => setHl(null) },
    ...listRecordings(runs).filter((r) => recs.includes(r.id)).map((r): MenuItem => ({ cmd: "plot-highlight", label: `${r.tag} · ${r.label}`, checked: hl === r.id, run: () => setHl(r.id) })),
  ];
}

/** *Colour by recording* of a plot, by hand: lines of two or more recordings of which no signal is there twice (else the
 *  plot is coloured so by itself, and there is nothing to turn on). */
export function byRecordingItem(plotId: string): MenuItem[] {
  const pl = plotOf(plotId)?.plot, runs = st().runs;
  if (!pl || recordingsOf(runs, pl.signals.filter((s) => !s.state).map((s) => s.sig)).length < 2) return [];
  if (!pl.byRecording && comparesRecordings(pl, runs)) return [];
  return [{ cmd: "plot-byrec", label: tr("mrcByRecItem"), checked: !!pl.byRecording, run: () => toggleByRecording(plotId) }];
}
export function toggleByRecording(plotId: string) {
  st().commit((ws) => {
    const p = ws.tabs.flatMap((t) => t.plots).find((x) => x.id === plotId);
    if (p) { if (p.byRecording) delete p.byRecording; else p.byRecording = true; colorLines(p, st().runs, ws); }
    return ws;
  });
}

/** Display ▸ of a line: line / state lane, the right axis, as X, where its lane is shown, one recording highlighted. */
export function displayItems(plotId: string, sig: string): MenuItem[] {
  const pl = plotOf(plotId)?.plot;
  const ps = pl?.signals.find((x) => x.sig === sig);
  if (!pl || !ps) return [];
  const runs = st().runs;
  const lane = ps.state || labelsOf(runs, sig) || runs.some((r) => r.signals.some((x) => x.id === sig && x.discrete));
  const hl = highlightItems(plotId);
  return [
    { cmd: "line-states", label: tr(ps.state ? "mnAsLine" : "mnAsStates"), run: () => actions.updateSignal(plotId, sig, { state: !ps.state }) },
    // T47: a second value axis for a signal in other units (or another range)
    ...((pl.mode ?? "time") === "time" && !ps.state ? [{ cmd: "line-axis", label: tr(ps.axis === "right" ? "mnLeftAxis" : "mnRightAxis"),
      run: () => actions.updateSignal(plotId, sig, { axis: ps.axis === "right" ? undefined : "right" }) }] : []),
    { cmd: "line-asx", label: tr("useAsX"), run: () => actions.setAsX(plotId, sig) },
    // where the lane is shown (this plot / the tab / every tab) and "always a state" - lanes.ts
    ...(lane ? [sep(), head(tr("mnLaneWhere")), ...laneMenuItems(plotId, sig).map((x) => ({ ...x, cmd: "line-lane" }))] : []),
    ...(hl.length ? [sep(), head(tr("mrcHighlight")), ...hl] : []),
  ];
}

/** Change or create ▸ - the change of the signal(s), the ƒ of the line(s) (fxActions.ts), Create signal's items. */
export function changeItems(plotId: string, ids: string[]): MenuItem[] {
  const create = createSignalItem(ids.length > 1 ? ids : ids[0], plotId);
  return [
    { cmd: "line-change", label: ids.length > 1 ? tr("tfEditMany", { n: ids.length }) : tr("tfEdit"),
      run: () => useApp.setState({ transformTargets: ids }) },
    ...flatSub(fxMenuItems(ids)),
    head(create.label), ...(create.items ?? []).map((x) => ({ ...x, cmd: x.cmd ?? "line-create" })),
  ];
}

/** The selected lines (Ctrl+clicked chips) when this one is among them - else just this one. */
export function pickedWith(plotId: string, sig: string): { plotId: string; sig: string }[] {
  const multi = st().multi;
  return multi.length > 1 && multi.some((m) => m.sig === sig && m.plotId === plotId) ? multi : [{ plotId, sig }];
}

/** A legend chip's right-click. */
export function lineMenuItems(plotId: string, sig: string): MenuItem[] {
  const found = plotOf(plotId);
  if (!found) return [];
  const pl = found.plot;
  const lines = pickedWith(plotId, sig);
  const ids = Array.from(new Set(lines.map((l) => l.sig)));
  const many = ids.length > 1;
  const same = sameFromItem(plotId, many ? pl.signals.filter((x) => ids.includes(x.sig)).map((x) => x.sig) : [sig]);
  const rest: MenuItem[] = [
    // ANA F7: Find ▸ on this line - a condition from it (above / below the cursor's value, rises, changes, missing)
    ...((pl.mode ?? "time") === "time" ? [{ ...findMenu(plotId, sig), cmd: "line-find" }] : []),
    head(tr("mnThisLine")),
    { cmd: "line-props", label: tr("mnProps"), run: () => useApp.setState({ selected: { plotId, sig }, inspectorOpen: true }) },
    { cmd: "line-display", label: tr("mnDisplay"), run: () => {}, items: displayItems(plotId, sig) },
    head(tr("mnPlace")),
    { cmd: "line-moveto", label: tr("sigMoveTo"), run: () => {}, items: moveItems(plotId, sig, false) },
    { cmd: "line-copyto", label: tr("sigCopyTo"), run: () => {}, items: moveItems(plotId, sig, true) },
    ...(same ? [same] : []),
    head(tr("mnChange")),
    { cmd: "line-change", label: tr("mnChangeCreate"), run: () => {}, items: changeItems(plotId, ids) },
    // several selected: Remove takes all of them (one Undo), and says so
    { cmd: "line-remove", label: many ? tr("mnRemoveN", { n: lines.length }) : tr("remove"), danger: true, keys: "Del",
      run: () => (many ? actions.removeSignals(lines) : actions.removeSignal(plotId, sig)) },
  ];
  // MR10: the selected chips' quick operations first, as many as fit; with one chip a greyed row says how to get them
  const room = MENU_ROWS - clickable(rest).length;
  const ops: MenuItem[] = many && ids.includes(sig) ? quickOpItems(ids, plotId, room)
    : pl.signals.length > 1 ? [{ cmd: "sel-sub", label: tr("mnOpsTeach"), why: tr("mnOpsTeachWhy"), disabled: true, run: () => {} }, sep()] : [];
  return [...ops, ...rest];
}

/** The name of a signal in a menu's title (no unit). */
export const lineTitle = (sig: string) => signalName(st().runs, sig, false);
export const activePlotId = () => { const tb = activeTab(st().ws); return tb?.plots[tb.active ?? 0]?.id ?? null; };
