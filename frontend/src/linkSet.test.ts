// IV4 (owner, 2026-12-17): the links act on the ticked files only (ws.linkSet; absent = every file, as before); a file
// that comes into the set is offered the plots' signals; the Join offer asks "one recording or runs of one system".
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api, type RunInfo, type SignalInfo } from "./api";
import { useApp, type PlotSignal } from "./store";
import { reset, run } from "./test/fixtures";
import { inLinkSet, linkAndAdd, linkedRecordings, offerNewFile, plotsFor, setLinkSet } from "./linkSet";

// Copy the work (sameWork.ts) as it acts on the plots: one commit with the file's lines beside the others'
vi.mock("./sameWork", () => ({ copyWork: vi.fn(async (from: string, target: { run: string }) => {
  const { useApp: app } = await import("./store");
  app.getState().commit((ws) => {
    for (const p of ws.tabs[0].plots) for (const s of [...p.signals]) if (s.sig.startsWith(`${from}/`)) p.signals.push({ ...s, sig: `${target.run}/${s.sig.slice(from.length + 1)}` });
    return ws;
  });
  return { to: target.run, edits: 0, derived: 0, plots: 1, tabs: 0, besideFull: 0, missing: [] };
}) }));
import { linkMade, peersOf, withEditPeers } from "./peers";
import { linkedPeers } from "./timeAxis";
import { askJoin, joinCandidates, looksLikeRuns, notOneRecording } from "./recGroups";

const made = (name: string, sources: string[], op = "derivative"): SignalInfo => ({ id: `derived/${name}`, name, op, sources, params: {} } as SignalInfo);
const runs = (): RunInfo[] => [
  run("a", ["Speed", "RPM"], { tag: "A", color: "#111111", start: 0, end: 10 }),
  run("b", ["Speed", "RPM"], { tag: "B", color: "#222222", start: 0, end: 10 }),
  run("c", ["Speed", "RPM"], { tag: "C", color: "#333333", start: 0, end: 10 }),
  run("derived", [], { format: "derived", signals: [made("derivative(Speed)", ["a/Speed"])] }),
];
const line = (sig: string): PlotSignal => ({ sig, color: "#0072B2", width: 2, scale: 1, offset: 0 });

beforeEach(() => { reset(runs()); useApp.setState({ linkRuns: true, linkEdits: true, joinHints: [] }); });
afterEach(() => vi.restoreAllMocks());
const linkAB = () => useApp.getState().commit((ws) => { ws.linkSet = ["a", "b"]; return ws; });

describe("the link set", () => {
  it("absent: every file (sessions before it open unchanged)", () => {
    const rs = useApp.getState().runs;
    expect(useApp.getState().ws.linkSet).toBeUndefined();
    expect(["a", "b", "c"].every((id) => inLinkSet(rs, undefined, id))).toBe(true);
    expect(peersOf(rs, "a/Speed")).toEqual(["b/Speed", "c/Speed"]);
  });
  it("A and B linked: C is left out of add / remove and edits, and a change from C reaches no one", () => {
    linkAB();
    const rs = useApp.getState().runs;
    expect(peersOf(rs, "a/Speed")).toEqual(["b/Speed"]);
    expect(peersOf(rs, "c/Speed")).toEqual([]);
    expect(withEditPeers(["a/RPM"]).sort()).toEqual(["a/RPM", "b/RPM"]);
    expect(linkedRecordings(rs, useApp.getState().ws)).toEqual(["a", "b"]);
  });
  it("the time axis's linked files are the set's", () => {
    const rs = useApp.getState().runs.map((r) => (r.format === "derived" ? r : { ...r, timeAxis: { canColumn: true, canScale: true, column: "Time" } })) as RunInfo[];
    useApp.setState({ runs: rs });
    linkAB();
    expect(linkedPeers("a", { scale: 0.001 } as never).map((r) => r.id)).toEqual(["b"]);
    expect(linkedPeers("c", { scale: 0.001 } as never)).toEqual([]);
  });
  it("a new signal is made for the set's other files only", async () => {
    const created: string[] = [];
    vi.spyOn(api, "createDerived").mockImplementation(async (op, sources, params, name) => {
      created.push(sources[0]);
      const st = useApp.getState();
      const s = { ...made(name!, sources, op), params };
      return { id: s.id, runs: st.runs.map((r) => (r.format === "derived" ? { ...r, signals: [...r.signals, s] } : r)) } as never;
    });
    linkAB();
    expect(await linkMade(["derived/derivative(Speed)"], false)).toBe(1);
    expect(created).toEqual(["b/Speed"]);
  });
  it("a joined recording ticked by one of its files is in the set", () => {
    const rs = [...runs(), run("g", ["Speed"], { format: "group", group: { members: ["b", "c"], labels: ["b", "c"] } })] as RunInfo[];
    expect(inLinkSet(rs, ["b"], "g")).toBe(true);
    expect(inLinkSet(rs, ["g"], "c")).toBe(true);
    expect(inLinkSet(rs, ["a"], "c")).toBe(false);
  });
  it("set with every file = absent again; one Undo", () => {
    linkAB();
    const n = useApp.getState().past.length;
    setLinkSet(["a", "b", "c"]);
    expect(useApp.getState().ws.linkSet).toBeUndefined();
    expect(useApp.getState().past.length).toBe(n + 1);
  });
});

