import { describe, expect, it } from "vitest";
import { FAR_STEPS, folderFor, stepWords } from "./far";
import { refusedWords } from "./sweeps/farWords";
import { endedSince, runsOf, type Running } from "./running";
import { en } from "./i18n/study";
import { he } from "./i18n/he/study";
import type { FarStep } from "./api.gen";
import type { TFn } from "./i18n";
import words from "../../backend/svcore/launch/remote.py?raw";

const say = (d: Record<string, string>): TFn => (key, vars) => Object.entries(vars ?? {}).reduce((s, [k, v]) => s.replaceAll(`{${k}}`, String(v)), d[key] ?? key);
const t = say(en as unknown as Record<string, string>);
const step = (key: string, ok: boolean, code = "", values: Record<string, unknown> = {}): FarStep => ({ key, ok, code, values, text: "as the server said" });

describe("another computer's folders", () => {
  it("finds the longest one that holds the study", () => {
    const f = [{ here: "/lab", there: "/a" }, { here: "/lab/deep/", there: "/b" }];
    expect(folderFor(f, "/lab/deep/x.svstudy.json")?.there).toBe("/b");
    expect(folderFor(f, "/lab/x.svstudy.json")?.there).toBe("/a");
    expect(folderFor(f, "/laboratory/x.svstudy.json")).toBeUndefined();
  });
  it("takes Windows' paths as Windows does", () => {
    expect(folderFor([{ here: "Z:\\Lab", there: "/mnt" }], "z:/lab/a/x.svstudy.json")?.there).toBe("/mnt");
    expect(folderFor([{ here: "/Lab", there: "/mnt" }], "/lab/x.svstudy.json")).toBeUndefined();
  });
});

describe("a check in words", () => {
  it("has a word for every step, and for every reason the server gives, in both languages", () => {
    // every key of the server's WORDS (remote.py)
    const part = words.slice(words.indexOf("WORDS = {"), words.indexOf("\ndef words("));
    const known = [...part.matchAll(/^ {4}"(\w+)":/gm)].map((m) => m[1]);
    for (const d of [en, he] as unknown as Record<string, string>[]) {
      expect(FAR_STEPS.filter((k) => !d[`farOk_${k}`] || !d[`farStep_${k}`])).toEqual([]);
      expect(known.filter((k) => !d[`farNo_${k}`])).toEqual([]);
    }
    expect(known).toContain("clock");
    expect(known).toContain("alive");
  });
  it("says what was found, and as the server did what it does not know", () => {
    expect(stepWords(t, step("folder", true, "", { path: "/mnt/lab" }))).toBe("The folder is seen there as \u2068/mnt/lab\u2069");
    expect(stepWords(t, step("reached", false, "password"))).toContain("never asks for or keeps one");
    expect(stepWords(t, step("reached", false, "something new"))).toBe("as the server said");
  });
});

it("says a refusal in the page's language, with what stood in the way", () => {
  const e = Object.assign(new Error("in English"), { code: "refused", values: { name: "labpc", why: "password", said: "x" } });
  expect(refusedWords(t, e)).toMatch(/^The study was not started on \u2068labpc\u2069: It asks for a password\./);
  expect(refusedWords(say(he as unknown as Record<string, string>), Object.assign(new Error("a"), { code: "check_first" }))).toBe("קודם לבדוק אותו.");
  expect(refusedWords(t, new Error("as it was"))).toBe("as it was");
  expect(refusedWords(t, Object.assign(new Error("as it was"), { code: "new one" }))).toBe("as it was");
});

it("says that a study ended on another computer, as one that ended here", () => {
  const far = (over: object) => ({ running: [], ended: [], computer: { cores: 1, set: false, of: 1, tell: true, command: "" }, used: 0, computers: [{ name: "labpc", ssh: "", command: "", folders: [], known: false, cores: null, set: false, of: null, used: null, running: [], ended: [], ...over }] }) as unknown as Running;
  const j = { id: "far-1", study: "/a", on: "labpc" };
  expect(runsOf(far({ running: [j] })).map((x) => x.id)).toEqual(["far-1"]);
  expect(endedSince(far({ running: [j] }), far({ ended: [{ ...j, how: "done" }] })).map((x) => x.id)).toEqual(["far-1"]);
  expect(endedSince(far({}), far({ ended: [{ ...j, how: "done" }] }))).toEqual([]);
});
