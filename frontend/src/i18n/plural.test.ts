// Phase 3: "1 files", "1 plots" read wrong - English takes the singular after a count of 1 (only known plurals)
import { expect, test } from "vitest";
import { translate } from "./index";

test("a count of 1 takes the singular in English, any other count and Hebrew unchanged", () => {
  expect(translate("en", "filesOpen", { n: 1 })).toBe("1 file");
  expect(translate("en", "filesOpen", { n: 2 })).toBe("2 files");
  expect(translate("en", "mxOpen", { n: 1 })).toContain("(1 file)");
  expect(translate("en", "tplPlotsN", { n: 1 })).toBe("1 plot");
});

test("UX-3: also after a describing word or two, never across a little word", () => {
  expect(translate("en", "fndPairs", { n: 1 })).toBe("1 command / response pair");
  expect(translate("en", "derivedAllDeleted", { n: 1 })).toBe("1 derived signal deleted");
  expect(translate("en", "derivedAllDeleted", { n: 3 })).toBe("3 derived signals deleted");
  expect(translate("en", "ovSummary2", { d: 12, f: 1 })).toBe("12 s · 1 flag");
  expect(translate("en", "swAcrossSetsSome", { what: "x", n: 2, r: 1 })).toContain("1 of their runs");   // "of" ends the phrase
});

test("C1: 1 check; Hebrew a count of 1 before a known plural - the singular and 'one'", () => {
  expect(translate("en", "fndNavCheck", { n: 1 })).toBe("Check the navigation (1 check)");
  expect(translate("he", "fndNavCheck", { n: 1 })).toBe("בדוק את הניווט (בדיקה אחת)");
  expect(translate("he", "fndNavCheck", { n: 4 })).toBe("בדוק את הניווט (4 בדיקות)");
  expect(translate("he", "mxOpen", { n: 1 })).toContain("(קובץ אחד)");
});

test("C1: a path in a Hebrew line is isolated left to right; English as it is", () => {
  expect(translate("he", "savedTo", { path: "/tmp/a.html" })).toBe("נשמר: ⁦/tmp/a.html⁩");
  expect(translate("en", "savedTo", { path: "/tmp/a.html" })).toBe("Saved: /tmp/a.html");
});

test("EV0f: a study table's rounds in the navigator", () => {
  expect(translate("en", "nvRounds", { n: 1 })).toBe("1 round");
  expect(translate("en", "nvRounds", { n: 3 })).toBe("3 rounds");
});

test("A's request: Sweeps' Columns line - 1 scenario · 1 parameter · 1 output", () => {
  expect(translate("en", "swStRoles", { h: 1, p: 3, o: 1 })).toBe(translate("en", "swStRoles", { h: 2, p: 3, o: 2 }).replace("2 scenarios", "1 scenario").replace("2 outputs", "1 output"));
});
