/* A clock that starts again (owner, 2026-12-31): a column that rose, was reset and rose again is several stretches
   in one file. The server finds them (svcore/clock_parts.py); here: the three answers - compare the parts (each a
   recording of its own, from its own start), only one, or all one after the other - and the stretches a person marks. */
import { api, type ClockRead, type ClockPart, type PartSettings, type RunInfo } from "./api";
import { openPaths, runJob } from "./files";
import { fmtNum, translate, type Lang } from "./i18n";
import { actions, undoHooks, useApp } from "./store";
import { colorLinesQuietly, newPlotSignal } from "./store/selectors";
import { applyTimeAxis, clockAnswered } from "./timeAxis";
import { worthANotice } from "./clockWorth";

export type Spans = [number, number | null][];

/** The parts' rows as an import setting: the last one that reaches the file's end grows with it. */
export const spansOf = (clock: ClockRead): Spans => clock.parts.map((p) => [p.rows[0], p.rows[1] >= clock.rows ? null : p.rows[1]]);

const LEAST = 10;       // samples: a shorter stretch is none (clock_parts.MIN_PART)

/** A stretch marked from row a up to before row b, among the others: where they meet it wins, and what is left of
 *  another one beside it stays a stretch while it is long enough. Its place in the list comes with it. */
export function markSpan(spans: Spans, a: number, b: number, rows: number): { spans: Spans; at: number } | null {
  let from = Math.round(Math.min(a, b)), to = Math.round(Math.max(a, b));
  from = Math.max(0, from); to = Math.min(rows, to);
  if (!(to - from >= LEAST)) return null;
  const mine: Spans[number] = [from, to >= rows ? null : to];
  const rest: Spans = [];
  for (const [p, q] of spans) {
    const end = q ?? rows;
    if (end <= from || p >= to) { rest.push([p, q]); continue; }
    if (from - p >= LEAST) rest.push([p, from]);
    if (end - to >= LEAST) rest.push([to, q]);
  }
  const out = [...rest, mine].sort((x, y) => x[0] - y[0]);
  return { spans: out, at: out.indexOf(mine) };
}
/** One end of a stretch written as a number: its first sample, or its last (as the table counts them, from 0). */
export function moveEnd(spans: Spans, i: number, end: "first" | "last", sample: number, rows: number) {
  const s = spans[i];
  if (!s || !Number.isFinite(sample)) return null;
  const others = spans.filter((_, k) => k !== i);
  return end === "first" ? markSpan(others, Math.min(sample, (s[1] ?? rows) - LEAST), s[1] ?? rows, rows)
    : markSpan(others, s[0], Math.max(sample + 1, s[0] + LEAST), rows);
}
export const removeSpan = (spans: Spans, i: number): Spans => spans.filter((_, k) => k !== i);
/** A stretch added without the mouse: the longest place no stretch takes, else the second half of the longest one. */
export function addSpan(spans: Spans, rows: number) {
  const edges = [0, ...spans.flatMap(([a, b]) => [a, b ?? rows]), rows];
  let best = [0, 0];
  for (let k = 0; k < edges.length; k += 2) if (edges[k + 1] - edges[k] > best[1] - best[0]) best = [edges[k], edges[k + 1]];
  if (best[1] - best[0] >= LEAST) return markSpan(spans, best[0], best[1], rows);
  const [a, b] = spans.map(([p, q]) => [p, q ?? rows]).reduce((m, x) => (x[1] - x[0] > m[1] - m[0] ? x : m), [0, 0]);
  return b - a >= 2 * LEAST ? markSpan(spans, Math.round((a + b) / 2), b, rows) : null;
}

/** "The clock starts again 2 times: 3 parts", or "4,120 of 20,000 samples rise steadily, in 2 stretches". */
export function clockHeadline(c: ClockRead, lang: Lang): string {
  const p = c.parts.length;
  if (c.wrap) return translate(lang, c.wrap === 86400 || c.wrap === 86400000 ? "cpMidnight" : "cpWrap", { n: c.restarts, w: c.wrap });
  if (p > 1 && c.inside === c.total && c.restarts === p - 1)
    return translate(lang, c.restarts === 1 ? "cpRestarts1" : c.restarts === 2 ? "cpRestarts2" : "cpRestarts", { n: c.restarts, p });
  return translate(lang, p === 1 ? "cpSteady1" : "cpSteady", { n: fmtNum(c.inside, lang), total: fmtNum(c.total, lang), p });
}

