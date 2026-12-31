import { describe, expect, it } from "vitest";

import { heldWords, type Job } from "./running";

const job: Job = { id: "a", study: "a.svstudy.json", here: true, at_once: 5, may: 2 };

describe("what holds a study below its number of runs at once", () => {
  it("is said beside the number", () => {
    expect(heldWords({ ...job, capped: "cores" }, 2)).toBe("2 at a time (cores for runs on this computer: 2)");
    expect(heldWords({ ...job, may: 256, capped: "most" }, 300)).toBe("256 at a time: the most while a round runs");
    expect(heldWords({ ...job, shared: true, capped: null }, 2)).toBe("2 at a time (shared with another study)");
  });
  it("says nothing when nothing holds it, or its runs are not this computer's", () => {
    expect(heldWords({ ...job, may: 5, capped: null }, 8)).toBe("");
    expect(heldWords({ ...job, here: false, capped: "cores" }, 2)).toBe("");
  });
});
