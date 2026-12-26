import { joined } from "./i18n/drawn";
import { api, type SyncCandidate } from "./api";
import { isClockTime } from "./moment";
import { newPlotSignal, TRACE_COLORS, uid, useApp, type Plot, type Tab } from "./store";
import { translate } from "./i18n";
import { commitWithMade } from "./madeHistory";
import { LOG_FORMATS } from "./values";

/* Aligning the time of two recordings of the same flight (autopilot log .bin / .ulg and ground
   station telemetry .tlog). The server proposes offsets (boot clock, matching events, signal
   correlation); applying one sets the other file's time offset, with Undo. */

const bump = async () => useApp.setState({ runs: await api.listRuns(), dataVersion: useApp.getState().dataVersion + 1 });

/** WA-3: the lines that already carry this move. *Where they parted* draws two runs lined up by shifting one run's lines
 *  in the plot (tOffset); the file then moved by the same amount (Compare's Align) would shift them twice. In each plot
 *  where `other` stands shifted against another recording by about `by` seconds: every line that carries a shift. */
export function linedUpAlready(tabs: Tab[], other: string, by: number): { plot: string; sig: string }[] {
  const run = (sig: string) => sig.slice(0, sig.indexOf("/"));
  const near = Math.max(0.02, 0.05 * Math.abs(by));
  const out: { plot: string; sig: string }[] = [];
  for (const p of tabs.flatMap((x) => x.plots)) {
    const mine = p.signals.filter((s) => run(s.sig) === other), theirs = p.signals.filter((s) => run(s.sig) !== other);
    if (!by || !mine.length || !theirs.length) continue;
    if (!mine.some((m) => theirs.some((o) => ((m.tOffset ?? 0) || (o.tOffset ?? 0)) && Math.abs((m.tOffset ?? 0) - (o.tOffset ?? 0) - by) <= near))) continue;
    for (const s of p.signals) if (s.tOffset) out.push({ plot: p.id, sig: s.sig });
  }
  return out;
}

/** A file's time offset set to `offset` - the one way a file is moved to line up (this dialog, Compare's Align): the plots
 *  that already drew it lined up give their own shift back. Returns what undoes both; null: no such file. */
export async function moveFile(other: string, offset: number): Promise<(() => Promise<void>) | null> {
  const st = useApp.getState();
  const info = st.runs.find((r) => r.id === other);
  if (!info) return null;
  const before = info.timeOffset ?? 0;
  await api.patchRun(other, { timeOffset: offset });
  const twice = linedUpAlready(st.ws.tabs, other, offset - before);
  const was = new Map(st.ws.tabs.flatMap((x) => x.plots).flatMap((p) => p.signals.map((s) => [`${p.id}|${s.sig}`, s.tOffset] as const)));
  const shifts = (back: boolean) => {
    // the history step carries the file's own move: Ctrl+Z gave the lines their shift back and left the file moved - shifted twice
    const at = (v: number) => async () => { await api.patchRun(other, { timeOffset: v }); await bump(); };
    if (twice.length) commitWithMade((w) => {
      for (const { plot, sig } of twice) for (const p of w.tabs.flatMap((x) => x.plots)) if (p.id === plot)
        for (const s of p.signals) if (s.sig === sig) s.tOffset = back ? was.get(`${plot}|${sig}`) : undefined;
      return w;
    }, back ? { back: at(offset), again: at(before) } : { back: at(before), again: at(offset) });
  };
  shifts(false);
  await bump();
  return async () => { await api.patchRun(other, { timeOffset: before }); shifts(true); await bump(); };
}

export async function applySyncOffset(other: string, offset: number) {
  const info = useApp.getState().runs.find((r) => r.id === other);
  const undo = info && await moveFile(other, offset);
  if (!info || !undo) return;
  // the "same flight - align?" notice for this file is answered
  useApp.setState({ toasts: useApp.getState().toasts.filter((x) => !(x.text.includes(info.name) && x.action?.label === translate(useApp.getState().lang, "syncAlign"))) });
  const L = useApp.getState().lang;
  useApp.getState().toast({
    kind: "info", text: translate(L, "syncApplied", { name: info.name, s: offset.toFixed(3) }), ms: 12000,
    action: { label: translate(L, "undo"), run: undo },
  });
}

/** OR-S2b: files whose time is a clock's (1.7e9 s) beside files that start at 0 - each clock file's offset set so it
 *  starts at 0 too (the shared timeline was 55 years long), with Undo; the same offset the Time axis dialog sets. */
export async function startEachAtZero(ids: string[]) {
  const st = useApp.getState();
  const runs = st.runs.filter((r) => ids.includes(r.id) && isClockTime(r.start));
  if (!runs.length) return;
  const before = runs.map((r) => [r.id, r.timeOffset ?? 0] as const);
  for (const r of runs) await api.patchRun(r.id, { timeOffset: (r.timeOffset ?? 0) - r.start });
  await bump();
  const L = useApp.getState().lang;
  useApp.getState().toast({
    kind: "info", text: translate(L, runs.length === 1 ? "startedAtZeroOne" : "startedAtZero", { n: runs.length }), ms: 12000,
    action: { label: translate(L, "undo"), run: async () => { for (const [id, o] of before) await api.patchRun(id, { timeOffset: o }); await bump(); } },
  });
}

