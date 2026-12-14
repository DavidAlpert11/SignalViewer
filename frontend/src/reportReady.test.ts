// RE2: the ready-made parts' library and the ready reports - made from what the open files have, in both languages
import { expect, test } from "vitest";
import "./store";                  // the store first (its modules import each other)
import type { ReportScan } from "./api";
import { checkArgs, fileBase, partCategories, readyInsert, readyReports, readyText } from "./reportReady";
import AUTO_TEXT from "../../backend/tests/data/auto_text.json";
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
  expect(c.map((x) => x.id)).toEqual(["requirements", "tracking", "navigation", "scenario", "compare", "messages", "chain", "sweep", "summary"]);
  expect(c[5].empty).toBeTruthy();                                  // no byte stream: the category says so
  const trk = c[1].parts.map((p) => p.insert);
  expect(trk).toContain("[[tracking]]");
  expect(trk.filter((x) => x.startsWith("[[tracking ctrl.roll"))).toEqual(["[[tracking ctrl.roll | top 1]]"]);
  expect(c[2].parts[0].insert).toBe("[[navigation]]");
  expect(partCategories(SCAN, "en", { reference: "nav" })[2].parts.map((p) => p.insert)).toContain("[[navigation | ref nav, position]]");
  expect(partCategories(SCAN, "en", { base: "mission_gust.csv" })[4].parts[0].insert).toBe("[[differences | base mission_gust.csv]]");
  // TR18: the top N and the tolerance written only when not the part's own (top 6, 2 %); the table after them
  expect(partCategories(SCAN, "en", { top: 6, small: 2 })[4].parts.map((p) => p.insert)).toEqual(["[[differences]]", "[[differences | table]]", "[[runs]]"]);
  expect(partCategories(SCAN, "en", { base: "mission_gust.csv", top: 12, small: 0.5 })[4].parts[1].insert)
    .toBe("[[differences | base mission_gust.csv, top 12, small 0.5%, table]]");
  expect(readyText("compare", SCAN, "en", { top: 10, small: 5 })).toContain("[[differences | top 10, small 5%]]");
  const none = partCategories(ONE, "he");
  expect(none[1].empty).toBeTruthy();
  expect(c[0].empty).toBeTruthy();                                  // no checks file: no requirements part
  expect(none[4].parts).toEqual([]);
});

test("MSG1: byte streams found - the Messages category, the Link review, the automatic report's section", () => {
  const scan = { ...ONE, streams: [{ name: "tx_byte", file: "link.csv", count: 1829 }, { name: "byte RX", file: "mixed.csv", count: 1738 }] };
  const cat = partCategories(scan, "en").find((x) => x.id === "messages")!;
  expect(cat.empty).toBeUndefined();
  expect(cat.parts.map((p) => p.insert)).toEqual(["[[messages]]", "[[messages | table]]", "[[messages tx_byte]]", "[[messages byte RX]]"]);
  expect(readyReports(scan, "en").map((r) => r.id)).toContain("messages");
  const text = readyText("messages", scan, "en");
  expect(text).toContain("[[messages]]");
  expect(text).not.toContain("[[tracking]]");
  expect(readyText("auto", scan, "en")).toContain("[[messages]]");
  expect(readyText("auto", ONE, "en")).not.toContain("[[messages]]");
});

