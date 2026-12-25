// The one way a moment of a recording is said and read back (moment.ts)
import { afterEach, beforeAll, expect, it } from "vitest";
import { loadLang, translate } from "./i18n";
import { momentFull, momentText, noteRecordings, secondsText, stretchText } from "./moment";
import { parseTimeFor } from "./shownStats";

const T0 = 1793697300;                                  // 2026-11-03 09:15:00, as an Excel column of dates gives it
const run = (start: number, end: number, samples: number) => ({ start, end, samples, format: "csv" }) as never;
beforeAll(() => loadLang("he"));
afterEach(() => noteRecordings([]));

it("a clock recording: the time of day, as fine as its samples; no zone claimed", () => {
  noteRecordings([run(T0, T0 + 1799.5, 3600)]);
  expect(momentText(T0 + 989.5, "en")).toBe("09:31:29.5");
  expect(momentText(T0 + 989.50000003, "en")).toBe("09:31:29.5");
  expect(momentText(T0 + 990, "he")).toBe("09:31:30");
  expect(stretchText(T0 + 989.5, T0 + 995.5, "en")).toBe("09:31:29.5 – 09:31:35.5");
  expect(momentFull(T0 + 59.96, "en")).toBe("09:16:00");                // rounded into the next minute, never ":60"
});

it("over midnight, or recordings of two days: the date too", () => {
  noteRecordings([run(T0, T0 + 86400, 86401)]);
  expect(momentText(T0 + 60000, "en")).toBe("2026-11-04 01:55:00");
});

it("a recording that counts seconds says seconds, of any size, with no exponent", () => {
  expect(momentText(12.4, "en")).toBe("12.4");
  expect(momentFull(12.4, "en")).toBe("12.4 s");
  expect(momentFull(12.4, "he")).toBe("12.4 שנ׳");
  expect(stretchText(12, 18, "en")).toBe("12 – 18 s");
  expect(momentText(12345678.25, "en")).toBe("12345678.25");
  expect(secondsText(1702912345.25, "en", 6)).toBe("1702912345.25");      // a shift of two clocks is a length, not a moment
});

it("a sentence with a unit after a number of seconds leaves it out after a clock's time", () => {
  noteRecordings([run(T0, T0 + 1799.5, 3600)]);
  const at = { t: momentText(T0 + 989.5, "en") };
  expect(translate("en", "noteAt", at)).toBe("At 09:31:29.5");
  expect(translate("he", "noteAt", at)).toBe("ב־09:31:29.5");
  expect(translate("en", "wcSpanShort", { a: momentText(T0, "en"), b: momentText(T0 + 5, "en") })).toBe("09:15:00 – 09:15:05");
  expect(translate("en", "wcSpanShort", { a: momentText(3, "en"), b: momentText(5, "en") })).toBe("3 – 5 s");
  expect(translate("en", "ovFlag_dip", { signal: "P", v: "4.26", a: momentText(T0, "en"), b: momentText(T0 + 6, "en"), s: 6 }))
    .toBe("P goes to 4.26 from 09:15:00 to 09:15:06 (6 s) and comes back");
});

it("what is shown can be typed back", () => {
  noteRecordings([run(T0, T0 + 1799.5, 3600)]);
  for (const t of [T0, T0 + 989.5, T0 + 1799.5]) expect(parseTimeFor(momentText(t, "en"), [T0, T0 + 1799.5])).toBe(t);
  noteRecordings([run(T0, T0 + 86400, 86401)]);
  expect(parseTimeFor(momentText(T0 + 60000, "en"), [T0, T0 + 86400])).toBe(T0 + 60000);
});
