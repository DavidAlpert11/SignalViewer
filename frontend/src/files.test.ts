// T1: sessions - old files keep opening (names of 1.20 logs, missing files, optional fields)
import { beforeEach, describe, expect, test, vi } from "vitest";
import { initialWorkspace, useApp } from "./store";
import { reset, run } from "./test/fixtures";

const restored = run("r1", ["ATT.Yaw [deg]", "BARO.Alt"], { format: "bin" });
vi.mock("./api", async (orig) => {
  const real = await orig<typeof import("./api")>();
  return { ...real, api: { ...real.api,
    restore: vi.fn(async () => ({ restored: [restored], missing: [{ id: "gone", path: "/old/gone.csv", name: "gone.csv" }] })),
    restoreDerived: vi.fn(async () => ({ failed: [] })),
    setTransformSpecs: vi.fn(async () => ({})),
    listRuns: vi.fn(async () => [restored]),
  } };
});
const { applyState, currentState, faultyNotes, legacyUnitNames } = await import("./files");

describe("legacyUnitNames (sessions of 1.20 and before)", () => {
  const runs = [{ id: "r1", format: "bin", signals: [{ name: "ATT.Yaw [deg]" }, { name: "MSG.Message" }] }];
  test("[degheading] / [UNKNOWN] become the names the log has now, keys too", () => {
    const st = { ws: { sig: "r1/ATT.Yaw [degheading]", other: "r1/MSG.Message [UNKNOWN]" }, transforms: { "r1/ATT.Yaw [degheading]": 1 } };
    expect(legacyUnitNames(st, runs)).toEqual({ ws: { sig: "r1/ATT.Yaw [deg]", other: "r1/MSG.Message" }, transforms: { "r1/ATT.Yaw [deg]": 1 } });
  });
  test("a name still there, another file, or not a .bin: unchanged", () => {
    expect(legacyUnitNames({ a: "r1/ATT.Yaw [deg]", b: "r2/X [UNKNOWN]" }, runs)).toEqual({ a: "r1/ATT.Yaw [deg]", b: "r2/X [UNKNOWN]" });
    expect(legacyUnitNames({ a: "r1/ATT.Yaw [degheading]" }, [{ ...runs[0], format: "csv" }])).toEqual({ a: "r1/ATT.Yaw [degheading]" });
  });
});

describe("applyState", () => {
  beforeEach(() => reset());
  test("an old session: its references mapped, a missing file's signals dropped, no new fields needed", async () => {
    const ws = initialWorkspace();
    ws.tabs[0].plots[0].signals = [
      { sig: "r1/ATT.Yaw [degheading]", color: "#000000", width: 1.5, scale: 1, offset: 0 },
      { sig: "gone/Speed", color: "#000000", width: 1.5, scale: 1, offset: 0 },
    ];
    ws.tabs[0].plots[0].xSignal = "gone/Time";
    await applyState({ ws, runs: [{ id: "r1", path: "/x.bin" }, { id: "gone", path: "/old/gone.csv" }] }, { announce: false });
    const p = useApp.getState().ws.tabs[0].plots[0];
    expect(p.signals.map((s) => s.sig)).toEqual(["r1/ATT.Yaw [deg]"]);
    expect(p.xSignal).toBeNull();
    expect(useApp.getState().past).toEqual([]);                       // opening a session is not an undo step
    expect(useApp.getState().toasts.some((t) => t.kind === "error")).toBe(true);    // "1 file not found" + Locate
    expect(useApp.getState().ws.report).toBeUndefined();               // 26.U4's verdict: optional
  });
  test("UX-1: a session's theme, language and text size are not taken (the user's / the computer's stay)", async () => {
    useApp.setState({ theme: "light", lang: "en", uiScale: 1 });
    await applyState({ ws: initialWorkspace(), runs: [], ui: { theme: "dark", lang: "he", uiScale: 1.25 } }, { announce: false });
    const s = useApp.getState();
    expect([s.theme, s.lang, s.uiScale]).toEqual(["light", "en", 1]);
  });
  test("zoom and cursors are saved and come back; a session without them opens with none", async () => {
    useApp.setState({ ranges: { t1: [144, 360] }, cursor: { on: true, dual: true, t1: 200, t2: 300 } });
    const saved = JSON.parse(JSON.stringify(currentState()));
    await applyState({ ...saved, runs: [] }, { announce: false });
    expect(useApp.getState().ranges).toEqual({ t1: [144, 360] });
    expect(useApp.getState().cursor).toEqual({ on: true, dual: true, t1: 200, t2: 300 });
    delete saved.view;
    await applyState({ ...saved, runs: [] }, { announce: false });
    expect(useApp.getState().ranges).toEqual({});
    expect(useApp.getState().cursor.on).toBe(false);
  });
  test("what is saved is what applyState reads back", async () => {
    useApp.setState({ runs: [restored] });
    const s = currentState();
    expect(Object.keys(s).sort()).toEqual(["derived", "journal", "runs", "transforms", "ui", "view", "ws"]);
    expect(s.runs[0]).toMatchObject({ id: "r1", path: restored.path });
  });
});

describe("faultyNotes (P3: one message type written with the wrong length)", () => {
  test("names the type and both lengths, en and he; an unreadable type; the readable share", () => {
    const rep = { faultyMessages: [{ name: "CTUN", declared: 43, written: 47 }, { name: "XKQ", declared: 20 }], readableShare: 0.624 };
    const en = faultyNotes(rep, "en");
    expect(en[0]).toContain("CTUN");
    expect(en[0]).toContain("47");
    expect(en[0]).toContain("43");
    expect(en[1]).toBe("Message XKQ could not be read and was left out");
    expect(en[2]).toBe("62 % of the log was readable");
    const he = faultyNotes(rep, "he");
    expect(he).toHaveLength(3);
    expect(he[0]).toContain("CTUN");
  });
  test("the owner's fault: more column names than values; a type with no format", () => {
    const en = faultyNotes({ faultyMessages: [{ name: "CTUN", names: 12, fields: 9 }, { name: "#141", written: 43, noFormat: true }] }, "en");
    expect(en[0]).toContain("CTUN lists 12 column names for 9 values");
    expect(en[1]).toBe("A message type with no format (#141, 43 bytes) was skipped; everything else is read.");
    expect(faultyNotes({ faultyMessages: [{ name: "CTUN", names: 12, fields: 9 }] }, "he")[0]).toContain("12");
  });
  test("a clean report: nothing", () => {
    expect(faultyNotes({}, "en")).toEqual([]);
  });
});
