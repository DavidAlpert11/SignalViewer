/* A clock that starts again (owner, 2026-12-31): a column that rose, was reset and rose again is several stretches
   in one file. The server finds them (svcore/clock_parts.py); here: the three answers - compare the parts (each a
   recording of its own, from its own start), only one, or all one after the other - and the cuts a person moves. */
import { api, type ClockRead, type ClockPart, type PartSettings, type RunInfo } from "./api";
import { openPaths, runJob } from "./files";
import { fmtNum, translate, type Lang } from "./i18n";
import { actions, useApp } from "./store";
import { newPlotSignal } from "./store/selectors";
import { applyTimeAxis } from "./timeAxis";

export type Spans = [number, number | null][];

/** The parts' rows as an import setting: the last one that reaches the file's end grows with it. */
export const spansOf = (clock: ClockRead): Spans => clock.parts.map((p) => [p.rows[0], p.rows[1] >= clock.rows ? null : p.rows[1]]);

/** The cuts (the row each part after the first begins at) as the person changes them. */
export function moveCut(spans: Spans, i: number, row: number, rows: number): Spans {
  const out = spans.map((s) => [...s] as [number, number | null]);
  const a = out[i], b = out[i + 1];
  if (!a || !b || !Number.isFinite(row)) return spans;
  const to = Math.min((b[1] ?? rows) - 1, Math.max(a[0] + 1, Math.round(row)));
  if (a[1] === b[0]) a[1] = to;                    // (parts that touch stay touching; a stretch left out stays out)
  else if (a[1] !== null && to < a[1]) a[1] = to;
  b[0] = to;
  return out;
}
export const removeCut = (spans: Spans, i: number): Spans =>
  spans[i + 1] ? [...spans.slice(0, i), [spans[i][0], spans[i + 1][1]], ...spans.slice(i + 2)] : spans;
export function addCut(spans: Spans, row: number, rows: number): Spans {
  const r = Math.round(row);
  const i = spans.findIndex(([a, b]) => r > a && r < (b ?? rows));
  return i < 0 ? spans : [...spans.slice(0, i), [spans[i][0], r], [r, spans[i][1]], ...spans.slice(i + 1)];
}

/** Is there something to offer: two stretches or more, a counter to unwrap, or one stretch inside other values. */
export const worthAsking = (c: ClockRead | undefined | null): c is ClockRead =>
  !!c && (c.parts.length > 1 || !!c.wrap || (c.parts.length === 1 && c.inside < c.total));
/** At the opening, only a clock that really goes back: a few samples out of place are handled as before. */
export const worthANotice = (c: ClockRead): boolean => c.back > 0 && worthAsking(c) && (c.restarts > 0 || !!c.wrap || c.inside < 0.98 * c.total);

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
    useApp.setState({ runs: await api.listRuns(), dataVersion: useApp.getState().dataVersion + 1, ranges: {}, zoomHistory: {},
      cursor: { ...useApp.getState().cursor, on: false, t1: null, t2: null }, panel: "compare" });
    // the lines of the file on screen: the same signal of every part beside them
    const names = new Set((run(a.runId)?.signals ?? []).map((s) => s.name));
    if (ids.length > 1) useApp.getState().commit((ws) => {
      for (const p of ws.tabs.flatMap((t) => t.plots)) {
        if (p.mode && p.mode !== "time") continue;
        for (const line of [...p.signals]) {
          const [rid, ...rest] = line.sig.split("/"), name = rest.join("/");
          if (rid !== a.runId || !names.has(name)) continue;
          for (const id of ids.slice(1)) if (!p.signals.some((s) => s.sig === `${id}/${name}`)) p.signals.push(newPlotSignal(`${id}/${name}`, ws));
        }
      }
      return ws;
    });
    useApp.getState().toast({
      kind: "info", key: "time-axis", ms: 2 ** 31 - 1, undoesWs: true,
      text: translate(L, "cpCompared", { n: ids.length }),
      action: { label: translate(L, "undo"), run: async () => {
        for (const id of ids.slice(1)) { await api.remove(id); actions.removeRunSignals(id); }
        await runJob("timeAxis", { id: a.runId, ...before!, times: [] }, translate(L, "timeAxisWorking", { name: was.name }));
        useApp.getState().commit(() => structuredClone(wsBefore));
        useApp.setState({ runs: await api.listRuns(), dataVersion: useApp.getState().dataVersion + 1, ranges: {}, zoomHistory: {} });
      } },
    });
  } catch (e) {
    useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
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
    ...(clock.wrap ? { action: { label: translate(L, "cpUnwrap"), run: () => { void unwrapped(a); } }, action2: { label: translate(L, "cpOtherWays"), run: choose } }
      : clock.parts.length < 2 ? { action: { label: translate(L, "cpChoose"), run: choose } }
        : { action: { label: translate(L, "cpCompare"), run: () => { void compareParts(a); } },
          action2: { label: translate(L, "cpOneToast"), run: choose },
          action3: { label: translate(L, "cpRow"), run: () => { void inRow(a); } } }),
  });
}