/** A new tab to check an alignment by eye: the same quantity from both files, and both flight modes. */
export function openSyncCheck(ref: string, other: string, c: SyncCandidate) {
  const st = useApp.getState();
  const ck = c.check;
  if (!ck) return;
  const L = st.lang;
  st.commit((ws) => {
    const plots: Plot[] = [];
    if (ck.pair) {
      const p: Plot = { id: uid("p"), title: translate(L, "syncCheckSignal"), signals: [] };
      // two clearly different colours, the reference thicker: a perfect overlap still shows both
      const r = newPlotSignal(`${ref}/${ck.pair[0]}`, ws);
      r.color = TRACE_COLORS[0]; r.width = 3.5; r.colorSet = true;     // colours with a meaning (MR1: kept)
      const o = newPlotSignal(`${other}/${ck.pair[1]}`, ws);
      o.color = TRACE_COLORS[2]; o.width = 1.5; o.colorSet = true;
      o.scale = ck.scale || 1;
      p.signals.push(r, o);
      plots.push(p);
    }
    if (ck.refMode || ck.otherMode) {
      const p: Plot = { id: uid("p"), title: translate(L, "syncCheckModes"), signals: [] };
      if (ck.refMode) p.signals.push({ ...newPlotSignal(`${ref}/${ck.refMode}`, ws), color: TRACE_COLORS[0], colorSet: true });
      if (ck.otherMode) p.signals.push({ ...newPlotSignal(`${other}/${ck.otherMode}`, ws), color: TRACE_COLORS[2], colorSet: true });
      plots.push(p);
    }
    if (!plots.length) return ws;
    const tab: Tab = { id: uid("t"), name: translate(L, "syncCheckTab"), rows: plots.length, cols: 1, plots, active: 0, linkX: true };
    ws.tabs.push(tab);
    ws.activeTab = tab.id;
    return ws;
  });
}

/** When an autopilot log and a telemetry log of the same flight are both open and not aligned yet,
 *  offer to align them (once per pair). */
const asked = new Set<string>();
export async function detectSameFlight() {
  const st = useApp.getState();
  const logs = st.runs.filter((r) => LOG_FORMATS.has(r.format) && !r.copy);
  const ap = logs.filter((r) => r.format === "bin" || r.format === "ulg");
  const tl = logs.filter((r) => r.format === "tlog");
  for (const a of ap) for (const b of tl) {
    const key = `${a.id}|${b.id}`;
    if (asked.has(key)) continue;
    asked.add(key);
    let c: SyncCandidate | undefined;
    try { c = (await api.syncSuggest(a.id, b.id)).candidates[0]; } catch { continue; }
    if (!c || c.quality !== "high" || (c.method !== "boot" && c.method !== "events")) continue;
    if (Math.abs(c.offset - c.current) < 0.05) continue;                  // already aligned
    const L = useApp.getState().lang;
    useApp.getState().toast({
      kind: "info", ms: 30000,
      text: c.confirm !== undefined && c.confirmPair
        ? translate(L, "syncDetectedConfirmed", { a: b.name, b: a.name, s: c.delta.toFixed(2),
            sig: c.confirmPair[0].replace(/ \[[^\]]*\]$/, ""), r: c.confirm.toFixed(2) })
        : translate(L, "syncDetected", { a: b.name, b: a.name, s: c.delta.toFixed(2) }),
      action: { label: translate(L, "syncAlign"), run: () => { applySyncOffset(b.id, c!.offset); } },
    });
  }
}

/** NC2-D: three loggers of one run, one of them started 2.4 s later, and nothing said so. Files opened that do not start
 *  together with the others - one signal of both reads the same once shifted - are said in one line, and lined up in a click. */
export async function offerLineUp(opened: string[]) {
  const runs = useApp.getState().runs.filter((r) => r.format !== "derived");
  if (!opened.length || runs.length < 2 || runs.length > 12) return;
  // (an autopilot's log and its telemetry: detectSameFlight, by the boot clock)
  if (runs.every((r) => LOG_FORMATS.has(r.format))) return;
  let r: Awaited<ReturnType<typeof api.lineUp>>;
  try { r = await api.lineUp(runs.map((x) => x.id), opened); } catch { return; }
  const now = useApp.getState(), L = now.lang, name = (id: string) => now.runs.find((x) => x.id === id)?.name ?? id;
  if (!r.moves.length || r.moves.some((m) => !now.runs.some((x) => x.id === m.id && (x.timeOffset ?? 0) === (runs.find((y) => y.id === m.id)?.timeOffset ?? 0)))) return;   // closed or moved meanwhile
  const sec = (v: number) => `${v > 0 ? "+" : ""}${v.toFixed(3)}`;
  now.toast({
    kind: "info", key: "line-up", ms: 60000,
    text: translate(L, "syncApart", { list: joined(r.moves.map((m) => translate(L, "syncApartOne", { name: name(m.id), s: sec(m.by), a: m.pair[1], b: m.pair[0] })), "; ") })
      + (r.unmatched.length ? " " + translate(L, "syncApartNone", { list: r.unmatched.map(name).join(", ") }) : ""),
    action: { label: translate(L, "syncLineUp"), run: async () => {
      const undo: (() => Promise<void>)[] = [];
      for (const m of r.moves) { const u = await moveFile(m.id, m.offset); if (u) undo.unshift(u); }
      useApp.getState().toast({ kind: "info", ms: 12000, text: translate(L, "syncLinedUp", { list: joined(r.moves.map((m) => `${name(m.id)} ${sec(m.by)} ${translate(L, "seconds")}`), ", ") }),
        action: { label: translate(L, "undo"), run: async () => { for (const u of undo) await u(); } } });
    } },
    ...(r.unmatched.length ? { action2: { label: translate(L, "syncByTwo"), run: () => useApp.setState({ syncFor: r.unmatched[0] }) } } : {}),
  });
}
