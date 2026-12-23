// PF-1: linked plots ask for their display points in one call; each keeps its own cancel
import { describe, expect, test, vi } from "vitest";
import { batcher } from "./dataBatch";

type S = { id: string; w: string };
function setup() {
  const runs: (() => void)[] = [];
  const calls: { ids: string[]; x0: number | null; x1: number | null; points: number; signal: AbortSignal; done: (v?: S[]) => void; fail: (e: unknown) => void }[] = [];
  const many = vi.fn((ids: string[], x0: number | null, x1: number | null, points: number, signal: AbortSignal) =>
    new Promise<S[]>((resolve, reject) => {
      calls.push({ ids, x0, x1, points, signal, done: (v) => resolve(v ?? ids.map((id) => ({ id, w: `${x0}:${x1}` }))), fail: reject });
    }));
  const ask = batcher<S>(many, (run) => { runs.push(run); });
  return { ask, calls, many, tick: () => { for (const r of runs.splice(0)) r(); } };
}
const isAbort = (e: unknown) => (e as Error).name === "AbortError";

describe("batcher", () => {
  test("nine plots, one window: one call with every signal once, each plot gets its own lines in its order", async () => {
    const { ask, calls, tick } = setup();
    const plots = Array.from({ length: 9 }, (_, k) => ask([`r/s${k}`, "r/shared"], 2, 8, 1600));
    expect(calls.length).toBe(0);                      // nothing sent until the moment's askers are in
    tick();
    expect(calls.length).toBe(1);
    expect(calls[0].ids).toEqual([...Array.from({ length: 9 }, (_, k) => `r/s${k}`).flatMap((id, k) => (k === 0 ? [id, "r/shared"] : [id]))]);
    expect([calls[0].x0, calls[0].x1, calls[0].points]).toEqual([2, 8, 1600]);
    calls[0].done();
    const got = await Promise.all(plots);
    got.forEach((s, k) => expect(s.map((x) => x.id)).toEqual([`r/s${k}`, "r/shared"]));
  });
  test("another window or another width is another call", async () => {
    const { ask, calls, tick } = setup();
    const a = ask(["r/a"], 0, 1, 800), b = ask(["r/b"], 0, 2, 800), c = ask(["r/c"], 0, 1, 1600), d = ask(["r/d"], null, null, 800);
    tick();
    expect(calls.map((x) => x.ids)).toEqual([["r/a"], ["r/b"], ["r/c"], ["r/d"]]);
    calls.forEach((x) => x.done());
    expect((await a)[0].w).toBe("0:1");
    expect((await b)[0].w).toBe("0:2");
    expect((await c)[0].id).toBe("r/c");
    expect((await d)[0].w).toBe("null:null");
  });
  test("the next moment's askers are a new call", async () => {
    const { ask, calls, tick } = setup();
    void ask(["r/a"], 0, 1, 800);
    tick();
    void ask(["r/b"], 0, 1, 800);
    tick();
    expect(calls.map((x) => x.ids)).toEqual([["r/a"], ["r/b"]]);
  });
  test("one plot leaves: it is told at once, the others still get their lines, the call goes on", async () => {
    const { ask, calls, tick } = setup();
    const ctlA = new AbortController(), ctlB = new AbortController();
    const a = ask(["r/a"], 0, 1, 800, ctlA.signal), b = ask(["r/b"], 0, 1, 800, ctlB.signal);
    tick();
    ctlA.abort();
    await expect(a).rejects.toSatisfy(isAbort);
    expect(calls[0].signal.aborted).toBe(false);
    calls[0].done();
    expect((await b).map((s) => s.id)).toEqual(["r/b"]);
  });
  test("every plot leaves: the call is given up", async () => {
    const { ask, calls, tick } = setup();
    const ctlA = new AbortController(), ctlB = new AbortController();
    const a = ask(["r/a"], 0, 1, 800, ctlA.signal), b = ask(["r/b"], 0, 1, 800, ctlB.signal);
    tick();
    ctlA.abort();
    ctlB.abort();
    expect(calls[0].signal.aborted).toBe(true);
    await expect(a).rejects.toSatisfy(isAbort);
    await expect(b).rejects.toSatisfy(isAbort);
  });
  test("left before the call was made: its signals are not asked for; all left: no call", async () => {
    const { ask, calls, tick } = setup();
    const ctl = new AbortController();
    const a = ask(["r/a"], 0, 1, 800, ctl.signal), b = ask(["r/b"], 0, 1, 800);
    ctl.abort();
    await expect(a).rejects.toSatisfy(isAbort);
    tick();
    expect(calls[0].ids).toEqual(["r/b"]);
    calls[0].done();
    await b;
    const gone = new AbortController();
    const c = ask(["r/c"], 5, 6, 800, gone.signal);
    gone.abort();
    tick();
    expect(calls.length).toBe(1);
    await expect(c).rejects.toSatisfy(isAbort);
    const dead = new AbortController();
    dead.abort();
    await expect(ask(["r/d"], 0, 1, 800, dead.signal)).rejects.toSatisfy(isAbort);
  });
  test("a failed call fails every plot that waits for it; a signal the answer lacks is left out", async () => {
    const { ask, calls, tick } = setup();
    const a = ask(["r/a"], 0, 1, 800), b = ask(["r/b"], 0, 1, 800);
    tick();
    calls[0].fail(new Error("server"));
    await expect(a).rejects.toThrow("server");
    await expect(b).rejects.toThrow("server");
    const c = ask(["r/c", "r/x"], 0, 1, 800);
    tick();
    calls[1].done([{ id: "r/c", w: "" }]);
    expect((await c).map((s) => s.id)).toEqual(["r/c"]);
  });
});
