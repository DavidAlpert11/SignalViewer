// RE2: the ready-made parts' library - made from what the open files have, in both languages (TM0: the ready reports
// are the server's - backend/tests/test_autoreport.py)
import { expect, test, vi } from "vitest";
import "./store";                  // the store first (its modules import each other)
import type { ReportScan } from "./api";
import { docOf, madeAs } from "./reportDoc";
import { fileBase, mapProfile, partCategories, putReady, readyReports, twoInOne } from "./reportReady";
import { resolveRef } from "./reportDoc";
import { translate } from "./i18n";
import { useApp } from "./store";
import { api } from "./api";
import { reset, run } from "./test/fixtures";
import { mapKinds } from "./mapProfile";
import type { Tab } from "./store";
import { rowsToMarkdown, tsvToMarkdown, usedAssets } from "./reportPaste";

const SCAN: ReportScan = {
  files: [{ id: "a", name: "mission_ref.csv" }, { id: "b", name: "mission_gust.csv" }],
  pairs: [{ setpoint: "ctrl.roll_cmd [deg]", measured: "ctrl.roll [deg]", file: "mission_ref.csv" },
    { setpoint: "ctrl.roll_cmd [deg]", measured: "ctrl.roll [deg]", file: "mission_gust.csv" }],
  objects: [{ name: "sim", cls: "truth", pos: "lla" }, { name: "nav", cls: "navigation", pos: "lla" }],
  reference: "sim", base: "mission_ref.csv", states: [{ name: "mission.phase", file: "mission_ref.csv" }], tracks: 2,
};
const ONE: ReportScan = { files: [{ id: "a", name: "bench.csv" }], pairs: [], objects: [], reference: null, base: "bench.csv", states: [], tracks: 0 };

test("the categories: one entry per part, a pair once however many files have it, the choices written only when changed", () => {
  const c = partCategories(SCAN, "en");
  const of = (id: string, scan = SCAN, lang: "en" | "he" = "en", choice = {}) => partCategories(scan, lang, choice).find((x) => x.id === id)!;
  expect(c.map((x) => x.id)).toEqual(["summary", "requirements", "tracking", "navigation", "scenario", "compare", "messages", "chain", "sweep", "session"]);
  expect(of("messages").empty).toBeTruthy();                          // no byte stream: the category says so
  // RP-1: a part's options are not entries of their own (the `?` help has them): one line for all pairs, one per pair
  expect(of("tracking").parts.map((p) => p.insert)).toEqual(["[[tracking]]", "[[tracking ctrl.roll | top 1]]"]);
  expect(of("navigation").parts.map((p) => p.insert)).toEqual(["[[navigation]]"]);
  expect(of("navigation", SCAN, "en", { reference: "nav" }).parts.map((p) => p.insert)).toEqual(["[[navigation | ref nav]]"]);
  expect(of("compare", SCAN, "en", { base: "mission_gust.csv" }).parts[0].insert).toBe("[[differences | base mission_gust.csv]]");
  // TR18: the top N and the tolerance written only when not the part's own (top 6, 2 %)
  expect(of("compare", SCAN, "en", { top: 6, small: 2 }).parts.map((p) => p.insert)).toEqual(["[[differences]]", "[[parted]]"]);
  expect(of("compare", SCAN, "en", { base: "mission_gust.csv", top: 12, small: 0.5 }).parts[0].insert)
    .toBe("[[differences | base mission_gust.csv, top 12, small 0.5%]]");
  expect(of("tracking", ONE, "he").empty).toBeTruthy();
  expect(of("requirements").empty).toBeTruthy();                      // no checks file: no requirements part
  expect(of("compare", ONE, "he").parts).toEqual([]);
  // IV7: Where they parted names its two of three files
  const three: ReportScan = { ...SCAN, files: [...SCAN.files, { id: "c", name: "third run.csv", span: [0, 400] }] };
  expect(of("compare", three).parts.map((p) => p.insert)).toContain("[[parted mission_ref.csv mission_gust.csv]]");
});

