import { describe, expect, it } from "vitest";
import { enterLane, laneStarted, leaveLane } from "./api";

// owner, 2026-12-15: a new limit on a big table stops the answer still being worked out for the limit before
describe("a lane of a table's background jobs", () => {
  it("a newer call stops the job before it", () => {
    const t1 = enterLane("t1 answer");
    expect(laneStarted("t1 answer", t1, "job1")).toBeUndefined();
    const t2 = enterLane("t1 answer");
    expect(laneStarted("t1 answer", t2, "job2")).toBe("job1");
    leaveLane("t1 answer", "job2");
    const t3 = enterLane("t1 answer");
    expect(laneStarted("t1 answer", t3, "job3")).toBeUndefined();      // job2 ended: nothing to stop
  });

  it("a job that starts after a newer call came is the one stopped", () => {
    const old = enterLane("t2 answer");
    const newer = enterLane("t2 answer");
    expect(laneStarted("t2 answer", newer, "jobB")).toBeUndefined();
    expect(laneStarted("t2 answer", old, "jobA")).toBe("jobA");          // stale on arrival
    const next = enterLane("t2 answer");
    expect(laneStarted("t2 answer", next, "jobC")).toBe("jobB");
  });

  it("lanes and tables do not stop each other", () => {
    const a = enterLane("t3 answer"); laneStarted("t3 answer", a, "a1");
    const r = enterLane("t3 runs");
    expect(laneStarted("t3 runs", r, "r1")).toBeUndefined();
    const o = enterLane("t4 answer");
    expect(laneStarted("t4 answer", o, "o1")).toBeUndefined();
  });
});
