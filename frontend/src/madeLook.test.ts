// DRV-1 (4): a made signal reads the same everywhere - its file's badge, its short name with no file inside, the file said on a page
import { beforeEach, expect, test } from "vitest";
import type { RunInfo } from "./api";
import { madeTip } from "./madeTip";
import { pageLabel } from "./plotSpec";
import { quickLabels } from "./quickLabels";
import { groupDerived } from "./signalGroups";
import { fileMark, fileMarks, signalName } from "./store";
import { laneName } from "./stripRows";
import { reset, run } from "./test/fixtures";

const file = (id: string, tag: string) => run(id, ["Speed", "Alt"], { tag, name: `like_${id}.csv`, path: `/d/like_${id}.csv`, color: { a: "#111111", b: "#222222", c: "#333333" }[id] });
const made = (name: string, op: string, sources: string[], params: Record<string, unknown> = {}) => ({ id: `derived/${name}`, name, op, sources, params });
const OWN = "derivative(Speed (like_a.csv))", COPY = `${OWN} (like_b.csv)`, DIFF = "Speed (like_a.csv) − Speed (like_b.csv)";
const PIN = "Speed (like_a.csv) − Speed (like_b.csv) (like_c.csv)", DEEP = `|${OWN}|`;
const all = [made(OWN, "derivative", ["a/Speed"]), made(COPY, "derivative", ["b/Speed"]), made(DIFF, "sub", ["a/Speed", "b/Speed"]),
  made(PIN, "sub", ["c/Speed", "b/Speed"], { pinned: [1] }), made(DEEP, "abs", [`derived/${OWN}`])];
const files = [file("a", "A"), file("b", "B"), file("c", "C")];
const runs = [...files, { ...run("derived", []), format: "derived", signals: all }] as unknown as RunInfo[];
const id = (n: string) => `derived/${n}`;

beforeEach(() => reset(runs));

test("the short name: no file in it; made from several files: which is which, also in a copy that kept the first one's names", () => {
  expect([OWN, COPY, DIFF, PIN, DEEP].map((n) => signalName(runs, id(n), false)))
    .toEqual(["derivative(Speed)", "derivative(Speed)", "Speed A − Speed B", "Speed C − Speed B", "|derivative(Speed)|"]);
  expect(signalName(runs, id(COPY))).toBe("derivative(Speed) · B");        // where there is no badge
});

test("the badge: its file's; one for each file of a signal made from several", () => {
  expect(fileMark(runs, id(COPY))).toEqual({ tag: "B", color: "#222222" });
  expect(fileMarks(runs, id(COPY)).map((m) => m.tag)).toEqual(["B"]);
  expect(fileMarks(runs, id(DIFF)).map((m) => m.tag)).toEqual(["A", "B"]);
  expect(fileMark(runs, id(DIFF))).toBeNull();
  expect(fileMarks(runs, "a/Speed").map((m) => m.tag)).toEqual(["A"]);
});

test("a saved picture and the report say the file as they do for a signal of the file itself", () => {
  expect(pageLabel(runs, "b/Speed")).toBe("Speed · B like_b.csv");
  expect(pageLabel(runs, id(COPY))).toBe("derivative(Speed) · B like_b.csv");
  expect(pageLabel(runs, id(DIFF))).toBe("Speed A − Speed B · A like_a.csv, B like_b.csv");
});

test("one file open: no tag, no file - as a signal of the file", () => {
  const one = [files[0], { ...runs[3], signals: [all[0]] }] as RunInfo[];
  expect(signalName(one, id(OWN))).toBe("derivative(Speed)");
  expect(pageLabel(one, id(OWN))).toBe("derivative(Speed)");
});

test("the tooltip says the file, the sources and the operation; a lane says whose it is beside another file's lines", () => {
  expect(madeTip(runs, id(COPY), "en").split("\n")).toEqual(["derivative(Speed)", "File: like_b.csv", "Made from: Speed", "Operation: Derivative (d/dt)"]);
  expect(madeTip(runs, id(DIFF), "en")).toContain("Made from: Speed · like_a.csv, Speed · like_b.csv");
  expect(laneName(runs, id(COPY), ["a/Speed"])).toBe("derivative(Speed) · B");
  expect(laneName(runs, id(COPY), ["b/Speed"])).toBe("derivative(Speed)");
});

test("a signal made of made ones is named by their short names; the groups of two files stay two", () => {
  expect([...quickLabels([id(OWN), id(COPY)], runs).values()]).toEqual(["derivative(Speed)·A", "derivative(Speed)·B"]);
  const g = (n: string, src: string) => ({ ...made(n, "vector", [src], { group: "e" }) });
  const of = (s: { sources: string[] }) => s.sources[0].split("/")[0];
  expect(groupDerived([g("e.x", "a/Speed"), g("e.x (like_b.csv)", "b/Speed"), g("e.y", "a/Alt")], of).map((x) => x.items.length)).toEqual([2, 1]);
});
