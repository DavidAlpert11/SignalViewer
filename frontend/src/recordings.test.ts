// MRp: What changed? on a joined recording marks the event's own signal - a member file's signal named as the joined
// recording names it (backend svcore/recgroup.py link_run: `<part>.<name>` for a name two files share)
import { expect, test } from "vitest";
import { run } from "./test/fixtures";
import { signalInRecording } from "./recordings";

const runs = [run("a", ["lat", "Roll"]), run("b", ["lat", "Fix"]), run("c", ["Roll"]),
  run("g", ["6dof.lat", "Roll", "nav.lat", "Fix"], { format: "group", group: { members: ["a", "b"], labels: ["6dof", "nav"] } })];

test("a file's signal in its joined recording, by its link name", () => {
  expect(signalInRecording(runs, "g", "a/Roll")).toBe("g/Roll");
  expect(signalInRecording(runs, "g", "b/lat")).toBe("g/nav.lat");
  expect(signalInRecording(runs, "g", "a/lat")).toBe("g/6dof.lat");
  expect(signalInRecording(runs, "g", "g/Fix")).toBe("g/Fix");
  expect(signalInRecording(runs, "g", "c/Roll")).toBeNull();          // another recording's signal
  expect(signalInRecording(runs, "c", "a/Roll")).toBeNull();
  expect(signalInRecording(runs, "a", "a/Roll")).toBe("a/Roll");
});
