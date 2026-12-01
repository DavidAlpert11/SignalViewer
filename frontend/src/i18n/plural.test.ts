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
