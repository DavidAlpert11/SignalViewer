import { describe, expect, it } from "vitest";
import { chooseWay, isLeft } from "./nextWay";
import type { Study } from "./studyTypes";

const S = { version: 1, tables: [], search: { params: { a: { text: "1, 2, 3" } } }, history: [{ round: 1, typed: { a: "1, 2" }, proposals: [] }], next: { strategy: "pool", pick: { how: "spread", n: 5 } } } as unknown as Study;
describe("how the next round is chosen", () => {
  it("all that are left is a way of its own; the size of the next of the values typed is kept beside it", () => {
    const all = chooseWay(S, "left");
    expect([all.next?.strategy, all.next?.pick, isLeft(all)]).toEqual(["left", { how: "spread", n: 5 }, true]);
    expect(all.next?.not_typed).toEqual({ round: 1, values: { a: "1, 2, 3" } });          // chosen after values were typed: it holds
    const part = chooseWay(all, "pool");
    expect([part.next?.strategy, part.next?.pick, isLeft(part)]).toEqual(["pool", { how: "spread", n: 5 }, false]);
    expect(chooseWay(S, "typed").next?.not_typed).toBeUndefined();
    expect(chooseWay(all, "star").next).toMatchObject({ strategy: "near", around: { of: "best" } });
  });
});
