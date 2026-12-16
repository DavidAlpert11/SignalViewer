import { describe, expect, it } from "vitest";
import { clickable, menuRows } from "./menuRows";
import type { MenuItem } from "./store";

const it_ = (label: string, extra: Partial<MenuItem> = {}): MenuItem => ({ label, run: () => {}, ...extra });

describe("DS1: a menu's rows", () => {
  it("a heading at the top level opens a named group up to the next heading or separator", () => {
    const rows = menuRows([it_("With the 2 selected", { heading: true }), it_("A − B"), it_("B − A"), it_("", { sep: true }), it_("Properties…")]);
    expect(rows.map((r) => r.kind)).toEqual(["group", "item", "item"]);
    const g = rows[0];
    if (g.kind !== "group") throw new Error("not a group");
    expect(g.head.label).toBe("With the 2 selected");
    expect(g.items.map((x) => [x.item.label, x.i])).toEqual([["A − B", 1], ["B − A", 2]]);
    expect(rows[1].kind === "item" && rows[1].item.sep).toBe(true);
  });
  it("two headings in a row: each its own group; items before any heading stay items", () => {
    const rows = menuRows([it_("Open"), it_("One", { heading: true }), it_("a"), it_("Two", { heading: true }), it_("b", { items: [it_("c")] })]);
    expect(rows.map((r) => (r.kind === "group" ? `[${r.head.label}:${r.items.length}]` : r.item.label))).toEqual(["Open", "[One:1]", "[Two:1]"]);
  });
  it("what can be clicked leaves headings and separators out", () => {
    expect(clickable([it_("H", { heading: true }), it_("a"), it_("", { sep: true }), it_("b")]).map((x) => x.label)).toEqual(["a", "b"]);
  });
});