test("RP-1: two files with one object each - the navigation part names its reference (nothing to compare inside one file)", () => {
  const two: ReportScan = { ...SCAN, objects: [{ name: "a.csv:GPS", cls: "receiver", pos: "lla", file: "a.csv" }, { name: "b.csv:GPS", cls: "receiver", pos: "lla", file: "b.csv" }], reference: "a.csv:GPS" };
  expect(twoInOne(two)).toBe(false);
  expect(partCategories(two, "en").find((x) => x.id === "navigation")!.parts[0].insert).toBe("[[navigation | ref a.csv:GPS]]");
  expect(twoInOne({ ...two, objects: two.objects.map((o) => ({ ...o, file: "a.csv" })) })).toBe(true);
  expect(twoInOne(SCAN)).toBe(true);                                  // an older scan (no file on its objects): as before
});

test("RP-1: a part that needs something is offered only then; the session's parts have labels", () => {
  const ins = (id: string, scan: ReportScan, choice = {}) => partCategories(scan, "en", choice).find((x) => x.id === id)!.parts.map((p) => p.insert);
  const three: ReportScan = { ...SCAN, files: [...SCAN.files, { id: "c", name: "c.csv" }] };
  const five: ReportScan = { ...SCAN, files: [...three.files, { id: "d", name: "d.csv" }, { id: "e", name: "e.csv" }] };
  expect(ins("compare", SCAN)).not.toContain("[[runs]]");              // a campaign is three runs or more
  expect(ins("compare", three)).toEqual(expect.arrayContaining(["[[runs]]", "[[campaign]]"]));
  expect(ins("compare", three)).not.toContain("[[runs why]]");
  expect(ins("compare", five)).toContain("[[runs why]]");
  expect(ins("compare", SCAN)).not.toContain("[[fidelity]]");          // only with a tolerances file beside the pair
  expect(ins("compare", { ...SCAN, tolerances: true })).toContain("[[fidelity]]");
  expect(ins("compare", { ...three, tolerances: true })).not.toContain("[[fidelity]]");
  expect(ins("compare", SCAN)).not.toContain("[[comparison]]");        // verdicts that changed: only with criteria
  expect(ins("compare", { ...SCAN, checks: 2 })).toContain("[[comparison]]");
  expect(ins("compare", SCAN, { profile: "drone", base: "mission_gust.csv" })).toContain("[[comparison | base mission_gust.csv]]");
  expect(ins("summary", ONE)).toEqual(["[[bottomline]]", "[[health]]", "[[verdicts]]", "[[quality]]", "[[method]]", "[[profile]]"]);
  expect(ins("summary", { ...ONE, checks: 1 })).toContain("[[coverage]]");
  expect(ins("summary", ONE, { profile: "drone" })).toEqual(expect.arrayContaining(["[[coverage]]", "[[profile drone]]"]));
  expect(ins("session", ONE)).toEqual(["[[notes]]", "[[findings]]"]);
  expect(ins("session", ONE, { session: { verdict: true, process: true, investigation: true } })).toEqual(["[[notes]]", "[[findings]]", "[[investigation]]", "[[process]]", "[[verdict]]"]);
  for (const lang of ["en", "he"] as const)
    for (const p of partCategories(ONE, lang, { session: { verdict: true, process: true, investigation: true } }).find((x) => x.id === "session")!.parts)
      expect(p.label).not.toMatch(/^[a-z]+$/);                        // a label in words, not the raw name
});

// what the library listed before RP-1 (2026-12-22): saved reports, report templates and typed text hold these
const OLD_INSERTS = ["[[requirements]]", "[[requirements | table]]", "[[tracking]]", "[[tracking | table]]", "[[tracking | tol 2, outside 1%]]",
  "[[tracking ctrl.roll | top 1]]", "[[navigation]]", "[[navigation | position]]", "[[navigation | velocity]]", "[[navigation | attitude]]", "[[navigation | table]]",
  "[[overview]]", "[[states]]", "[[states mission.phase]]", "[[stretches {Signal} > 0; Signal]]", "[[trajectory]]", "[[trajectory | 3d]]", "[[moments]]",
  "[[changed bench.csv | from 2.5, to 5]]", "[[differences]]", "[[differences | table]]", "[[runs]]", "[[runs why]]", "[[parted]]", "[[parted | table]]",
  "[[comparison]]", "[[fidelity]]", "[[campaign]]", "[[runs max Signal]]", "[[messages]]", "[[messages | table]]", "[[chain]]", "[[chain method]]", "[[chain table]]",
  "[[chain strip]]", "[[chain sixdof]]", "[[chain fidelity]]", "[[chain identify]]", "[[chain response]]", "[[chain imu]]",
  "[[profile generic]]", "[[profile drone]]", "[[bottomline]]", "[[verdicts]]", "[[coverage]]", "[[quality]]", "[[method]]", "[[regression report.results.json]]",
  "[[answer]]", "[[summary]]", "[[health]]", "[[toc]]", "[[notes]]", "[[findings]]", "[[investigation]]", "[[process]]", "[[verdict]]"];

