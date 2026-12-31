import { describe, expect, it } from "vitest";

import { heldWords, type Job } from "./running";
import { useApp } from "./store";

const job: Job = { id: "a", study: "a.svstudy.json", here: true, at_once: 5, may: 2 };

describe("what holds a study below its number of runs at once", () => {
  it("is said beside the number", () => {
    expect(heldWords({ ...job, capped: "cores" }, 2)).toBe("2 at a time (cores for runs on this computer: 2)");
    expect(heldWords({ ...job, may: 256, capped: "most" }, 300)).toBe("256 at a time: the most while a round runs");
    expect(heldWords({ ...job, shared: true, capped: "shared" }, 2)).toBe("2 at a time (shared with another study)");
    expect(heldWords({ ...job, may: 0, capped: "shared" }, 2)).toBe("0 at a time (shared with another study)");
  });
  it("says how many cores each run takes, in both languages", () => {
    const three: Job = { ...job, may: 1, cores_per_run: 3, capped: "cores" };
    expect(heldWords(three, 4)).toBe("1 at a time (4 cores for runs on this computer, 3 for each run)");
    useApp.setState({ lang: "he" });
    expect(heldWords(three, 4)).toBe("1 בכל פעם (4 ליבות לריצות במחשב הזה, 3 לכל ריצה)");
    useApp.setState({ lang: "en" });
  });
  it("says nothing when nothing holds it, or its runs are not this computer's", () => {
    expect(heldWords({ ...job, may: 5, capped: null }, 8)).toBe("");
    expect(heldWords({ ...job, shared: true, capped: null }, 8)).toBe("");       // beside another, and not held
    expect(heldWords({ ...job, may: null, capped: "most" }, 8)).toBe("");        // an older manager: not known
    expect(heldWords({ ...job, here: false, capped: "cores" }, 2)).toBe("");
  });
});
