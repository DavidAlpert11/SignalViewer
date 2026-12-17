/* IV5 / IV4: two runs of one system compared - What changed's mode *where they parted* opened with A and B (IV4's Join
   offer "Two runs of one system" calls openWhereTheyParted; so do the head's What changed?, Ctrl+K and the example's
   guided line), and its answer put on the plots: a row in one click, the first N. */
import { api, type DivergenceResult, type PartedSignal } from "./api";
import { translate } from "./i18n";
import { activeTab, colorLines, newPlotSignal, rangeKey, uid, useApp, type Plot, type PlotSignal, type Tab, type Workspace } from "./store";
import { openParted } from "./investigation";
import { partedDefaults } from "./parted";
import { announceMade } from "./derivedOps";
import { showPlotsBeside } from "./components/rail";

/** Open *where they parted* with A and B preset (run ids: one file, or a joined recording's runIds) - absent or not
 *  open: the first two runs that share no file. Returns false when fewer than two runs are open (nothing opened). */
export function openWhereTheyParted(runIdsA?: string[], runIdsB?: string[]): boolean {
  const st = useApp.getState();
  const settings = partedDefaults(st.runs, runIdsA, runIdsB, st.ws.linkSet);
  if (!settings) return false;
  openParted({ settings });
  return true;
}

const bare = (name: string) => name.replace(/\s*\[[^\]]*\]$/, "").trim();
/** a made signal's name: no "/" (an id's separator) and no "." (a group) - as quickOps names its results */
const safe = (s: string) => s.replace(/\//g, "∕").replace(/\./g, "·");

/** A on B's clock: A's time = B's time + shift, so its line is drawn `shift` earlier. */
function lineOf(id: string, ws: Workspace, shift: number): PlotSignal {
  return { ...newPlotSignal(id, ws), ...(shift ? { tOffset: -shift } : {}) };
}

/** A tab of these plots (one commit: one Undo), shown on [lo, hi] with cursor 1 at `at`; the plots come beside the
 *  answer when it fills the stage. */
function showTab(name: string, plots: (ws: Workspace) => Plot[], lo: number, hi: number, at: number) {
  useApp.getState().commit((w) => {
    const ps = plots(w);
    for (const p of ps) colorLines(p, useApp.getState().runs, w);
    const tab: Tab = { id: uid("t"), name, rows: ps.length, cols: 1, plots: ps, active: 0, linkX: true };
    w.tabs.push(tab); w.activeTab = tab.id;
    return w;
  });
  const s = useApp.getState(), tb = activeTab(s.ws);
  useApp.setState({ ranges: { ...s.ranges, ...Object.fromEntries(tb.plots.map((p) => [rangeKey(tb, p), [lo, hi] as [number, number]])) },
    cursor: { ...s.cursor, on: true, dual: false, t1: at, t2: null, active: 1 } });
  showPlotsBeside();
}

/** How far around a parting the plots show: a share of the range, wider for an uncertain time, a few samples at least. */
function around(x: PartedSignal, r: DivergenceResult): number {
  const L = r.range.t1 - r.range.t0;
  return Math.max(L * 0.08, 3 * (x.tUncertainty ?? 0), x.rate ? 10 / x.rate : 0, 1e-6);
}

/** A ranked row in one click: A and B together, and A − B (the quick operation Subtract - read on B's clock when the
 *  runs were lined up with a shift), zoomed around the parting with cursor 1 on it - one Undo (the tab); the made
 *  difference has its own Undo in the message, as every quick operation's. */
export async function plotPartedRow(x: PartedSignal, r: DivergenceResult) {
  const L = useApp.getState().lang;
  const shift = r.shift || 0;
  const n = bare(x.name);
  const name = safe(`${n} A − B`);
  const made = Math.abs(shift) < 1e-12
    ? await api.createDerived("sub", [x.idA, x.idB], {}, name, "auto")
    // A at B's time t is A at t + shift: shift(A, -shift) on B's samples
    : await api.createDerived("expr", [x.idB, x.idA], { expr: `shift(v1, ${-shift}) - v0`, alignment: "linear" }, name, "auto");
  useApp.setState({ runs: made.runs });
  const t = x.t ?? r.range.t0, h = around(x, r);
  showTab(`${translate(L, "pvTabName")} · ${n}`, (w) => [
    { id: uid("p"), title: n, signals: [lineOf(x.idA, w, shift), newPlotSignal(x.idB, w)] },
    { id: uid("p"), title: made.name, signals: [newPlotSignal(made.id, w)] },
  ], t - h, t + h, t);
  announceMade([made.id]);
}

/** *Plot the first N*: a plot per signal, A over B, from before the first parting to after the last of them. */
export function plotPartedTop(xs: PartedSignal[], r: DivergenceResult) {
  if (!xs.length) return;
  const L = useApp.getState().lang;
  const shift = r.shift || 0;
  const ts = xs.map((x) => x.t ?? r.range.t0), h = Math.max(...xs.map((x) => around(x, r)));
  showTab(translate(L, "pvTabName"), (w) => xs.map((x) => (
    { id: uid("p"), title: bare(x.name), signals: [lineOf(x.idA, w, shift), newPlotSignal(x.idB, w)] })),
  Math.max(r.range.t0, Math.min(...ts) - h), Math.min(r.range.t1, Math.max(...ts) + h), Math.min(...ts));
}
