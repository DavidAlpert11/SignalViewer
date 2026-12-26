import { describe, expect, it } from "vitest";
import { anglesAt, isTarget, movingRun, shownKind } from "./movingParts";
import type { MapObject } from "./store/model";

const obj = (id: string, lat: string, more: Partial<MapObject> = {}) => ({ id, name: id, kind: "uav", color: "#000", lat, lon: lat, ...more }) as MapObject;

describe("WA-14: the parts that move", () => {
  it("are the recording's own vehicle's: with an attitude, or alone - never a point aimed at", () => {
    const truth = obj("truth", "r/a", { roll: "r/roll" }), gps = obj("gps", "r/b"), car = obj("car", "c/lat"), aim = obj("aim", "c/x", { aim: "target" } as Partial<MapObject>);
    const all = [truth, gps, car, aim];
    expect(all.map((o) => movingRun(o, all))).toEqual(["r", null, "c", null]);
  });
  it("turn between the samples and hold at the ends", () => {
    const m = { t0: 10, t1: 12, parts: [{ node: "rotor_1", axis: "y" as const, deg: [0, 360, 1080], signal: "m1" }] };
    expect([9, 10, 10.5, 11.5, 12, 99].map((t) => anglesAt(m, t)[0].deg)).toEqual([0, 0, 180, 720, 1080, 1080]);
  });
  it("draws what the names suggest only while nobody chose a kind", () => {
    const runs = [{ id: "c", vehicle: "vehicle" }, { id: "x" }];
    expect(shownKind(obj("a", "c/lat", { kind: "aircraft" }), runs)).toBe("vehicle");
    expect(shownKind(obj("a", "c/lat", { kind: "ship" }), runs)).toBe("ship");
    expect(shownKind(obj("a", "x/lat", { kind: "aircraft" }), runs)).toBe("aircraft");
    expect(shownKind(obj("a", "c/lat", { kind: "aircraft", kindSet: true }), runs)).toBe("aircraft");      // an aircraft by hand stays one
  });
});

describe("an object named a target", () => {
  it("is drawn as one, unless a person chose its kind", () => {
    expect(["Target", "tgt", "Target.ned", "simTarget", "מטרה"].every(isTarget)).toBe(true);
    expect(["Physics", "Targeted pod", "SIM", undefined].some(isTarget)).toBe(false);
    const o = obj("Target", "r/a", { kind: "aircraft" });
    expect(shownKind(o, [])).toBe("target");
    expect(shownKind({ ...o, kindSet: true }, [])).toBe("aircraft");
  });
});