/** What the three answers need: the file, the column that is the clock (null: its time as it is), the parts. */
export interface Asked { runId: string; column: string | null; clock: ClockRead; spans: Spans; scale: number; ownScale: number }

const run = (id: string): RunInfo | undefined => useApp.getState().runs.find((r) => r.id === id);
const word = () => translate(useApp.getState().lang, "cpSignal");
const offsetFor = (a: Asked) => (a.column ? 0 : run(a.runId)?.timeAxis?.offset ?? 0);
const change = (a: Asked, parts: PartSettings, offset: number) => ({ column: a.column, scale: a.scale, ownScale: a.ownScale, offset, parts });

/** The answers run after the dialog is closed: what went wrong is said in a notice. */
export async function said(work: () => Promise<unknown> | undefined) {
  try { await work(); } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
}

/** One part alone, in the recording's place; the rest stays in the file. */
export const onlyPart = (a: Asked, k: number) =>
  applyTimeAxis(a.runId, change(a, { part_rows: a.spans, segment: k, part_signal: word() }, offsetFor(a)), []);
/** Every part, one after the other on one rising axis, numbered by a state signal. */
export const inRow = (a: Asked) =>
  applyTimeAxis(a.runId, change(a, { part_rows: a.spans, part_join: true, part_signal: word() }, offsetFor(a)), []);
/** A counter that wraps, as the one rising clock it is. */
export const unwrapped = (a: Asked) =>
  applyTimeAxis(a.runId, change(a, { time_unwrap: a.clock.wrap, part_signal: word() }, offsetFor(a)), []);
/** The file as it is, all its rows. */
export const wholeFile = (runId: string) => {
  const ax = run(runId)?.timeAxis;
  if (ax) return applyTimeAxis(runId, { column: null, scale: ax.scale, ownScale: ax.ownScale, offset: 0, parts: {} }, []);
};

/** Each part a recording of its own, from its own start: the file opened as the first one, a copy of it for every
 *  other (as "open another copy"), their lines beside the ones on screen, and Compare open. One Undo. */