test("RP-1 backward compatibility: everything the library used to insert still reads (a part or a special, never an error)", () => {
  reset([run("a", ["x", "y"])]);
  const ws = useApp.getState().ws;
  for (const ins of OLD_INSERTS) {
    const r = resolveRef(ws, ins.slice(2, -2), "en");
    expect([ins, r.kind]).toEqual([ins, /^\[\[(notes|findings|investigation|process|verdict)\]\]$/.test(ins) ? "special" : "part"]);
  }
  for (const lang of ["en", "he"] as const) {                         // what left the list is said in the `?` help
    const help = translate(lang, "rdHelpText") + translate(lang, "rdHelpMore");
    for (const w of ["tracking | table", "tracking | tol", "navigation | position", "differences | table", "runs max", "changed", "regression", "chain strip", "chain imu", "answer", "summary"])
      expect([w, help.includes(`[[${w}`)]).toEqual([w, true]);
  }
});

test("a ready report takes the place of the one that is there, one Undo; it is the app's until somebody writes in it", () => {
  useApp.setState({ runs: [{ id: "r1", name: "a.csv", path: "/a.csv", format: "csv", start: 0, end: 1, signals: [] }, { id: "r2", name: "b.csv", path: "/b.csv", format: "csv", start: 0, end: 1, signals: [] }] as never, toasts: [] });
  const doc = () => useApp.getState().ws.report?.doc;
  putReady("# One\n", "en", "auto");
  expect([doc()?.text, madeAs(useApp.getState().ws), doc()?.about?.length, useApp.getState().toasts.length]).toEqual(["# One\n", "auto", 2, 0]);
  putReady("# Two\n", "en", "compare", [useApp.getState().runs[1]]);
  expect([doc()?.text, madeAs(useApp.getState().ws), doc()?.about?.map((x) => x.name)]).toEqual(["# Two\n", "compare", ["b.csv"]]);
  expect(useApp.getState().toasts.at(-1)?.action).toBeTruthy();
  useApp.getState().undo();
  expect(doc()?.text).toBe("# One\n");
  useApp.getState().commit((w) => { w.report!.doc = docOf(w, "# One, by me\n"); return w; });
  expect(madeAs(useApp.getState().ws)).toBeNull();
});

test("tables pasted from a spreadsheet; pipes escaped; only the pictures the text uses are kept", () => {
  expect(tsvToMarkdown("Run\tMax roll\nA\t12.5\nB\t9|1\n")).toBe("| Run | Max roll |\n|---|---|\n| A | 12.5 |\n| B | 9\\|1 |");
  expect(tsvToMarkdown("just a line\nand another")).toBeNull();
  expect(rowsToMarkdown([["a", "b", "c"], ["1"]])).toBe("| a | b | c |\n|---|---|---|\n| 1 |  |  |");
  const a = { name: "x", mime: "image/png", data: "AAAA", w: 1, h: 1 };
  expect(Object.keys(usedAssets("![x](asset:ab12) text", { ab12: a, cd34: a }))).toEqual(["ab12"]);
});

test("COH-5: the Sweeps category - the open answer's name, or empty", () => {
  const none = partCategories(ONE, "en").find((x) => x.id === "sweep")!;
  expect(none.empty).toBeTruthy();
  expect(none.parts).toEqual([]);
  const open = partCategories(ONE, "he", { sweep: "wing_sweep" }).find((x) => x.id === "sweep")!;
  expect(open.empty).toBeUndefined();
  expect(open.found).toContain("wing_sweep");
  expect(open.parts.map((p) => p.insert)).toEqual(["[[sweep]]", "[[sweep auto]]", "[[sweep | table]]", "[[sweep why COLUMN]]"]);
});

