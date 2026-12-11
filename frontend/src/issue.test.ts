import { describe, expect, test } from "vitest";
import { issueMarkdown } from "./issue";

const words = { file: "File", level: "Level", when: "When", signals: "Signals", thresholds: "Thresholds", defaults: "the defaults",
  found: "Found by Signal Viewer's automatic check", at: "at" };

describe("issueMarkdown (OR-N7)", () => {
  test("a finding as Markdown: sentence, file, when, signals, thresholds in force", () => {
    const md = issueMarkdown({ sentence: "Vibration above 30 m/s² - highest 49.3 (VibeZ)", level: "warning", file: "flight.bin",
      path: "D:/logs/flight.bin", t: 412.5, spans: [[410, 415.25]], signals: ["VIBE.VibeZ"],
      changed: { vibeWarn: [30, 25, "settings"] }, thresholdsFile: null, version: "1.51.0", words });
    expect(md).toContain("### Vibration above 30 m/s² - highest 49.3 (VibeZ)");
    expect(md).toContain("- **File:** `flight.bin` (`D:/logs/flight.bin`)");
    expect(md).toContain("- **When:** at 412.5 s, 410 – 415.25 s");
    expect(md).toContain("- **Signals:** `VIBE.VibeZ`");
    expect(md).toContain("`vibeWarn` = 30 (settings; 25)");
    expect(md).toContain("<sub>Found by Signal Viewer's automatic check 1.51.0</sub>");
  });
  test("no time, no signals, the defaults", () => {
    const md = issueMarkdown({ sentence: "No GPS fix", level: "error", file: "a.csv", t: null, spans: [], signals: [], changed: {}, words });
    expect(md).not.toContain("When");
    expect(md).not.toContain("Signals");
    expect(md).toContain("- **Thresholds:** the defaults");
  });
});
