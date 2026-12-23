// PF-1: the background loading of panels and dialogs comes in two waves - the big screens somebody goes to wait
// until the start screen's own parts are in and the app is idle again
import { describe, expect, test } from "vitest";
import { LATER_MS, preloadWaves } from "./lazyPreload";

describe("preloadWaves", () => {
  test("first the start screen's parts; the others only after those are in, a while later, when idle", async () => {
    const got: string[] = [];
    const idle: (() => void)[] = [], waits: { run: () => void; ms: number }[] = [];
    let done: () => void = () => {};
    const list = [
      { get: () => { got.push("settings"); return new Promise<void>((r) => { done = r; }); }, later: false },
      { get: () => { got.push("sweeps"); return Promise.resolve(); }, later: true },
      { get: () => { got.push("help"); return Promise.reject(new Error("offline")); }, later: false },   // one that fails holds nothing up
      { get: () => { got.push("report"); return Promise.resolve(); }, later: true },
    ];
    preloadWaves(list, (run) => { idle.push(run); }, (run, ms) => { waits.push({ run, ms }); });
    expect(got).toEqual([]);                             // nothing before the app is idle
    idle.shift()!();
    expect(got).toEqual(["settings", "help"]);
    await new Promise((r) => setTimeout(r, 0));
    expect(waits.length).toBe(0);                        // the first wave is not in yet
    done();
    await new Promise((r) => setTimeout(r, 0));
    expect(waits.map((w) => w.ms)).toEqual([LATER_MS]);
    waits[0].run();
    expect(got).toEqual(["settings", "help"]);           // ... and then only when idle
    idle.shift()!();
    expect(got).toEqual(["settings", "help", "sweeps", "report"]);
  });
});
