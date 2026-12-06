import { beforeEach, describe, expect, it, vi } from "vitest";

// TR9: the working assumptions - the Columns step's role and what Across studies. The backend is never reached.
vi.mock("../api", () => ({ call: () => new Promise(() => { /* never */ }) }));

const { emptyQuestion, emptyView } = await import("./model");
const { useSweeps, acrossOf, assumptionsOf, inLikelyOrder, combosInLikelyOrder } = await import("./state");
type Study = import("./state").Study;

const col = (name: string, role: string, values?: number[]) =>
  ({ name, kind: "number", role, scale: "linear", guessRole: role, guessScale: "linear", distinct: values?.length ?? 9, missing: 0, values });

function study(): Study {
  return {
    tableId: "T", path: "/x/T.csv", name: "T", rows: 8, seconds: 0, summary: {} as never, head: [],
    columns: [col("kp", "param", [1, 2]), col("payload", "hold", [1, 3]), col("wind", "hold", [0, 6]), col("temp", "param", [0, 40]), col("err", "output")],
    question: emptyQuestion(), view: emptyView(), answer: null, evaluating: false, evalError: "", changed: false, offer: null,
    sources: [], merged: [], history: { past: [], future: [], kind: "", at: 0 }, log: [], iterations: [], tables: [], use: 0, shown: 0, picked: [],
  } as unknown as Study;
}
const now = () => useSweeps.getState().studies[0];

beforeEach(() => useSweeps.setState({ studies: [study()], active: 0, undoOrder: [], redoOrder: [] }));

describe("working assumptions (TR9)", () => {
  it("the role makes a column a scenario and an assumption, in the table's order", () => {
    useSweeps.getState().setAssume("temp", true);
    useSweeps.getState().setAssume("payload", true);
    expect(now().columns.find((c) => c.name === "temp")!.role).toBe("hold");
    expect(now().question.assume).toEqual(["temp", "payload"]);
    expect(assumptionsOf(now())).toEqual(["payload", "temp"]);
  });

  it("another role takes the column out of the assumptions; none left - the field goes", () => {
    useSweeps.getState().setAssume("wind", true);
    useSweeps.getState().setRole("wind", "hold");          // still a scenario: still an assumption
    expect(now().question.assume).toEqual(["wind"]);
    useSweeps.getState().setAssume("wind", false);         // the Columns step's Scenarios: a scenario only
    expect(now().question.assume).toBeUndefined();
    expect(now().columns.find((c) => c.name === "wind")!.role).toBe("hold");
    useSweeps.getState().setAssume("wind", true);
    useSweeps.getState().setRole("wind", "output");
    expect(now().question.assume).toBeUndefined();
  });

  it("Across studies the assumptions; the old single column without them", () => {
    expect(acrossOf(now())).toBeNull();
    useSweeps.getState().setAcross({ column: "wind", top: 2 });
    expect(acrossOf(now())).toEqual({ column: "wind", top: 2 });
    useSweeps.getState().setAssume("payload", true);
    useSweeps.getState().setAssume("wind", true);
    const a = acrossOf(now())!;
    expect(a.columns).toEqual(["payload", "wind"]);
    expect(a.column).toBe("payload");
    expect(a.top).toBe(2);
  });

  it("the anchors and the left-out combinations are kept only while the assumptions are the same", () => {
    useSweeps.getState().setAssume("payload", true);
    useSweeps.getState().setAssume("wind", true);
    useSweeps.getState().setAcross({ column: "payload", columns: ["payload", "wind"], drop: [[3, 6]], anchors: ["1 / 0"] });
    expect(acrossOf(now())!.drop).toEqual([[3, 6]]);
    useSweeps.getState().setAssume("temp", true);
    const a = acrossOf(now())!;
    expect(a.columns).toEqual(["payload", "wind", "temp"]);
    expect(a.drop).toBeUndefined();
    expect(a.anchors).toBeUndefined();
  });

  it("an assumption taken out (Removed) is not studied", () => {
    useSweeps.getState().setAssume("payload", true);
    useSweeps.getState().setAssume("wind", true);
    useSweeps.setState({ studies: [{ ...now(), question: { ...now().question, removed: ["wind"] } }] });
    expect(assumptionsOf(now())).toEqual(["payload"]);
  });
});

describe("the working assumptions from the most likely to the least (owner, 2026-12-06)", () => {
  it("orders one column's values, the unlisted after", () => {
    expect(inLikelyOrder([1, 2, 3], [2, 1, 3])).toEqual([2, 1, 3]);
    expect(inLikelyOrder([1, 2, 3], [3])).toEqual([3, 1, 2]);
    expect(inLikelyOrder([1, 2, 3], undefined)).toEqual([1, 2, 3]);
  });
  it("orders combinations as the server does: the sum of the places, then place by place", () => {
    const all = [1, 2, 3].flatMap((p) => [0, 6].map((w) => [p, w]));
    const out = combosInLikelyOrder(all, ["payload", "wind"], { payload: [2, 1, 3], wind: [6, 0] });
    expect(out.map((c) => c.join("/"))).toEqual(["2/6", "2/0", "1/6", "1/0", "3/6", "3/0"]);
  });
});
