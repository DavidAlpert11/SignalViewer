import { expect, it } from "vitest";
import { pollWait } from "./pollWait";

it("waits at least 600 ms, four times what the last answer took, 5 s at most", () => {
  expect([0, 100, 150, 151, 400, 1000, 1250, 3000].map(pollWait)).toEqual([600, 600, 600, 604, 1600, 4000, 5000, 5000]);
});