test("ready reports: only the ones that fit; the automatic one has only parts that found something", () => {
  expect(readyReports(SCAN, "en").map((r) => r.id)).toEqual(["auto", "control", "navigation", "compare", "fullTest", "lab"]);
  expect(readyReports(ONE, "en").map((r) => r.id)).toEqual(["auto", "fullTest", "lab"]);
  const full = readyText("auto", SCAN, "en");
  for (const p of ["[[summary]]", "[[states]]", "[[trajectory]]", "[[moments | quiet]]", "[[tracking]]", "[[navigation]]", "[[differences]]"]) expect(full).toContain(p);
  const bare = readyText("auto", ONE, "he");
  expect(bare).toContain("[[moments | quiet]]");
  expect(bare).toContain("[[overview]]");                                  // any recording: its overview
  for (const p of ["[[tracking]]", "[[navigation]]", "[[differences]]", "[[states]]"]) expect(bare).not.toContain(p);
  expect(bare.startsWith("# דוח ניסוי - bench.csv")).toBe(true);
  expect(readyText("compare", SCAN, "en", { base: "mission_gust.csv" })).toContain("[[differences | base mission_gust.csv]]");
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

test("CC15: a checks file with the files - the Requirements category and the Verification report", () => {
  const scan = { ...ONE, checks: 1 };
  const cat = partCategories(scan, "en")[0];
  expect(cat.id).toBe("requirements");
  expect(cat.parts.map((p) => p.insert)).toEqual(["[[requirements]]", "[[requirements | table]]"]);
  expect(readyReports(scan, "en").map((r) => r.id)).toEqual(["auto", "verification", "fullTest", "lab"]);
  expect(readyReports(ONE, "en").map((r) => r.id)).not.toContain("verification");
  const text = readyText("verification", scan, "en");
  expect(text.startsWith("# Verification report - bench.csv")).toBe(true);
  expect(text.indexOf("[[requirements]]")).toBeLessThan(text.indexOf("[[overview | table]]"));
  expect(text).toContain("signalviewer-cli check bench.csv");
  expect(readyText("verification", scan, "he")).toContain("# דוח אימות");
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

test("RT1: the three templates - offered by what is open, generic parts only, a section per Sweeps table when several", () => {
  expect(readyReports(SCAN, "en").map((r) => r.id)).toContain("fullTest");
  expect(readyReports(SCAN, "en").map((r) => r.id)).not.toContain("sweeps");
  expect(readyReports({ ...ONE, files: [] }, "en", ["drone_tuning"]).map((r) => r.id)).toEqual(["auto", "sweeps"]);
  expect(readyReports(SCAN, "en", ["drone_tuning"]).map((r) => r.id).slice(-2)).toEqual(["sweeps", "combined"]);
  const full = readyText("fullTest", { ...SCAN, checks: 1 }, "en");
  for (const p of ["[[overview]]", "[[requirements]]", "[[states]]", "[[trajectory]]", "[[moments]]", "[[tracking]]", "[[navigation]]", "[[differences]]", "signalviewer-cli check"])
    expect(full).toContain(p);
  expect(full).not.toContain("[[sweep");
  expect(full).not.toContain("mission_ref.csv - ");                // no file in the title: a template for the next flight
  // one table: plain [[sweep]] (a template kept from it works with any table); several: each by its name
  const one = readyText("sweeps", ONE, "he", { sweeps: ["drone_tuning"] });
  expect(one).toContain("[[sweep]]");
  expect(one).not.toContain("[[overview]]");
  const two = readyText("combined", SCAN, "en", { sweeps: ["drone_tuning", "drone_tuning_refine", "bad|name"] });
  expect(two).toContain("### drone_tuning\n\n[[sweep drone_tuning]]");
  expect(two).toContain("[[sweep drone_tuning_refine]]");
  expect(two).not.toContain("bad|name");
  expect(two.indexOf("[[sweep drone_tuning]]")).toBeLessThan(two.indexOf("[[overview]]"));
});

test("N16: the chain end to end - its category, its ready report with a section per stage and the final table", () => {
  const scan = { ...SCAN, chain: ["mission_run.csv"] };
  expect(readyReports(scan, "en").map((r) => r.id)).toContain("chain");
  expect(readyReports(SCAN, "en").map((r) => r.id)).not.toContain("chain");
  const cat = partCategories(scan, "en").find((c) => c.id === "chain")!;
  expect(cat.parts.map((p) => p.insert)).toEqual(["[[chain]]", "[[chain method]]", "[[chain table]]", "[[chain strip]]", "[[chain sixdof]]", "[[chain model]]", "[[chain sensors]]",
    "[[chain navigation]]", "[[chain guidance]]", "[[chain control]]", "[[chain actuators]]", "[[chain mixer]]", "[[chain identify]]"]);
  // IN: the mission only with a site file; the model against reality with two recordings
  const two = partCategories({ ...scan, chain: ["sim.csv", "field.csv"], site: true }, "en").find((c) => c.id === "chain")!.parts.map((p) => p.insert);
  expect(two.slice(-4)).toEqual(["[[chain mixer]]", "[[chain mission]]", "[[chain fidelity]]", "[[chain identify]]"]);
  const both = readyText("chain", { ...scan, chain: ["sim.csv", "field.csv"], site: true }, "en");
  expect(both.indexOf("[[chain mission]]")).toBeLessThan(both.indexOf("[[chain fidelity]]"));
  expect(both.indexOf("[[chain fidelity]]")).toBeLessThan(both.indexOf("[[chain identify]]"));
  expect(both.indexOf("[[chain identify]]")).toBeLessThan(both.indexOf("[[chain table]]"));
  const text = readyText("chain", scan, "he");
  expect(text.indexOf("[[chain method]]")).toBeGreaterThan(0);                    // IN8: the method before any result
  expect(text.indexOf("[[chain method]]")).toBeLessThan(text.indexOf("[[chain sixdof]]"));
  expect(text.indexOf("[[chain strip]]")).toBeLessThan(text.indexOf("[[chain method]]"));        // RP4: the stages in one line, first
  expect(text.startsWith("# השרשרת מקצה לקצה - mission_run.csv")).toBe(true);
  expect(text.indexOf("[[chain sixdof]]")).toBeLessThan(text.indexOf("[[chain mixer]]"));
  expect(text.indexOf("[[chain mixer]]")).toBeLessThan(text.indexOf("[[chain table]]"));
  expect(readyText("fullTest", scan, "en")).toContain("[[chain]]");
});

test("1.50: the automatic report is everything found - the requirements, the automatic check, the chain's table", () => {
  const bare = readyText("auto", ONE, "en");
  expect(bare).toContain("## The automatic check\n\n[[health | quiet]]");                 // any recording
  expect(bare.indexOf("[[overview]]")).toBeLessThan(bare.indexOf("[[health | quiet]]"));
  for (const p of ["[[requirements]]", "[[chain table]]"]) expect(bare).not.toContain(p);
  const all = readyText("auto", { ...SCAN, checks: 1, chain: ["mission_ref.csv"] }, "en");
  expect(all.indexOf("[[summary]]")).toBeLessThan(all.indexOf("[[requirements]]"));
  expect(all.indexOf("[[requirements]]")).toBeLessThan(all.indexOf("[[overview]]"));    // the verdict before the recording
  expect(all).toContain("[[chain table]]");
  expect(all).not.toContain("[[chain sixdof]]");                                  // the whole chain is End to end's
  expect(readyText("auto", { ...ONE, checks: 1 }, "he")).toContain("## הבדיקה האוטומטית");
  expect(readyText("fullTest", ONE, "en")).toContain("[[health]]");
  expect(readyText("control", SCAN, "en")).not.toContain("[[health]]");
  const cat = partCategories(ONE, "en").find((x) => x.id === "summary")!;
  expect(cat.parts.map((p) => p.insert)).toEqual(["[[answer]]", "[[summary]]", "[[health]]", "[[toc]]"]);
});

test("1.50: several runs - the parts from three files, what sets some apart from five, the ready report", () => {
  const more = (n: number): ReportScan => ({ ...SCAN, files: Array.from({ length: n }, (_x, i) => ({ id: `r${i}`, name: `run_${i + 1}.csv` })) });
  const cmp = (n: number) => partCategories(more(n), "en").find((c) => c.id === "compare")!.parts.map((p) => p.insert).slice(2);
  expect(cmp(3)).toEqual(["[[runs]]", "[[runs max ctrl.roll]]"]);
  expect(cmp(5)).toEqual(["[[runs]]", "[[runs why]]", "[[runs max ctrl.roll]]"]);       // fewer than five: any number splits them by chance
  expect(readyReports(SCAN, "en").map((r) => r.id)).not.toContain("runs");           // two files: Comparison is the report
  expect(readyReports(more(3), "en").map((r) => r.id)).toContain("runs");
  const text = readyText("runs", more(5), "en");
  expect(text.startsWith("# Runs review - 5 runs (run_1.csv … run_5.csv)")).toBe(true);
  expect(text).toContain("## The runs side by side\n\n[[runs]]\n\n## What sets the different runs apart\n\n[[runs why]]\n\n## Differences between the files\n\n[[differences]]");
  expect(readyText("runs", more(3), "en")).not.toContain("[[runs why]]");
  expect(readyText("auto", more(5), "en")).toContain("[[runs why]]");
  expect(readyText("auto", SCAN, "en")).not.toContain("[[runs");
  expect(readyText("runs", more(5), "he")).toContain("## מה מייחד את הריצות השונות");
});

// the command line's `report --auto` writes the same text (backend/app/autoreport.py auto_text): one fixture, read
// by this test and by backend/tests/test_autoreport.py - change readyText and write it again:
//   SV_WRITE_FIXTURE=1 npx vitest run src/reportReady.test.ts
test("1.50: the automatic report's text is the one the command line writes (the shared fixture)", async () => {
  // node's fs / env only when writing the fixture (the app's tsconfig has no node types)
  const env = (globalThis as unknown as { process?: { env: Record<string, string | undefined> } }).process?.env ?? {};
  const scans: Record<string, ReportScan> = {
    one: ONE, two: SCAN,
    five: { ...SCAN, files: Array.from({ length: 5 }, (_x, i) => ({ id: `r${i}`, name: `run_${i + 1}.csv` })) },
    all: { ...SCAN, files: [...SCAN.files, { id: "c", name: "c.csv" }], checks: 2, chain: ["mission_ref.csv"], streams: [{ name: "uart", file: "c.csv", count: 12 }] },
  };
  const made = Object.entries(scans).flatMap(([name, scan]) => (["auto", "runs"] as const).flatMap((kind) => (["en", "he"] as const).map((lang) =>
    ({ name, kind, lang, scan, text: readyText(kind, scan, lang) }))));
  if (env.SV_WRITE_FIXTURE) {
    const fs = await import(/* @vite-ignore */ ["node", "fs"].join(":")) as { writeFileSync: (p: URL, d: string) => void };
    fs.writeFileSync(new URL("../../backend/tests/data/auto_text.json", import.meta.url), JSON.stringify(made, null, 1) + "\n");
    return;
  }
  expect(AUTO_TEXT).toEqual(made);
});

test("AR 4: the automatic report reads the tables open in Sweeps after its answer", () => {
  expect(readyText("auto", ONE, "en", { sweeps: ["gains"] })).toContain("## The tuning (Sweeps)\n\n[[sweep auto]]");
  const two = readyText("auto", ONE, "en", { sweeps: ["a.csv", "b.csv"] });
  expect(two).toContain("### a.csv\n\n[[sweep a.csv auto]]\n\n### b.csv\n\n[[sweep b.csv auto]]");
  expect(readyText("auto", ONE, "en")).not.toContain("[[sweep");
});

test("How to reproduce: the files by name, whatever order they were opened in; a name with a space quoted", () => {
  expect(checkArgs([{ name: "s03.csv" }, { name: "s01.csv" }, { name: "s10.csv" }, { name: "s02 b.csv" }])).toBe('s01.csv "s02 b.csv" s03.csv s10.csv');
  expect(checkArgs([])).toBe("<files>");
});

test("a report's file name: no '…', never cut inside a name or an open bracket", () => {
  expect(fileBase("Verification report - 6 runs (s01_cohen.csv … s06_friedman.csv)")).toBe("Verification report - 6 runs");
  expect(fileBase("Flight 12: the climb")).toBe("Flight 12_ the climb");
  expect(fileBase("a".repeat(30) + " " + "b".repeat(40)).length).toBe(30);
});

test("a lab sheet: the question, an empty answer, the requirements on the student's file (lecturer review 4)", () => {
  const md = readyText("lab", ONE, "en");
  expect(md.startsWith("# Lab sheet\n\n**The question:**")).toBe(true);
  expect(md).toContain("## Your answer");
  expect(md).toContain("[[requirements]]");
  expect(md.indexOf("## Your answer")).toBeLessThan(md.indexOf("[[requirements]]"));
  expect(readyText("lab", ONE, "he")).toContain("## התשובה שלך");
});
