import { describe, expect, it, vi } from "vitest";

const added: Record<string, unknown>[] = [];
vi.mock("./api", async (real) => ({ ...(await real<object>()), api: { createDerived: async (_op: string, _src: string[], _p: unknown, name: string) => ({ runs: [], id: `derived/${name}` }) } }));

import { fallOf } from "./fallToGround";
import { actions, type MapObject } from "./store";

/** The owner, 2026-12-27: with several objects each prediction must be seen to belong to its own. */
describe("a predicted fall", () => {
  it("is dashed, in its object's colour, and named after it", async () => {
    vi.spyOn(actions, "addObjects").mockImplementation(((_p: string, o: MapObject[]) => { added.push(...(o as unknown as Record<string, unknown>[])); }) as never);
    for (const [id, color] of [["a", "#1f6fc5"], ["b", "#ff9f43"]]) await fallOf("p", { id, name: id.toUpperCase(), kind: "uav", color, lat: `r/${id}.lat`, lon: `r/${id}.lon`, alt: `r/${id}.alt` } as MapObject, null, 0);
    expect(added.map((o) => [o.color, o.track])).toEqual([["#1f6fc5", "dash"], ["#ff9f43", "dash"]]);
    expect(String(added[1].name)).toContain("B");
  });
});
