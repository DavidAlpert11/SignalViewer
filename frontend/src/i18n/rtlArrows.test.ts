// WC (Hebrew walk): a menu path or a conversion in Hebrew reads right to left - its arrow points left
import { expect, test } from "vitest";
import { drawn } from "./drawn";
import { dictionaries, say, translate } from "./index";

test("a menu path's step points left in Hebrew, right in English; a name given in {vars} keeps its own", () => {
  expect(translate("en", "upgVersionHint", { v: "1.58.0" })).toContain("Settings ▸ Updates");
  const he = translate("he", "upgVersionHint", { v: "1.58.0" });
  expect(he).toContain("הגדרות ◂ עדכונים");
  expect(he).not.toContain("▸");
  expect(translate("he", "savedTo", { path: "/a▸b" })).toContain("/a▸b");
});

test("a conversion between Hebrew words points from the first to the second (no → between Hebrew words)", () => {
  const he = dictionaries.he as Record<string, string>;
  const bad = Object.entries(he).filter(([, s]) => /[\u05d0-\u05ea][^A-Za-z0-9{}←]*→\s*[^A-Za-z0-9{]*[\u05d0-\u05ea]/.test(s)).map(([k]) => k);
  expect(bad).toEqual([]);
  expect(translate("he", "cmd_vec-toQuat" as never)).toBe("זוויות אוילר ← קווטרניון");
});

test("names on either side of an arrow in Hebrew are isolated, so two Latin names keep their order; English as it is", () => {
  expect(drawn(translate("he", "ancFrfItem", { a: "Roll", b: "Pitch" }))).toBe("תגובת תדר \u2068Roll\u2069 ← \u2068Pitch\u2069");
  expect(translate("he", "ancFrfItem", { a: "Roll", b: "Pitch" })).toBe("תגובת תדר Roll ← Pitch");      // what is kept has no mark
  expect(drawn(translate("en", "ancFrfItem", { a: "Roll", b: "Pitch" }))).not.toContain("\u2068");
  expect(say("he", "{a} − {b}", { a: "Roll", b: "Pitch" })).toBe("Roll − Pitch");          // no arrow: untouched
});