describe("a file that comes into the set", () => {
  it("the plots' signals it has, from the linked file with the most", () => {
    useApp.getState().commit((ws) => { ws.tabs[0].plots[0].signals = [line("a/Speed"), line("a/RPM"), line("derived/derivative(Speed)")]; return ws; });
    const st = useApp.getState();
    expect(plotsFor(st.runs, st.ws, "c")).toEqual({ from: "a", n: 2 });
    linkAB();
    expect(plotsFor(useApp.getState().runs, useApp.getState().ws, "b")).toEqual({ from: "a", n: 2 });
    useApp.getState().commit((ws) => { ws.tabs[0].plots[0].signals.push(line("b/Speed"), line("b/RPM")); return ws; });
    expect(plotsFor(useApp.getState().runs, useApp.getState().ws, "b")).toBeNull();          // there already
  });
});

describe("a file outside an explicit link set", () => {
  it("is told why it is not followed, and one click links it and adds its signals - one Undo", async () => {
    useApp.getState().commit((ws) => { ws.tabs[0].plots[0].signals = [line("a/Speed"), line("a/RPM")]; return ws; });
    linkAB();
    await offerNewFile("c");
    const t = useApp.getState().toasts.find((x) => x.key === "ls-new-c")!;
    expect(t.text).toBe("c.csv is not among the linked files, so Link plots does not follow it - it has 2 of the signals in the plots.");
    expect(t.action!.label).toBe("Link it and add its 2 signals");
    const n = useApp.getState().past.length;
    await linkAndAdd("a", "c");
    const st = useApp.getState();
    expect(st.ws.linkSet).toEqual(["a", "b", "c"]);
    expect(st.ws.tabs[0].plots[0].signals.map((s) => s.sig)).toEqual(["a/Speed", "a/RPM", "c/Speed", "c/RPM"]);
    expect(st.past.length).toBe(n + 1);
    st.undo();
    expect(useApp.getState().ws.linkSet).toEqual(["a", "b"]);
    expect(useApp.getState().ws.tabs[0].plots[0].signals).toHaveLength(2);
  });
});

describe("the Join offer is a question", () => {
  it("runs of one system (the same names, together in time) are told apart from parts (other names)", () => {
    const rs = useApp.getState().runs;
    expect(looksLikeRuns(rs, ["a", "b"])).toBe(true);
    const parts = [run("p1", ["x", "y"], { start: 0, end: 10 }), run("p2", ["lat", "lon"], { start: 0, end: 10 })] as RunInfo[];
    expect(looksLikeRuns(parts, ["p1", "p2"])).toBe(false);
  });
  it("the question has both answers, the likelier first; Runs joins nothing and stops offering these files", async () => {
    askJoin([{ ids: ["a", "b"], name: "run", labels: ["a", "b"] }]);
    const q = useApp.getState().toasts.find((x) => x.key === "rg-offer")!;
    expect(q.action2?.label).toBe("Runs of one system");               // the same names: runs first
    expect(q.action?.label).toBe("One recording, in parts…");
    q.action!.run();
    expect(useApp.getState().joinFor).toBe("a");                        // the Join dialog, the set's files ticked
    useApp.setState({ joinHints: [{ ids: ["a", "b"], name: "run", labels: [] }] });
    notOneRecording([["b", "a"]]);
    expect(useApp.getState().joinHints).toEqual([]);
    expect(useApp.getState().ws.notJoined).toEqual(["a|b"]);           // in the workspace: the session keeps the answer
    expect(useApp.getState().ws.recordingGroups).toBeUndefined();
    vi.spyOn(api, "groupsSuggest").mockResolvedValue({ groups: [{ ids: ["a", "b"], name: "run", labels: [], why: [] }], flights: [] });
    expect(await joinCandidates()).toEqual([]);
    expect(useApp.getState().toasts.find((x) => x.key === "rg-offer")?.action?.label).toBe("Compare: where they parted");
  });
});
