// RE2: the ready-made parts' library - made from what the open files have, in both languages (TM0: the ready reports
// are the server's - backend/tests/test_autoreport.py)
import { expect, test, vi } from "vitest";
import "./store";                  // the store first (its modules import each other)
import type { ReportScan } from "./api";
import { fileBase, mapProfile, partCategories, readyInsert, readyReports } from "./reportReady";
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

test("the categories: each part one insert, a pair once however many files have it, the choices written only when changed", () => {
  const c = partCategories(SCAN, "en");
  expect(c.map((x) => x.id)).toEqual(["requirements", "tracking", "navigation", "scenario", "compare", "messages", "chain", "sweep", "profile", "summary"]);
  expect(c[5].empty).toBeTruthy();                                  // no byte stream: the category says so
  const trk = c[1].parts.map((p) => p.insert);
  expect(trk).toContain("[[tracking]]");
  expect(trk.filter((x) => x.startsWith("[[tracking ctrl.roll"))).toEqual(["[[tracking ctrl.roll | top 1]]"]);
  expect(c[2].parts[0].insert).toBe("[[navigation]]");
  expect(partCategories(SCAN, "en", { reference: "nav" })[2].parts.map((p) => p.insert)).toContain("[[navigation | ref nav, position]]");
  expect(partCategories(SCAN, "en", { base: "mission_gust.csv" })[4].parts[0].insert).toBe("[[differences | base mission_gust.csv]]");
  // TR18: the top N and the tolerance written only when not the part's own (top 6, 2 %); the table after them
  expect(partCategories(SCAN, "en", { top: 6, small: 2 })[4].parts.map((p) => p.insert)).toEqual(["[[differences]]", "[[differences | table]]", "[[runs]]",
    "[[parted]]", "[[parted | table]]", "[[comparison]]", "[[fidelity]]", "[[campaign]]"]);
  expect(partCategories(SCAN, "en", { base: "mission_gust.csv", top: 12, small: 0.5 })[4].parts[1].insert)
    .toBe("[[differences | base mission_gust.csv, top 12, small 0.5%, table]]");
  const none = partCategories(ONE, "he");
  expect(none[1].empty).toBeTruthy();
  expect(c[0].empty).toBeTruthy();                                  // no checks file: no requirements part
  expect(none[4].parts).toEqual([]);
  // IV7: What changed for any file (a moment inside it, to edit); Where they parted names its two of three files
  expect(none[3].parts.map((p) => p.insert)).toContain("[[changed bench.csv | from 2.5, to 5]]");
  const three: ReportScan = { ...SCAN, files: [...SCAN.files, { id: "c", name: "third run.csv", span: [0, 400] }] };
  expect(partCategories(three, "en")[4].parts.map((p) => p.insert)).toContain("[[parted mission_ref.csv mission_gust.csv]]");
  expect(partCategories({ ...three, files: [three.files[2]] }, "he")[3].parts.map((p) => p.insert)).toContain('[[changed "third run.csv" | from 100, to 200]]');
});

test("a ready report replaces an untouched report, else goes in without its title", () => {
  expect(readyInsert("# T\n\n[[summary]]\n", true)).toEqual({ replace: true, text: "# T\n\n[[summary]]\n" });
  expect(readyInsert("# T\n\n[[summary]]\n", false)).toEqual({ replace: false, text: "[[summary]]\n" });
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
  expect(fileBase("Verification report - 6 runs (s01_cohen.csv … s06_friedman.csv)")).toBe("Verification report - 6 runs");
  expect(fileBase("Flight 12: the climb")).toBe("Flight 12_ the climb");
  expect(fileBase("a".repeat(30) + " " + "b".repeat(40)).length).toBe(30);
});

// TM0: the ready reports are built by the server (backend/tests/test_autoreport.py) - here only the library's parts
test("the library's parts for byte streams, a checks file and the chain", () => {
  const streams = { ...ONE, streams: [{ name: "tx_byte", file: "link.csv", count: 1829 }, { name: "byte RX", file: "mixed.csv", count: 1738 }] };
  const msg = partCategories(streams, "en").find((x) => x.id === "messages")!;
  expect(msg.empty).toBeUndefined();
  expect(msg.parts.map((p) => p.insert)).toEqual(["[[messages]]", "[[messages | table]]", "[[messages tx_byte]]", "[[messages byte RX]]"]);
  const req = partCategories({ ...ONE, checks: 1 }, "en")[0];
  expect(req.id).toBe("requirements");
  expect(req.parts.map((p) => p.insert)).toEqual(["[[requirements]]", "[[requirements | table]]"]);
  const scan = { ...SCAN, chain: ["mission_run.csv"] };
  const cat = partCategories(scan, "en").find((c) => c.id === "chain")!;
  expect(cat.parts.map((p) => p.insert)).toEqual(["[[chain]]", "[[chain method]]", "[[chain table]]", "[[chain strip]]", "[[chain sixdof]]", "[[chain model]]", "[[chain sensors]]",
    "[[chain navigation]]", "[[chain guidance]]", "[[chain control]]", "[[chain actuators]]", "[[chain mixer]]", "[[chain identify]]", "[[chain response]]", "[[chain imu]]"]);
  // IN: the mission only with a site file; the model against reality with two recordings
  const two = partCategories({ ...scan, chain: ["sim.csv", "field.csv"], site: true }, "en").find((c) => c.id === "chain")!.parts.map((p) => p.insert);
  expect(two.slice(-6)).toEqual(["[[chain mixer]]", "[[chain mission]]", "[[chain fidelity]]", "[[chain identify]]", "[[chain response]]", "[[chain imu]]"]);
  const sum = partCategories(ONE, "en").find((x) => x.id === "summary")!;
  expect(sum.parts.map((p) => p.insert)).toEqual(["[[bottomline]]", "[[verdicts]]", "[[coverage]]", "[[quality]]", "[[method]]", "[[regression report.results.json]]", "[[answer]]", "[[summary]]", "[[health]]", "[[toc]]"]);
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

test("the library offers every part that compares files and the verification's regression", () => {
  const c = partCategories(SCAN, "en");
  const cmp = c.find((x) => x.id === "compare")!.parts.map((p) => p.insert);
  expect(cmp).toEqual(expect.arrayContaining(["[[differences]]", "[[parted]]", "[[runs]]", "[[comparison]]", "[[fidelity]]", "[[campaign]]"]));
  expect(partCategories(SCAN, "en", { base: "mission_gust.csv" }).find((x) => x.id === "compare")!.parts.map((p) => p.insert)).toContain("[[comparison | base mission_gust.csv]]");
  const three: ReportScan = { ...SCAN, files: [...SCAN.files, { id: "c", name: "third.csv" }] };
  expect(partCategories(three, "en").find((x) => x.id === "compare")!.parts.map((p) => p.insert)).not.toContain("[[fidelity]]");  // a pair only
  expect(c.find((x) => x.id === "summary")!.parts.map((p) => p.insert)).toContain("[[regression report.results.json]]");
  for (const lang of ["en", "he"] as const)                                   // each says the question it answers
    for (const p of partCategories(SCAN, lang).find((x) => x.id === "compare")!.parts.filter((x) => /comparison|fidelity|campaign/.test(x.insert)))
      expect(p.title && p.title.length > 30).toBe(true);
});
