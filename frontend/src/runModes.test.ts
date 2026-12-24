// a recording's changes of mode for the map: each where it began, a value held over two stretches said once
import { expect, test } from "vitest";
import { modesOf } from "./runModes";
import { forgetRuns } from "./runGone";
import { useApp } from "./store";

test("the stretches of the phase signal become the changes of mode", () => {
  expect(modesOf({ phases: [{ a: 0, b: 5, label: "TAKEOFF" }, { a: 5, b: 9, label: "CRUISE" }, { a: 9, b: 12, label: "CRUISE" }, { a: 12, b: 20, label: "LAND" }] }))
    .toEqual([{ t: 0, name: "TAKEOFF" }, { t: 5, name: "CRUISE" }, { t: 12, name: "LAND" }]);
  expect(modesOf({ phases: [] })).toEqual([]);
});

test("what was kept about a recording goes with its file", () => {
  useApp.setState({ runModes: { a: { version: "1", at: [] }, b: { version: "1", at: [] } }, chainOf: { a: { lang: "en", version: "1", res: {} as never } } });
  forgetRuns(["a"]);
  expect(Object.keys(useApp.getState().runModes)).toEqual(["b"]);
  expect(useApp.getState().chainOf).toEqual({});
});
