import { describe, expect, it } from "vitest";
import { setIds } from "./groups";
import { landed, named } from "./heldSets";
import { emptyView, type Answer, type Col } from "./model";

const answer = (rows: [number, number][]) => ({ sets: ["angle", "phase"].map((name, k) => ({ name, kind: "num", group: "param", values: Float32Array.from(rows, (r) => r[k]) }) as unknown as Col) }) as unknown as Answer;
const one = answer([[13, 3], [17, 3], [20, 1]]);
/** a round came back: other combinations before them, one gone */
const two = answer([[11, 1], [12, 2], [17, 3], [13, 3]]);

describe("a pick is a combination, not a place in an answer (a second signer: he ticked 13/3 and chose 17/3)", () => {
  const was = emptyView();
  const v = named({ ...was, rerun: [0, 2], pinned: 0, scope: { key: "", steps: [{ kind: "exclude", sets: [1] }] } }, was, one);
  it("moves with its values to a new answer", () => {
    const n = landed(v, one, two);
    expect(n.rerun.map((i) => setIds(two)[i])).toEqual(["angle=13|phase=3"]);
    expect(setIds(two)[n.pinned!]).toBe("angle=13|phase=3");
    expect(n.scope.steps[0].sets.map((i) => setIds(two)[i])).toEqual(["angle=17|phase=3"]);
  });
  it("comes back with a round that is counted again, and is let go when it is unticked", () => {
    const back = landed(landed(v, one, two), two, one);
    expect(back.rerun).toEqual([0, 2]);
    const away = landed(v, one, two), other = named({ ...away, rerun: [...away.rerun, 0] }, away, two);
    expect(landed(other, two, one).rerun).toEqual([2, 0]);
    expect(landed(named({ ...away, rerun: [] }, away, two), two, one).rerun).toEqual([]);
  });
  it("is found for a study saved before the values were kept", () => {
    expect(landed({ ...was, rerun: [1] }, one, two).rerun).toEqual([2]);
    expect(landed({ ...was, rerun: [1] }, null, two).rerun).toEqual([1]);          // (its answer is not here: as it was saved)
  });
});