export async function compareParts(a: Asked) {
  const st = useApp.getState(), L = st.lang;
  const was = run(a.runId);
  if (!was) return;
  const wsBefore = structuredClone(st.ws);
  const picked: { p: ClockPart; k: number }[] = a.clock.parts.map((p, k) => ({ p, k })).filter((x) => x.p.offered);
  const parts = (k: number): PartSettings => ({ part_rows: a.spans, segment: k, part_signal: word() });
  const ids: string[] = [];
  let before: { column: string | null; scale: number; ownScale: number; offset: number; parts?: PartSettings } | null = null;
  const panel = st.panel;
  const putBack = async () => {
    useApp.getState().commit(() => structuredClone(wsBefore));       // the lines first: a part closed under its line has a notice of its own
    // the parts by what they are: one closed and brought back by Undo has another id
    const cut = JSON.stringify(a.spans);
    for (const r of useApp.getState().runs)
      if (r.id !== a.runId && r.path === was.path && (ids.includes(r.id) || JSON.stringify(r.importSettings?.part_rows) === cut)) await api.remove(r.id);
    if (before) await runJob("timeAxis", { id: a.runId, ...before, times: [] }, translate(L, "timeAxisWorking", { name: was.name }));
    useApp.setState({ runs: await api.listRuns(), dataVersion: useApp.getState().dataVersion + 1, ranges: {}, zoomHistory: {}, panel });
  };
  st.set({ busy: st.busy + 1 });
  try {
    const first = picked[0];
    const res = await runJob<{ before: NonNullable<typeof before> }>("timeAxis",
      { id: a.runId, ...change(a, parts(first.k), -first.p.start * a.scale), times: [] },
      translate(L, "timeAxisWorking", { name: was.name }));
    if (!res) return;
    before = res.before;
    ids.push(a.runId);
    if (a.column) actions.removeSignalRefs((sig) => sig === `${a.runId}/${a.column}`);      // it is the time now
    useApp.setState({ runs: await api.listRuns() });
    const now = run(a.runId)!;
    const { format: _f, ...settings } = now.importSettings as Record<string, unknown>;
    for (const { p, k } of picked.slice(1)) {
      const [id] = await openPaths([now.path], { ...settings, segment: k }, { copy: true, noStart: true });
      if (!id) break;
      ids.push(id);
      await api.patchRun(id, { timeOffset: -p.start * a.scale });
    }
    if (ids.length < picked.length) { await putBack(); return; }     // stopped on the way: the file as it was, not half of it
    clockAnswered(a.runId);
    useApp.setState({ runs: await api.listRuns(), dataVersion: useApp.getState().dataVersion + 1, ranges: {}, zoomHistory: {},
      cursor: { ...useApp.getState().cursor, on: false, t1: null, t2: null }, panel: "compare" });
    // the lines of the file on screen: the same signal of every part beside them
    const names = new Set((run(a.runId)?.signals ?? []).map((s) => s.name));
    useApp.getState().commit((ws) => {
      for (const p of ws.tabs.flatMap((t) => t.plots)) {
        if (p.mode && p.mode !== "time") continue;
        for (const line of [...p.signals]) {
          const [rid, ...rest] = line.sig.split("/"), name = rest.join("/");
          if (rid !== a.runId || !names.has(name)) continue;
          for (const id of ids.slice(1)) if (!p.signals.some((s) => s.sig === `${id}/${name}`)) p.signals.push(newPlotSignal(`${id}/${name}`, ws));
        }
        colorLinesQuietly(p, useApp.getState().runs, ws);
      }
      return ws;
    });
    // Ctrl+Z does what the notice's Undo does (a plain Undo took the lines away and left the recordings)
    const after = useApp.getState().ws;
    const undo = () => { undoHooks.delete(after); void said(putBack); };
    undoHooks.set(after, undo);
    useApp.getState().toast({
      kind: "info", key: "time-axis", ms: 2 ** 31 - 1, undoesWs: true,
      text: translate(L, "cpCompared", { n: ids.length }),
      action: { label: translate(L, "undo"), run: undo },
    });
  } catch (e) {
    useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
    await said(putBack);                                       // never half of it: the file as it was
  } finally {
    useApp.setState({ busy: Math.max(0, useApp.getState().busy - 1) });
  }
}

/** A file whose own time starts again: one notice with the three answers, when it is opened. */
export function offerClock(runId: string, name: string, clock: ClockRead) {
  const st = useApp.getState(), L = st.lang;
  const ax = run(runId)?.timeAxis;
  if (!ax || !worthANotice(clock)) return;
  const a: Asked = { runId, column: clock.column ?? null, clock, spans: spansOf(clock), scale: ax.scale, ownScale: ax.ownScale };
  const choose = () => useApp.setState({ timeAxisFor: runId });
  const text = `${name}: ${clockHeadline(clock, L)}${clock.column ? "" : ` - ${translate(L, "cpSorted")}`}`;
  st.toast({
    kind: "info", key: `clock|${runId}`, ms: 120000, text, cls: "clock-toast",
    ...(clock.wrap ? { action: { label: translate(L, "cpUnwrap"), run: () => { void said(() => unwrapped(a)); } }, action2: { label: translate(L, "cpOtherWays"), run: choose } }
      : clock.parts.length < 2 ? { action: { label: translate(L, "cpChoose"), run: choose } }
        // (the first button of a notice is action3)
        : { action3: { label: translate(L, "cpCompare"), run: () => { void compareParts(a); } },
          action2: { label: translate(L, "cpRow"), run: () => { void said(() => inRow(a)); } },
          action: { label: translate(L, "cpOneToast"), run: choose } }),
  });
}
