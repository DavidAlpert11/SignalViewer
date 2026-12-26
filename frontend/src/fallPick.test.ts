import { describe, expect, it } from "vitest";
import { fallChoices } from "./fallPick";
import { fallOffers } from "./mapObjects";
import { navInputsAll } from "./autoEvents";
import type { MapObject } from "./store/model";

const obj = (id: string, name: string, run: string, x: Partial<MapObject> = {}): MapObject =>
  ({ id, name, lat: `${run}/${name}.lat`, lon: `${run}/${name}.lon`, alt: `${run}/${name}.alt`, ...x } as MapObject);
const run = (id: string, name: string, names: string[]) =>
  ({ id, name, signals: names.flatMap((n) => ["lat", "lon", "alt"].map((k) => ({ id: `${id}/${n}.${k}` }))) });

// the ballistics example's map (FI 5c): four tracks from four files and three marked points
const runs = [run("a", "model_nominal.csv", ["model", "target"]), run("b", "radar_track.csv", ["radar", "impact"]),
  run("c", "model_with_met.csv", ["met", "met_impact"]), run("d", "vacuum.csv", ["vacuum"])];
const map = [
  obj("o1", "model", "a", { cls: "truth" }), obj("o2", "radar", "b", { cls: "receiver" }),
  obj("o3", "met", "c", { cls: "other" }), obj("o4", "vacuum", "d", { cls: "other" }),
  obj("o5", "target", "a", { aim: "target" }), obj("o6", "impact", "b", { aim: "impact" }), obj("o7", "met_impact", "c", { aim: "impact" }),
];

describe("fallChoices", () => {
  it("offers every track of every file, whatever its class (the old rule dropped 'other': two of seven)", () => {
    const c = fallChoices(map, runs);
    expect(c.map((x) => x.o.id)).toEqual(["o1", "o2", "o3", "o4", "o5", "o6", "o7"]);       // all listed, in order
    expect(c.filter((x) => !x.reason).map((x) => x.o.name)).toEqual(["model", "radar", "met", "vacuum"]);
    expect(c.filter((x) => x.reason).map((x) => x.reason)).toEqual(["aim", "aim", "aim"]);
  });
  it("says why one cannot: no altitude, a prediction itself, its file not open", () => {
    const c = fallChoices([
      obj("w", "wp", "a", { alt: null }),
      obj("o1-shadow-x", "model · lands", "a"), obj("o1-fall-x", "model · to the ground", "a"),
      obj("g", "ghost", "z"),
    ], runs);
    expect(c.map((x) => x.reason)).toEqual(["noAlt", "prediction", "prediction", "missing"]);
  });
  it("names two objects of one name by their files", () => {
    const c = fallChoices([obj("p", "model", "a"), obj("q", "model", "c"), obj("r", "radar", "b")],
      [run("a", "A.csv", ["model"]), run("b", "B.csv", ["radar"]), run("c", "C.csv", ["model"])]);
    expect(c.map((x) => x.label)).toEqual(["model · A.csv", "model · C.csv", "radar"]);
    expect(c.every((x) => !x.reason)).toBe(true);
  });
});

describe("the predicted fall is offered, never drawn by itself", () => {
  const chain = { a: { res: { stages: { sixdof: { elements: [{ kind: "end", ids: ["a/model.lat"], numbers: { from: 12, bc: 444 } }] } } } } } as never;
  it("one offer for the object whose recording ends in the air; none once it is on the map, shown or folded", () => {
    expect(fallOffers(map, chain).map((x) => [x.o.id, x.from, x.bc])).toEqual([["o1", 12, 444]]);
    expect(fallOffers([...map, obj("o1-fall-x", "model · to the ground", "a", { hidden: true })], chain)).toEqual([]);
    expect(fallOffers(map, {})).toEqual([]);
  });
});

it("every solution is checked against itself, by its own signals", () => {
  const names = ["ins1", "ins2", "ins3"].flatMap((n) => ["lat", "lon", "alt", "vn", "ve", "vd"].map((k) => `${n}.${k}`));
  const all = navInputsAll({ id: "r", name: "a.csv", signals: names.map((n) => ({ id: `r/${n}`, name: n })) } as never);
  expect(all.map((n) => [n.name, n.checks.map((c) => c.check)])).toEqual(["ins1", "ins2", "ins3"].map((n) => [n, ["posvel"]]));
  for (const n of all) expect(n.checks[0].ids.every((i) => i.startsWith(`r/${n.name}.`))).toBe(true);
});
