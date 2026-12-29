import { describe, expect, it } from "vitest";
import { railWords, type RailFacts } from "./railState";

const none: RailFacts = { running: 0, rounds: 0, runs: null, meet: null, goal: null, todo: null };

describe("the word of each step on the rail", () => {
  it("says nothing where there is nothing to say", () => expect(railWords(none)).toEqual({}));
  it("says the runs, those that meet the limits and whether there is a goal", () => {
    expect(railWords({ ...none, runs: 24, meet: 8, goal: false })).toEqual({
      data: { key: "rlRuns", n: 24 }, results: { key: "rlMeet", n: 8 }, columns: { key: "rlNoGoal" } });
  });
  it("counts one as one, and zero that meet the limits is still said", () => {
    expect(railWords({ ...none, runs: 1, meet: 0 })).toEqual({ data: { key: "rlRun1", n: 1 }, results: { key: "rlMeet", n: 0 } });
    expect(railWords({ ...none, meet: 1 }).results).toEqual({ key: "rlMeet1", n: 1 });
  });
  it("says the round that runs, else the rounds sent", () => {
    expect(railWords({ ...none, rounds: 2, running: 3 }).next).toEqual({ key: "rlRunning", n: 3 });
    expect(railWords({ ...none, rounds: 2, running: 3, waits: true }).next).toEqual({ key: "rnwSt_begins" });
    expect(railWords({ ...none, rounds: 2 }).next).toEqual({ key: "rlRounds", n: 2 });
    expect(railWords({ ...none, rounds: 1 }).next).toEqual({ key: "rlRound1", n: 1 });
  });
  it("says of a study with no table yet whether something is to fill in", () => {
    expect(railWords({ ...none, todo: true }).columns).toEqual({ key: "rlTodo" });
    expect(railWords({ ...none, todo: false }).columns).toEqual({ key: "rlReady" });
  });
});
