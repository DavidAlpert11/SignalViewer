import { describe, expect, it } from "vitest";
import type { RunInfo } from "./api";
import { runsBehind } from "./values";

describe("runsBehind", () => {
  it("counts a made signal as the files it was made from, through several steps", () => {
    const runs = [
      { id: "f1", format: "csv", signals: [] },
      { id: "derived", format: "derived", signals: [
        { id: "derived/e.roll", sources: ["f1/q_w", "f1/q_x"] },
        { id: "derived/twice", sources: ["derived/e.roll"] },
        { id: "derived/loop", sources: ["derived/loop"] },
      ] },
    ] as unknown as RunInfo[];
    expect([...runsBehind(runs, ["derived/twice"])].sort()).toEqual(["derived", "f1"]);
    expect([...runsBehind(runs, ["f2/x", "derived/loop"])].sort()).toEqual(["derived", "f2"]);
  });
});
