import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "./api";
import { adoptShapes } from "./conditions";
import { addToSession } from "./myConditions";
import { forgetRuns } from "./runGone";
import { useApp, type Condition } from "./store";
import type { Template } from "./api";
import { mergeConditions } from "./templates";
import { cleanName, pickLine, shownPlaces, tally, type WhereElse } from "./whereElse";

const place = (r: number, self = false, rid = "a") => ({ rid, sig: `${rid}/x`, a: 0, b: 1, r, self });
/** counts by hundredth of likeness from 0.5: {likeness: how many} */
const hist = (of: Record<string, number>) => { const h = new Array<number>(51).fill(0); for (const [r, n] of Object.entries(of)) h[Math.round(Number(r) * 100) - 50] = n; return h; };
const shape = (x: number) => ({ v: [0, x, 0, -x, 0, x, 0, -x], dt: 1, r: 0.75 });

describe("where else", () => {
  it("filters on the page, the marked place always staying", () => {
    const w: WhereElse = { a: 0, b: 1, r: 0.8, at: 0, places: [place(0.6, true), place(0.9), place(0.7)] };
    expect(shownPlaces(w).map((p) => p.r)).toEqual([0.6, 0.9]);
    expect(shownPlaces({ ...w, r: 0.5 })).toHaveLength(3);
  });
  it("counts all the places, the files, the most in one file, and upside down from a third up", () => {
    const w: WhereElse = { a: 0, b: 1, r: 0.8, at: 0, sig: "a/x", counts: { a: hist({ "0.9": 2, "0.6": 9 }), b: hist({ "0.8": 5000 }) },
      upside: { a: hist({ "0.85": 1667 }) } };
    expect(tally(w)).toEqual({ others: 5002, files: 2, perFile: 5000, upside: 0 });
    expect(tally({ ...w, upside: { a: hist({ "0.85": 1668 }) } }).upside).toBe(1668);
    expect(tally({ ...w, r: 0.95 })).toEqual({ others: 0, files: 1, perFile: 1, upside: 0 });
  });
  it("asks about the line under the pointer, else the selected one, else the only one", () => {
    expect(pickLine(["a/x", "a/y"], "a/y", "a/x")).toEqual({ sig: "a/y" });
    expect(pickLine(["a/x", "a/y"], undefined, "a/x")).toEqual({ sig: "a/x" });
    expect(pickLine(["a/x"], "b/z")).toEqual({ sig: "a/x" });
    expect(pickLine(["a/x", "a/y"])).toEqual({ choose: ["a/x", "a/y"] });
  });
  it("keeps a name that can stand inside like()", () => {
    expect(cleanName('  my "knock" {1} ')).toBe("my knock 1");
  });
});

describe("kept shapes that arrive with conditions", () => {
  const cond = { name: "knock", text: 'like({x}, "knock") and t > 0' };
  beforeEach(() => {
    useApp.getState().commit((ws) => { ws.shapes = { knock: shape(1) }; ws.conditions = []; return ws; });
    vi.spyOn(api, "evalCondition").mockResolvedValue({ results: {} });
  });
  it("renames another shape of a name that is taken, with its like(); the same one is left as it is", () => {
    const ws = { shapes: { knock: shape(1) } };
    expect(adoptShapes(ws, { knock: shape(1) }, [cond])).toEqual([cond]);
    expect(adoptShapes(ws, { knock: shape(5) }, [cond])).toEqual([{ name: "knock 2", text: 'like({x}, "knock 2") and t > 0' }]);
    expect(adoptShapes(ws, { knock: shape(5) }, [cond])[0].name).toBe("knock 2");      // again: the same "knock 2"
    expect(Object.keys(ws.shapes)).toEqual(["knock", "knock 2"]);
  });
  it("comes with a template's conditions and with My conditions, under the new name", () => {
    const ws: { shapes?: Record<string, ReturnType<typeof shape>>; conditions?: Condition[] } = { shapes: { knock: shape(1) } };
    mergeConditions(ws, [{ conditions: [{ id: "c", color: "#000", ...cond }], shapes: { knock: shape(5) } } as unknown as Template]);
    expect(ws.conditions?.[0].text).toContain('"knock 2"');
    expect(ws.shapes?.["knock 2"]).toEqual(shape(5));
    addToSession([{ ...cond, shapes: { knock: shape(7) } }]);
    const got = useApp.getState().ws;
    expect(got.conditions?.[0]).toMatchObject({ name: "knock 2", text: 'like({x}, "knock 2") and t > 0' });
    expect(got.shapes?.["knock 2"]).toEqual(shape(7));
    expect(got.shapes?.knock).toEqual(shape(1));
  });
});

describe("a file that is closed", () => {
  const w: WhereElse = { a: 0, b: 1, r: 0.8, at: 1, sig: "a/x", places: [place(1, true), place(0.9, false, "b")], counts: { b: hist({ "0.9": 1 }) } };
  it("takes its places out of the bar, and the bar with it when it is the one asked about", () => {
    useApp.setState({ whereElse: w });
    forgetRuns(["b"]);
    expect(useApp.getState().whereElse).toMatchObject({ at: 0, places: [place(1, true)], counts: {} });
    forgetRuns(["a"]);
    expect(useApp.getState().whereElse).toBeNull();
  });
});
