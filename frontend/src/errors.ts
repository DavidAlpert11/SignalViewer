/* The error between the two lines of a plot - a flight computer's X against the true X - and the same
   for every plot of the tab that holds two lines: one derived signal each (second line − first, made
   once and reused), all of them in a new tab, a plot per axis titled with its RMS, mean and largest
   error over the run. */
import { api } from "./api";
import { momentText } from "./moment";
import { translate } from "./i18n";
import { findDerived } from "./peers";
import { wrapFor } from "./similar";
import { record } from "./investigation";
import { quatAngles } from "./quickOps";
import { activeTab, colorLines, newPlotSignal, signalName, uid, useApp, type Plot, type Tab } from "./store";

/** The plot's two lines over time (states left out), or null when it has not exactly two. */
export function twoLines(p: Plot): [string, string] | null {
  if ((p.mode ?? "time") !== "time") return null;
  const lines = p.signals.filter((s) => !s.state);
  return lines.length === 2 ? [lines[0].sig, lines[1].sig] : null;
}

/** Plots of the active tab with exactly two lines. */
export function plotsWithTwoLines(): Plot[] {
  return activeTab(useApp.getState().ws).plots.filter((p) => twoLines(p));
}

const g = (x: number) => Number(x.toPrecision(3)).toString();

export async function errorsOf(plots: Plot[]) {
  const st = useApp.getState();
  const L = st.lang;
  const pairs = plots.map(twoLines).filter((x): x is [string, string] => !!x);
  if (!pairs.length) return;
  const made: { id: string; a: string; b: string; wrap?: 360 | "2pi" }[] = [];
  try {
    for (const [a, b] of pairs) {
      // L9: two angles - the error wrapped to ±180° (359° vs 1° is 2°, not 358°); the same rule as Compare with similar
      const wrap = await wrapFor(useApp.getState().runs, b);
      const params = wrap ? { wrap } : {};
      let id = findDerived(useApp.getState().runs, "sub", params, [b, a]);
      if (!id) {
        const r = await api.createDerived("sub", [b, a], params);
        useApp.setState({ runs: r.runs });
        id = r.id;
      }
      made.push({ id, a, b, wrap });
    }
  } catch (err) {
    st.toast({ kind: "error", text: String((err as Error).message) });
    if (!made.length) return;
  }
  // RMS, mean and the largest error where both have data - and the flight mode (the file's phase
  // signal, as the strip shows it) where they part ways most
  type Seg = Awaited<ReturnType<typeof api.errorSegments>>;
  const seg: Record<string, Seg> = {};
  const phaseOf: Record<string, string | null> = {};
  for (const m of made) {
    const rid = m.b.slice(0, m.b.indexOf("/"));
    if (!(rid in phaseOf)) { try { phaseOf[rid] = (await api.overview(rid, [])).phaseSignal; } catch { phaseOf[rid] = null; } }
    const ph = phaseOf[rid];
    try { seg[m.id] = await api.errorSegments(m.b, m.a, ph ? `${rid}/${ph}` : null, "linear", m.wrap); }
    catch { try { seg[m.id] = await api.errorSegments(m.b, m.a, null, "linear", m.wrap); } catch { /* a title without numbers */ } }
  }
  const runs = useApp.getState().runs;
  const title = (m: { id: string; a: string; b: string }) => {
    const name = `${signalName(runs, m.b)} − ${signalName(runs, m.a)}`;
    const tot = seg[m.id]?.total;
    if (!tot || !tot.n || tot.rms === undefined) return name;
    let text = translate(L, "pairErrTitle", { name, rms: g(tot.rms), mean: g(tot.mean ?? 0), max: g(tot.maxAbs ?? 0), at: momentText(tot.tMaxAbs ?? 0, L, 3) });
    // per mode (its stretches together): named only when it stands out - 1.5 x the next one
    const by = new Map<string, { n: number; ss: number }>();
    for (const r of seg[m.id]?.rows ?? []) {
      if (!r.n || r.rms === undefined) continue;
      const k = r.label ?? String(r.value), e = by.get(k) ?? { n: 0, ss: 0 };
      e.n += r.n; e.ss += r.n * r.rms * r.rms; by.set(k, e);
    }
    const modes = [...by.entries()].map(([k, e]) => ({ k, rms: Math.sqrt(e.ss / e.n) })).sort((p, q) => q.rms - p.rms);
    if (modes.length > 1 && modes[0].rms >= 1.5 * modes[1].rms)
      text += translate(L, "pairErrWorstPhase", { phase: modes[0].k, rms: g(modes[0].rms) });
    return text;
  };
  useApp.getState().commit((ws) => {
    // MR1: each error line the colour of its name, as every other line (the one colour rule)
    const plotsOut: Plot[] = made.map((m) => ({ id: uid("p"), title: title(m), signals: [newPlotSignal(m.id, ws)] }));
    for (const p of plotsOut) colorLines(p, useApp.getState().runs, ws);
    const tab: Tab = { id: uid("t"), name: translate(L, "pairErrTabName"), rows: plotsOut.length, cols: 1, plots: plotsOut, active: 0, linkX: true };
    ws.tabs.push(tab); ws.activeTab = tab.id;
    return ws;
  });
  // the cursor on the largest error of them all
  const big = made.map((m) => seg[m.id]?.total).filter((x) => x && x.maxAbs !== undefined && x.tMaxAbs !== undefined)
    .sort((p, q) => q!.maxAbs! - p!.maxAbs!)[0];
  if (big) useApp.setState({ cursor: { ...useApp.getState().cursor, on: true, dual: false, t1: big.tMaxAbs!, active: 1 } });
  const ranked = made.map((m) => ({ m, r: seg[m.id]?.total?.rms })).filter((x) => x.r !== undefined).sort((p, q) => q.r! - p.r!);
  record(translate(L, "jErrors", { list: made.map((m) => {
    const tt = seg[m.id]?.total;
    return `${signalName(runs, m.b)} − ${signalName(runs, m.a)}${tt?.rms !== undefined ? ` (RMS ${g(tt.rms)}, max ${g(tt.maxAbs ?? 0)} at ${g(tt.tMaxAbs ?? 0)} s)` : ""}`;
  }).join("; ") }), true, "error");
  const angles = quatAngles(pairs);                       // the numbers of two quaternions: said, with what does compare them
  st.toast({ kind: "info", ms: angles ? 15000 : 9000, ...(angles ? { action: { label: translate(L, "ancQuatAngleShow"), run: () => { void angles(); } } } : {}),
    text: (angles ? `${translate(L, "ancQuatAngleWhy")} ` : "") + translate(L, "pairErrDone", { n: made.length })
    + (ranked.length > 1 ? ` ${translate(L, "pairErrWorst", { name: signalName(runs, ranked[0].m.b), rms: g(ranked[0].r!) })}` : "") });
}
