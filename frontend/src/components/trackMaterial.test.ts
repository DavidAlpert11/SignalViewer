import { expect, it } from "vitest";
import { trackMaterial } from "./globe3dParts";

it("the material Cesium keeps for ever is none that is drawn: it held the first map's context after the map was closed", () => {
  const kept: object[] = [];                       // (Material._materialCache: the first of a type)
  class Material { static fromType = (type: string, uniforms: object) => ({ type, uniforms }); constructor() { kept.push(this); } }
  const cz = { Material, Color: { WHITE: { withAlpha: () => ({}) } }, Cartesian2: class {} } as unknown as Parameters<typeof trackMaterial>[0];
  const drawn = [1, 2, 3].map((w) => trackMaterial(cz, {} as never, w));
  expect(kept).toHaveLength(1);
  expect(drawn.filter((m) => kept.includes(m))).toEqual([]);
});
