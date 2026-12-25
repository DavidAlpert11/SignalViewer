// A person's own 3D file as a vehicle's model: which axis of the file is its front, and what the server is told was chosen
import { expect, test } from "vitest";
import { actions, useApp } from "./store";
import { frontOf, frontsOf, newVehicleModel, turnOf } from "./ownVehicle";
import { drawnObjects } from "./siteModels";
import { reset, run } from "./test/fixtures";

test("each axis has its own turn and is read back from it; a new file is taken by its format's habit", () => {
  for (const up of ["y", "z"] as const) for (const f of frontsOf(up)) expect(frontOf(up, turnOf(up, f))).toBe(f);
  expect(frontsOf("z")).not.toContain("+Z");
  expect(frontOf("z", 33)).toBeNull();                 // turned by hand in a file: no axis is marked
  expect(frontOf("z", -90)).toBe("+X");
  expect(newVehicleModel("/a/q.obj")).toEqual({ file: "/a/q.obj", up: "z", scale: 1, heading: turnOf("z", "+X") });
  expect(newVehicleModel("/a/q.glb")).toMatchObject({ up: "y", heading: turnOf("y", "+Z") });
});

test("the server hears of a kind and of a file a person chose - never of the default, nor of a point aimed at", () => {
  reset([run("a", ["lat", "lon", "lat2", "lon2"])]);
  const id = useApp.getState().ws.tabs[0].plots[0].id;
  const o = (k: string, more = {}) => ({ id: k, name: k, kind: "aircraft" as const, color: "#000000", lat: `a/${k}`, lon: "a/lon", ...more });
  actions.updatePlot(id, { mode: "3d", objects: [o("lat"), o("lat2", { aim: "target", kindSet: true })] });
  expect(drawnObjects(useApp.getState())).toEqual([]);
  actions.updatePlot(id, { objects: [o("lat", { model: { file: "/q.obj", scale: 0.001 } }), o("lat2", { kindSet: true })] });
  expect(drawnObjects(useApp.getState())).toEqual([{ run: "a", lat: "a/lat", model: { file: "/q.obj", heading: 0, scale: 0.001, up: "z" } }, { run: "a", lat: "a/lat2", kind: "aircraft" }]);
});
