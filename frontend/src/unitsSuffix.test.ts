import { describe, expect, it } from "vitest";
import { plotSignalUnit, signalUnit } from "./units";

// RL-H: a CSV column "pitch_deg" keeps its name; the unit its ending says comes from the reader (SignalInfo.unit)
describe("the unit a reader found", () => {
  const runs = [{ id: "a", signals: [
    { id: "a/pitch_deg", name: "pitch_deg", unit: "deg" },
    { id: "a/alt [ft]", name: "alt [ft]", unit: "m" },
    { id: "a/cmd", name: "cmd" },
  ] }];
  it("is the signal's unit when its name has none in brackets", () => {
    expect(signalUnit(runs, "a/pitch_deg")).toBe("deg");
    expect(signalUnit(runs, "a/cmd")).toBeNull();
  });
  it("gives way to the name's brackets, a label's and a conversion's", () => {
    expect(signalUnit(runs, "a/alt [ft]")).toBe("ft");
    expect(signalUnit(runs, "a/pitch_deg", "Pitch [rad]")).toBe("rad");
    expect(plotSignalUnit(runs, { sig: "a/pitch_deg" })).toBe("deg");
  });
});
