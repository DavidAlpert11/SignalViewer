import { describe, expect, it } from "vitest";
import { chainTabs, stageMark } from "./chainTabs";
import { markHeight, type Track3 } from "./components/globe3dParts";
import { stepOf } from "./components/mapGrid";

const el = (o: object) => ({ element: "x", label: "x", status: "ok", text: "", why: [], ids: [], ...o });
const chain = (items: object[], stages: Record<string, unknown>, cards: object = { actuators: { ok: "Every actuator moved as it was told (2).", rows: [] } }) => ({
  runId: "r", mode: null, stageWords: { actuators: "Actuators" }, kindWords: {}, table: [],
  stages: { actuators: { status: "limit", elements: [el({ label: "act.thr", status: "limit", ids: ["r/act.thr_cmd", "r/act.thr"] }), el({ label: "act.ail", ids: ["r/act.ail_cmd", "r/act.ail"] })] } },
  answer: { front: { list: { n: items.length, items, flags: [] }, stages, cards } } }) as never;

describe("a mark follows its sentence, and a stage draws what it accuses", () => {
  it("nothing stands out: sound, whatever an element's table holds", () => {
    const ch = chain([], {});
    expect(stageMark(ch, "actuators")).toBe("✔");
    expect(chainTabs(ch)[0].plots.map((p) => p.title)).toEqual(["act.thr", "✔ act.ail"]);
  });
  it("a signal no check of the stage draws is its first plot, its command with it", () => {
    const lost = { id: "a", stage: "actuators", signals: ["act.thr_cmd", "truth.thrust"], also: [], text: "truth.thrust gave nothing" };
    const tab = chainTabs(chain([lost], { actuators: {} }))[0];
    expect(tab.name).toBe("◐ Actuators");
    expect(tab.plots[0].ids[0]).toBe("r/truth.thrust");
    expect(tab.plots[0].title).toBe("truth.thrust");
  });
});

describe("where a mark stands", () => {
  const tr = { t: Float64Array.from([0, 10, 20]), alt: Float32Array.from([60, 80, 100]), ground: Float32Array.from([620, 600, 500]) } as unknown as Track3;
  const o = { id: "o", kind: "aircraft", altRef: "home" } as never;
  it("as high as its object is drawn: above the ground where it began", () => {
    expect(markHeight(80, 10, [o], { o: tr }, false)).toBe(700);
    expect(markHeight(90, 10, [o], { o: tr }, true)).toBe(710);                    // a waypoint: its own height, read the same way
    expect(markHeight(80, 10, [{ id: "o", kind: "aircraft" } as never], { o: tr }, false)).toBe(80);
  });
});

it("the plain ground's squares are round numbers of metres, about eight across", () => {
  const at = (m: number) => stepOf({ a: { lat: Float64Array.from([0, m / 111000]), lon: Float64Array.from([0, 0]) } as never });
  expect([at(1300), at(90), at(20000)]).toEqual([200, 10, 2000]);
});

describe("going to a finding", () => {
  it("shows no time before the recording or after it, and the height fits the place again", async () => {
    const { actions, activeTab, rangeKey, useApp, yRangeKey } = await import("./store");
    useApp.setState({ runs: [{ id: "r", name: "f.csv", format: "csv", start: 0, end: 230, signals: [] } as never] });
    const tab = activeTab(useApp.getState().ws), p = tab.plots[0];
    useApp.setState({ yRanges: { [yRangeKey(tab, p)]: [3.6, 6] } });
    actions.showSpan(116, 230);
    expect(useApp.getState().ranges[rangeKey(tab, p)]).toEqual([59, 230]);
    expect(useApp.getState().yRanges[yRangeKey(tab, p)]).toBeUndefined();
  });
});
