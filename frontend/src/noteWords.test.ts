// NC-5: a note's words on the picture - whole on up to three lines, "…" only past them
import { expect, it } from "vitest";
import { wrapText } from "./components/timeChartDraw";

const w = (s: string) => s.length;
it("wraps between words, never drops them in silence", () => {
  expect(wrapText(w, "drop to 4.3 bar, flow with it", 40, 3)).toEqual(["drop to 4.3 bar, flow with it"]);
  expect(wrapText(w, "drop to 4.3 bar, flow with it", 16, 3)).toEqual(["drop to 4.3 bar,", "flow with it"]);
  expect(wrapText(w, "one two three four five six", 8, 3)).toEqual(["one two", "three", "four …"]);
  expect(wrapText(w, "a_very_long_name_with_no_space", 10, 3)).toEqual(["a_very_lo…"]);
});
