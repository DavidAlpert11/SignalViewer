import { describe, expect, it } from "vitest";
import { translate, type TFn } from "../i18n";
import { stopSaid } from "./loopAct";
import { chooseWay } from "./nextWay";
import { limitSaid, whySaid } from "./rowWhy";
import { setNext } from "./setup";
import type { RowWhy, Study } from "./studyTypes";

const t: TFn = (k, v) => translate("en", k, v);
const bare = (s: string) => s.replace(/[\u2066-\u2069]/g, "");
const study = (next: Study["next"] = {}): Study => ({ version: 1, name: "s", tables: [], shared: [], search: { params: {} }, next });

describe("the number of a round stays when the way changes (SWP-1)", () => {
  it("is carried between batch and pick.n, through a way that has no size", () => {
    let s = setNext(study(), { batch: 7 });
    s = chooseWay(s, "pool");
    expect(s.next?.pick).toEqual({ how: "first", n: 7 });
    s = setNext(s, { pick: { how: "spread", n: 9 } });                  // typed under *the next of the values typed*
    s = chooseWay(s, "left");
    expect(s.next?.batch).toBe(9);
    s = chooseWay(s, "near");
    expect([s.next?.batch, s.next?.strategy]).toEqual([9, undefined]);
    s = chooseWay(setNext(s, { batch: 3 }), "pool");
    expect(s.next?.pick).toEqual({ how: "spread", n: 3 });
  });
  it("keeps the run mode only when it is until converged", () => {
    expect(setNext(study(), { run: "converge" }).next?.run).toBe("converge");
    expect("run" in setNext(study({ run: "converge" }), { run: "round" }).next!).toBe(false);
  });
});

describe("why a combination was chosen, and when the rounds stop, in words", () => {
  const said = (w: RowWhy) => bare(whySaid(t, w, "en"));
  it("says each kind", () => {
    expect(said({ kind: "limits", limit: "miss < 12", now: 5.8, expected: 1.2 })).toBe("towards miss < 12: 5.8 over in the nearest, expected here: 1.2 over");
    expect(said({ kind: "limits", limit: "miss < 12", now: 5.8, expected: -0.5 })).toBe("towards miss < 12: 5.8 over in the nearest, expected here: met");
    expect(said({ kind: "limits" })).toBe("towards the limits");
    expect(said({ kind: "best", moves: ["angle", "mass"] })).toBe("a better goal, angle, mass moved");
    expect(said({ kind: "edge", limit: "load < 22" })).toBe("at the edge of load < 22");
    expect(said({ kind: "explore" })).toBe("far from everything tried");
  });
  it("says the stop rules", () => {
    expect(stopSaid(t, null)).toBe("when the best no longer improves");
    expect(stopSaid(t, { max_rounds: 3, target: 5 })).toBe("after 3 rounds · when the goal reaches 5");
  });
});

describe("how far a limit is, in words", () => {
  const said = (by: number | null, far: number | null, flag?: boolean) => limitSaid(t, { limit: "x", by, far, ...(flag ? { flag } : {}) }, "en");
  it("says no number for a yes / no limit, next to nothing, and what is not known", () => {
    expect([said(3, 0.5), said(-1, 0), said(1, 1, true), said(1e-12, 1e-9), said(null, null)]).toEqual(["3 over", "met", "not met", "exactly at the limit", "not known"]);
  });
});
