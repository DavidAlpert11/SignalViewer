/* K6: a report whose study has a conclusion of the user's does not ask for one at its end. */
import { expect, it } from "vitest";
import { translate } from "./i18n";
import { onlyMade, withoutEmptySummary } from "./reportDoc";

it("takes out the summary nobody wrote, in both languages, and leaves the one somebody wrote", () => {
  for (const l of ["en", "he"] as const) {
    const empty = `# T\n\n[[sweep a]]\n\n## ${translate(l, "summary")}\n\n${translate(l, "rdSummaryHint")}\n`;
    expect(withoutEmptySummary(empty).trim()).toBe("# T\n\n[[sweep a]]");
    const mine = `# T\n\n## ${translate(l, "summary")}\n\nTake design_B.\n`;
    expect(withoutEmptySummary(mine)).toBe(mine);
  }
});

it("a report nobody wrote in is about one study; one with the user's words is theirs (F11)", () => {
  const made = "# design_A + design_B\n\n[[sweep design_A + design_B]]\n\n## Rounds\n\n[[sweep rounds]]\n\n## Summary\n\n" + translate("en", "rdSummaryHint") + "\n";
  const doc = (text: string, own = "design_A + design_B") => ({ v: 1 as const, text, own });
  expect(onlyMade(doc(made))).toBe(true);
  expect(onlyMade(doc(made + "\nWe tried three designs.\n"))).toBe(false);
  expect(onlyMade(doc(made + "\n[[plot 1]]\n"))).toBe(false);
  expect(onlyMade({ v: 1, text: made })).toBe(false);
  expect(onlyMade(undefined)).toBe(false);
});
