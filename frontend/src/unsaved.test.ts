// W10: the workspace revision - commit bumps it, undo / redo bring back the revision they restore, a save
// marks it, UI-only state does not touch it; the close prompt asks only when it differs from the saved one
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";
import { actions, useApp } from "./store";
import { reset, run } from "./test/fixtures";
import { askBeforeEnding, installClosePrompt, isDirty, registerWork, roundsAsk, saveAll, unsavedParts } from "./unsaved";

const st = () => useApp.getState();

describe("the workspace revision", () => {
  beforeEach(() => { reset([run("a", ["Speed", "RPM"])]); st().markSaved(); useApp.setState({ askBeforeClose: true }); });

  test("commit bumps it; nothing saved = unsaved", () => {
    const r0 = st().wsRev;
    expect(isDirty()).toBe(false);
    actions.addSignal("a/Speed");
    expect(st().wsRev).toBeGreaterThan(r0);
    expect(isDirty()).toBe(true);
  });

  test("undo back to the saved workspace is saved again; redo is not", () => {
    actions.addSignal("a/Speed");
    st().markSaved();
    actions.addSignal("a/RPM");
    expect(isDirty()).toBe(true);
    st().undo();
    expect(isDirty()).toBe(false);
    st().redo();
    expect(isDirty()).toBe(true);
    st().undo(); st().undo();
    expect(isDirty()).toBe(true);                    // before the save: unsaved too
  });

  test("a save resets it", () => {
    actions.addSignal("a/Speed");
    st().markSaved();
    expect(isDirty()).toBe(false);
    expect(st().savedRev).toBe(st().wsRev);
  });

  test("UI-only state does not bump it", () => {
    const r0 = st().wsRev;
    useApp.setState({ theme: st().theme === "dark" ? "light" : "dark", paletteOpen: true });
    actions.toggleCursor();
    expect(st().wsRev).toBe(r0);
    expect(isDirty()).toBe(false);
  });

  test("a commit that changes nothing does not bump it", () => {
    const r0 = st().wsRev;
    st().commit((ws) => ws);
    expect(st().wsRev).toBe(r0);
  });

  test("the setting off: never asks", () => {
    actions.addSignal("a/Speed");
    useApp.setState({ askBeforeClose: false });
    expect(isDirty()).toBe(false);
  });
});

// COH-7: an area's own unsaved work (the Sweeps study file) counts too, and Save saves it after the session
describe("another area's unsaved work", () => {
  beforeEach(() => { reset([run("a", ["Speed"])]); st().markSaved(); useApp.setState({ askBeforeClose: true }); });

  test("it makes the work unsaved, says what, and is saved by Save", async () => {
    let dirty = true, saved = 0;
    const off = registerWork({ dirty: () => dirty, what: () => "the study", save: async () => { saved++; dirty = false; return true; } });
    try {
      expect(isDirty()).toBe(true);
      expect(unsavedParts()).toEqual({ ws: false, others: ["the study"] });
      let ws = 0;
      expect(await saveAll(async () => { ws++; return true; })).toBe(true);
      expect(ws).toBe(0);                            // the session was not changed: not asked for
      expect(saved).toBe(1);
      expect(isDirty()).toBe(false);
    } finally { off(); }
  });

  test("a cancelled save keeps the window open; unregistered work does not count", async () => {
    const off = registerWork({ dirty: () => true, what: () => "x", save: async () => false });
    expect(await saveAll(async () => true)).toBe(false);
    useApp.setState({ askBeforeClose: false });
    expect(isDirty()).toBe(false);                   // the setting off: never asks
    useApp.setState({ askBeforeClose: true });
    off();
    expect(isDirty()).toBe(false);
  });
});

describe("a study that waits to begin, and the app closes", () => {
  const waits = { study: "a", name: "aim", round: 0, sent: 0, done: 0, left: 0, begin: { at: 1 } }, runs = { ...waits, begin: null };
  let rounds: unknown[] = [], asked: string[] = [];
  const page = { addEventListener: () => {} } as unknown as { __svCloseRequest: () => boolean };
  const settle = () => new Promise((f) => setTimeout(f, 20));
  beforeEach(() => {
    asked = [];
    reset([]); st().markSaved();
    vi.stubGlobal("window", page);
    vi.stubGlobal("fetch", (url: string) => { asked.push(url); return Promise.resolve({ ok: true, json: () => Promise.resolve({ rounds }) }); });
  });
  afterEach(() => { vi.unstubAllGlobals(); });

  test("beside one that runs, only that one is stopped as the window closes", async () => {
    installClosePrompt();
    rounds = [runs, waits];
    page.__svCloseRequest();
    await settle();
    expect(roundsAsk.answer).not.toBeNull();
    roundsAsk.answer!("stop");
    await settle();
    expect(asked).toContain("/api/sweeps/rounds-stop?waiting=false");
  });

  // (last: once an update may end the app, nothing asks any more)
  test("an update asks first: it cannot wait on, and is taken back", async () => {
    rounds = [waits];
    const a = askBeforeEnding();
    await settle();
    expect(roundsAsk.rounds).toEqual([waits]);
    roundsAsk.answer!(null);
    expect(await a).toBe(false);
    const b = askBeforeEnding();
    await settle();
    roundsAsk.answer!("stop");
    await settle();
    expect(asked).toContain("/api/sweeps/rounds-stop?waiting=true");
    void b;
  });
});

test("a study that only waits: the window closes with no question", async () => {
  vi.resetModules();                                             // (closed once above)
  const page = { addEventListener: () => {} } as unknown as { __svCloseRequest: () => boolean }, asked: string[] = [];
  vi.stubGlobal("window", page);
  vi.stubGlobal("fetch", (url: string) => { asked.push(url); return Promise.resolve({ ok: true, json: () => Promise.resolve({ rounds: [{ study: "a", name: "aim", begin: { at: 1 } }] }) }); });
  const U = await import("./unsaved");
  U.installClosePrompt();
  expect(page.__svCloseRequest()).toBe(false);
  await vi.waitFor(() => expect(asked).toContain("/api/window/close"));
  expect(U.roundsAsk.answer).toBeNull();
  vi.unstubAllGlobals();
});
