// A 3D model at a place: the defaults, the cache key, the fields surviving addPlaces / Undo / a session round trip
import { beforeEach, describe, expect, test } from "vitest";
import { actions, useApp, type Place } from "./store";
import { meshQuery } from "./api";
import { creased, atMetres, metresFrom, modelDefaultName, modelFields, modelFileName, modelKey } from "./placeModel";
import { reset } from "./test/fixtures";

const hangar: Omit<Place, "id"> = { name: "Hangar", kind: "point", lat: 32.1, lon: 34.8, alt: 12, model: { file: "/cad/hangar.obj", heading: 90, scale: 0.001, up: "y" } };

describe("model fields", () => {
  test("defaults: heading 0, scale 1, up z", () => {
    expect(modelFields({ file: "a.stl" })).toEqual({ file: "a.stl", heading: 0, scale: 1, up: "z" });
    expect(modelFields({ file: "a.stl", heading: 45 }).heading).toBe(45);
  });
  test("the file's name, either separator, and the place's default name", () => {
    expect(modelFileName("C:\\cad\\Hangar 2.obj")).toBe("Hangar 2.obj");
    expect(modelFileName("/cad/hangar.obj")).toBe("hangar.obj");
    expect(modelDefaultName("/cad/hangar.v2.stl")).toBe("hangar.v2");
  });
  test("the query the backend gets: defaults filled in, no alt when there is none", () => {
    const q = new URLSearchParams(meshQuery({ file: "/a b.obj" }, 1, 2));
    expect(Object.fromEntries(q)).toEqual({ path: "/a b.obj", lat: "1", lon: "2", heading: "0", scale: "1", up: "z" });
    expect(new URLSearchParams(meshQuery({ file: "x.obj" }, 1, 2, 30)).get("alt")).toBe("30");
  });
});

describe("modelKey", () => {
  const base = { lat: 1, lon: 2, alt: 3, model: { file: "a.obj" } };
  test("none for a place without a model", () => { expect(modelKey({ lat: 1, lon: 2 })).toBeNull(); });
  test("explicit defaults give the same key as omitted ones", () => {
    expect(modelKey({ ...base, model: { file: "a.obj", heading: 0, scale: 1, up: "z" } })).toBe(modelKey(base));
  });
  test("a changed file, heading, scale, up axis or origin gives another key", () => {
    const k = modelKey(base);
    for (const other of [{ ...base, model: { file: "b.obj" } }, { ...base, model: { file: "a.obj", heading: 10 } }, { ...base, model: { file: "a.obj", scale: 2 } },
      { ...base, model: { file: "a.obj", up: "y" as const } }, { ...base, lat: 1.5 }, { ...base, alt: undefined }]) expect(modelKey(other)).not.toBe(k);
  });
});

describe("a place with a model", () => {
  beforeEach(() => reset());
  test("addPlaces keeps it; Undo removes the place", () => {
    actions.addPlaces([{ ...hangar, id: "x" }]);
    expect(useApp.getState().ws.places![0].model).toEqual(hangar.model);
    useApp.getState().undo();
    expect(useApp.getState().ws.places ?? []).toEqual([]);
  });
  test("updatePlace changes the heading in one Undo step and drops the model when asked", () => {
    const id = actions.addPlace(hangar);
    actions.updatePlace(id, { model: { ...hangar.model!, heading: 180 } });
    expect(useApp.getState().ws.places![0].model!.heading).toBe(180);
    useApp.getState().undo();
    expect(useApp.getState().ws.places![0].model!.heading).toBe(90);
    actions.updatePlace(id, { model: undefined });
    expect("model" in useApp.getState().ws.places![0]).toBe(false);
  });
  test("a session's JSON round trip keeps it", () => {
    actions.addPlace(hangar);
    const back = JSON.parse(JSON.stringify(useApp.getState().ws)) as { places: Place[] };
    expect(back.places[0].model).toEqual(hangar.model);
  });
});

describe("INS-L: a place in the recording's own metres", () => {
  test("there and back, and as the server places them (svcore/site.py)", () => {
    const o = [32.6, 35.3, 55] as const, q = atMetres(o, 500, -300), [e, n] = metresFrom(o, q.lat, q.lon);
    expect([e, n]).toEqual([expect.closeTo(500, 6), expect.closeTo(-300, 6)]);
    expect([q.lat, q.lon]).toEqual([expect.closeTo(32.5972948, 6), expect.closeTo(35.3053267, 6)]);
  });
});

describe("how a placed model is lit", () => {
  test("a box keeps a flat wall at each corner, whichever way its faces are wound", () => {
    const v = [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0, 0, 0, 1, 1, 0, 1];      // a floor (two triangles, one wound the other way) and a wall over its edge
    const { normals, positions } = creased(v, [0, 1, 2, 0, 3, 2, 0, 1, 5]);
    expect(positions.length).toBe(27);
    const at = (c: number) => Array.from(normals.slice(3 * c, 3 * c + 3)).map((x) => Math.abs(Math.round(x * 1000) / 1000));
    for (let c = 0; c < 6; c++) expect(at(c)).toEqual([0, 0, 1]);
    for (let c = 6; c < 9; c++) expect(at(c)).toEqual([0, 1, 0]);
  });
  test("faces that nearly go on share their normal: a round wall is round", () => {
    const a = (20 * Math.PI) / 180, v = [0, 0, 0, 0, 0, 1, 1, 0, 0, -Math.cos(a), Math.sin(a), 0];
    const { normals } = creased(v, [0, 2, 1, 0, 1, 3]);
    expect(Math.abs(normals[0])).toBeGreaterThan(0.05);
  });
});
