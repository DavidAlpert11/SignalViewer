/* PF-1: the plots' display points, asked together. Linked plots change their window in the same moment (one zoom:
   every plot of the tab) and each asked /api/data for its own lines - nine requests that waited on each other. The
   requests made in the same moment for the same window and width go as ONE call (the endpoint takes a list and
   answers in one binary body); each asker gets its own lines back, in its own order.

   Each asker keeps its own cancel: one that leaves (a newer window, the plot closed) is answered with an AbortError
   at once and no longer waits; the call itself is given up only when every asker has left. */

type Ask<S> = { ids: string[]; signal?: AbortSignal; resolve: (s: S[]) => void; reject: (e: unknown) => void; gone: boolean };
type Group<S> = { x0: number | null; x1: number | null; points: number; asks: Ask<S>[] };

function aborted(): Error {
  const e = new Error("Aborted");
  e.name = "AbortError";                                   // what api.ts isAborted reads
  return e;
}

/**
 * `many(ids, x0, x1, points, signal)` makes one request for several signals and answers one series per id, in
 * order (with an `id` on each). The function returned asks for one plot's signals; `later` runs the flush after the
 * askers of this moment (the plots' timers, due together) - by default the next timer turn.
 */
export function batcher<S extends { id: string }>(
  many: (ids: string[], x0: number | null, x1: number | null, points: number, signal: AbortSignal) => Promise<S[]>,
  later: (run: () => void) => void = (run) => { setTimeout(run, 0); },
) {
  let waiting = new Map<string, Group<S>>();
  let planned = false;

  const send = (g: Group<S>) => {
    const asks = g.asks.filter((a) => !a.gone);
    if (!asks.length) return;
    const ctl = new AbortController();
    const live = new Set(asks);
    for (const a of asks) {
      a.signal?.addEventListener("abort", () => {
        a.gone = true;
        a.reject(aborted());
        live.delete(a);
        if (!live.size) ctl.abort();                       // nobody waits for it any more
      }, { once: true });
    }
    const ids = [...new Set(asks.flatMap((a) => a.ids))];
    many(ids, g.x0, g.x1, g.points, ctl.signal).then((series) => {
      const by = new Map(series.map((s) => [s.id, s]));
      for (const a of live) a.resolve(a.ids.flatMap((id) => { const s = by.get(id); return s ? [s] : []; }));
    }, (e) => { for (const a of live) a.reject(e); });
  };

  const flush = () => {
    planned = false;
    const groups = waiting;
    waiting = new Map();
    for (const g of groups.values()) send(g);
  };

  return (ids: string[], x0: number | null, x1: number | null, points: number, signal?: AbortSignal): Promise<S[]> =>
    new Promise<S[]>((resolve, reject) => {
      if (signal?.aborted) { reject(aborted()); return; }
      const key = `${x0}|${x1}|${points}`;
      let g = waiting.get(key);
      if (!g) { g = { x0, x1, points, asks: [] }; waiting.set(key, g); }
      const ask: Ask<S> = { ids, signal, resolve, reject, gone: false };
      g.asks.push(ask);
      // left before the call was made: not asked for at all
      signal?.addEventListener("abort", () => { if (!ask.gone && waiting.get(key)?.asks.includes(ask)) { ask.gone = true; reject(aborted()); } }, { once: true });
      if (!planned) { planned = true; later(flush); }
    });
}