test("a report's file name: no '…', never cut inside a name or an open bracket", () => {
  expect(fileBase("Verification report - 6 runs (s01_cohen.csv … s06_friedman.csv)")).toBe("Verification report - 6 runs (s01_cohen - s06_friedman)");      // (a recording's ending is not said in it)
  expect(fileBase("Verification report - 6 runs (s01_cohen_morning.csv … s06_friedman_evening.csv)")).toBe("Verification report - 6 runs");
  expect(fileBase("Flight 12: the climb")).toBe("Flight 12_ the climb");
  expect(fileBase("a".repeat(30) + " " + "b".repeat(40)).length).toBe(30);
});

// TM0: the ready reports are built by the server (backend/tests/test_autoreport.py) - here only the library's parts
test("the library's parts for byte streams, a checks file and the chain", () => {
  const streams = { ...ONE, streams: [{ name: "tx_byte", file: "link.csv", count: 1829 }, { name: "byte RX", file: "mixed.csv", count: 1738 }] };
  const msg = partCategories(streams, "en").find((x) => x.id === "messages")!;
  expect(msg.empty).toBeUndefined();
  expect(msg.parts.map((p) => p.insert)).toEqual(["[[messages]]", "[[messages | table]]", "[[messages tx_byte]]", "[[messages byte RX]]"]);
  const req = partCategories({ ...ONE, checks: 1 }, "en").find((x) => x.id === "requirements")!;
  expect(req.parts.map((p) => p.insert)).toEqual(["[[requirements]]", "[[requirements | table]]"]);
  const scan = { ...SCAN, chain: ["mission_run.csv"] };
  const cat = partCategories(scan, "en").find((c) => c.id === "chain")!;
  // RP-1: every stage, the final table, one stage - the strip, the method, the response, the IMU alone, the fit and the
  // fidelity come with the ready report *Flight end to end* (typed, they still read: the backward-compatibility test)
  expect(cat.parts.map((p) => p.insert)).toEqual(["[[chain]]", "[[chain table]]", "[[chain sixdof]]", "[[chain model]]", "[[chain sensors]]",
    "[[chain navigation]]", "[[chain guidance]]", "[[chain control]]", "[[chain actuators]]", "[[chain mixer]]"]);
  // IN: the mission only with a site file
  const two = partCategories({ ...scan, chain: ["sim.csv", "field.csv"], site: true }, "en").find((c) => c.id === "chain")!.parts.map((p) => p.insert);
  expect(two.slice(-2)).toEqual(["[[chain mixer]]", "[[chain mission]]"]);
});

test("TM4: the map's objects choose the profile only when set to a kind other than the default", () => {
  expect(mapProfile(["aircraft", "aircraft"])).toBeUndefined();
  expect(mapProfile(["aircraft", "ship", "ship", "drone"])).toBe("ship");
  expect(mapProfile([])).toBeUndefined();
  // AF2: the kinds End to end sends - the objects shown on every map, a hidden one left out
  const tabs = [{ plots: [{ objects: [{ kind: "drone" }, { kind: "ship", hidden: true }] }, {}] }, { plots: [{ objects: [{ kind: "drone" }] }] }];
  expect(mapProfile(mapKinds(tabs as unknown as Tab[]))).toBe("drone");
});

test("the Comparison report is told when the two files look like runs of one set-up (the Join question's rule)", async () => {
  const spy = vi.spyOn(api, "reportReady").mockResolvedValue({ reports: [] });
  reset([run("a", ["x", "y"]), run("b", ["x", "y"])]);                        // the same names, the same span: runs
  await readyReports(SCAN, "en");
  expect(spy.mock.calls[0][2].runs).toBe(true);
  reset([run("a", ["x", "y"]), run("b", ["p", "q"])]);                        // nothing in common: parts, not runs
  await readyReports(SCAN, "en");
  expect(spy.mock.calls[1][2].runs).toBe(false);
  spy.mockRestore();
});

test("each part that compares files says the question it answers, in both languages", () => {
  const many: ReportScan = { ...SCAN, checks: 2, tolerances: true };
  const c = partCategories(many, "en");
  const cmp = c.find((x) => x.id === "compare")!.parts.map((p) => p.insert);
  expect(cmp).toEqual(["[[differences]]", "[[parted]]", "[[comparison]]", "[[fidelity]]"]);
  for (const lang of ["en", "he"] as const)
    for (const p of partCategories({ ...many, files: [...many.files, { id: "c", name: "c.csv" }] }, lang).find((x) => x.id === "compare")!.parts.filter((x) => /comparison|fidelity|campaign/.test(x.insert)))
      expect(p.title && p.title.length > 30).toBe(true);
});
