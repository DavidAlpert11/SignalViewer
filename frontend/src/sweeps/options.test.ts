import { describe, expect, it } from "vitest";
import { addOption, branches, optionColumns, ownedColumns, placeOf, prune, removeOption, setOwned, treeText } from "./options";

describe("SX3 option tree", () => {
  const root = addOption(null, "controller", ["PID", "LQR"]);
  const t1 = setOwned(setOwned(root, [["controller", "PID"]], "kp", true), [["controller", "LQR"]], "q", true);
  const t2 = addOption(t1, "filter_type", ["A", "B"], [["controller", "PID"]]);
  const tree = setOwned(t2, [["controller", "PID"], ["filter_type", "A"]], "fa", true);

  it("builds a two-level tree", () => {
    expect(treeText(tree)).toBe("controller: PID (kp, filter_type: A (fa) / B) / LQR (q)");
    expect(optionColumns(tree)).toEqual(["controller", "filter_type"]);
    expect(ownedColumns(tree).sort()).toEqual(["fa", "kp", "q"]);
    expect(placeOf(tree, "filter_type")).toEqual([["controller", "PID"]]);
    expect(branches(tree).map((b) => b.map((x) => x[1]).join("/"))).toEqual(["PID/A", "PID/B", "LQR"]);
  });

  it("takes a parameter out, an option out, and prunes missing columns", () => {
    expect(treeText({ column: "_source", values: { "a.csv": {}, "b.csv": {} } }, (_c, v) => (v === undefined ? "table" : v.replace(".csv", "")))).toBe("table: a / b");       // (never the app's own column)
    expect(treeText(setOwned(tree, [["controller", "PID"]], "kp", false))).toBe("controller: PID (filter_type: A (fa) / B) / LQR (q)");
    expect(treeText(removeOption(tree, "filter_type"))).toBe("controller: PID (kp) / LQR (q)");
    expect(removeOption(tree, "controller")).toBeUndefined();
    expect(treeText(prune(tree, (c) => c !== "fa"))).toBe("controller: PID (kp, filter_type: A / B) / LQR (q)");
    expect(addOption(tree, "other", [1, 2])).toBe(tree);         // one root
  });
});
