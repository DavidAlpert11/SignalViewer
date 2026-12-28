// NC2-B: deleting, renaming and editing made signals with Undo / Redo never leaves a chip without its signal
import { beforeEach, expect, test, vi } from "vitest";

interface Made { name: string; op: string; sources: string[]; params?: unknown; transform?: { expr?: string } }
const srv = vi.hoisted(() => ({ made: [] as Made[] }));
vi.mock("./api", () => {
  const id = (n: string) => `derived/${n}`;
  const has = (x: string) => !x.startsWith("derived/") || srv.made.some((m) => id(m.name) === x);
  const runs = () => [{ id: "a", name: "a.csv", path: "/d/a.csv", format: "csv", signals: [{ id: "a/x", name: "x" }, { id: "a/y", name: "y" }] },
    ...(srv.made.length ? [{ id: "derived", name: "derived", format: "derived", signals: srv.made.map((m) => ({ id: id(m.name), ...structuredClone(m) })) }] : [])];
  return { api: {
    listRuns: async () => runs(),
    deleteDerived: async (n: string) => { srv.made = srv.made.filter((m) => m.name !== n); return { runs: runs() }; },
    restoreDerived: async (items: Made[]) => {
      const failed: unknown[] = [];
      for (const it of items) if (!it.sources.every(has)) failed.push(it); else srv.made = [...srv.made.filter((m) => m.name !== it.name), { ...it }];
      return { restored: [], failed, runs: runs() }; },
    renameDerived: async (o: string, n: string) => {
      if (srv.made.some((m) => m.name === n)) throw new Error("taken");
      srv.made = srv.made.map((m) => ({ ...m, name: m.name === o ? n : m.name, sources: m.sources.map((s) => (s === id(o) ? id(n) : s)) }));
      return { id: id(n), name: n, runs: runs() }; },
    setTransformSpecs: async () => ({ previous: {}, runs: runs() }),
  } };
});
const ask = vi.hoisted(() => ({ name: "" }));
vi.mock("./components/Overlays", () => ({ confirmAsk: async () => true, prompt: async () => ask.name }));
import { api } from "./api";
import { deleteMadeSignals, renameMadeSignal } from "./derivedOps";
import { inTurn, madeSettled, refreshMade } from "./madeHistory";
import { useApp } from "./store";
import { reset } from "./test/fixtures";

const st = () => useApp.getState();
const line = (sig: string) => ({ sig, color: "#000", width: 1, scale: 1, offset: 0 });
const names = () => st().runs.find((r) => r.format === "derived")?.signals.map((s) => s.name) ?? [];
const lines = () => st().ws.tabs.flatMap((t) => t.plots.flatMap((p) => p.signals.map((s) => s.sig)));
const make = async (name: string, sources: string[]) => { srv.made.push({ name, op: "expr", sources }); await refreshMade(); };
const plot = (sig: string) => st().commit((ws) => { ws.tabs[0].plots[0].signals.push(line(sig)); return ws; });

beforeEach(async () => { await madeSettled(); srv.made = []; reset([]); await refreshMade(); });

test("a deleted made signal comes back with Undo - to the list, its plot, and what was made from it - and goes again with Redo", async () => {
  await make("slip", ["a/x", "a/y"]); await make("smooth", ["derived/slip"]);
  plot("derived/slip"); plot("derived/smooth");
  await deleteMadeSignals(["derived/slip"]);
  expect([names(), lines()]).toEqual([[], []]);
  st().undo(); await madeSettled();
  expect(names()).toEqual(["slip", "smooth"]);
  expect(lines()).toEqual(["derived/slip", "derived/smooth"]);
  st().redo(); await madeSettled();
  expect([names(), lines()]).toEqual([[], []]);
});

test("one that is on no plot has its Undo step too", async () => {
  await make("slip", ["a/x"]);
  await deleteMadeSignals(["derived/slip"]);
  st().undo(); await madeSettled();
  expect(names()).toEqual(["slip"]);
});

test("a walk: create, edit, rename, delete, move, Undo, Redo - never a chip without its signal", async () => {
  for (let seed = 1; seed <= 25; seed++) {
    await madeSettled(); srv.made = []; reset([]); await refreshMade();
    let r = seed * 7919, n = 0;
    const rnd = (k: number) => { r = (r * 1103515245 + 12345) % 2147483648; return Math.floor((r / 2147483648) * k); };
    const log: string[] = [];
    for (let i = 0; i < 60; i++) {
      const all = names(), one = all.length ? `derived/${all[rnd(all.length)]}` : "";
      const act = rnd(9);
      if (act <= 1 || !one) { const name = `m${++n}`; await make(name, [one && rnd(2) ? one : "a/x"]); plot(`derived/${name}`); log.push(`make ${name}`); }
      else if (act === 2) { ask.name = `r${++n}`; await renameMadeSignal(one); log.push(`rename ${one} ${ask.name}`); }
      else if (act === 3) { await deleteMadeSignals([one]); log.push(`delete ${one}`); }
      else if (act === 4) { const m = srv.made.find((x) => `derived/${x.name}` === one)!; await inTurn(() => api.restoreDerived([{ ...m, op: "abs" }])); await refreshMade(); log.push(`edit ${one}`); }
      else if (act === 5) { st().commit((ws) => { ws.tabs[0].plots[0].signals.reverse(); return ws; }); log.push("move"); }
      else if (act <= 7) { st().undo(); if (rnd(2)) st().undo(); await madeSettled(); log.push("undo"); }
      else { st().redo(); await madeSettled(); log.push("redo"); }
      await madeSettled();
      const have = new Set(names().map((x) => `derived/${x}`));
      expect(lines().filter((x) => !have.has(x)), `seed ${seed}: ${log.slice(-8).join(" | ")}`).toEqual([]);
      expect(srv.made.every((m) => m.sources.every((s) => !s.startsWith("derived/") || have.has(s))), `seed ${seed}: ${log.slice(-8).join(" | ")}`).toBe(true);
    }
  }
});
