/* LK-1: a panel id this version does not know (a newer version's, a state file's) is "no panel" - it used to blank
   the whole window ("Cannot read properties of undefined (reading 'place')"). */
import { describe, expect, it } from "vitest";
import type { PanelId } from "../store";
import { RAIL, canFill, isFull, knownPanel, pageOnScreen, panelDef, shownPanel } from "./rail";

const unknown = "future-panel" as PanelId;
const full = { panelFull: {}, whatChanged: null, parted: null } as unknown as Parameters<typeof isFull>[1];

describe("an unknown panel id", () => {
  it("is not a known panel; every id of the rail is", () => {
    expect(knownPanel(unknown)).toBe(false);
    expect(knownPanel(null)).toBe(false);
    for (const r of RAIL) expect(knownPanel(r.id)).toBe(true);
  });
  it("shows no panel, with or without files", () => {
    expect(shownPanel({ panel: unknown, panelChosen: true }, true)).toBeNull();
    expect(shownPanel({ panel: unknown, panelChosen: false }, false)).toBeNull();
    expect(shownPanel({ panel: "data", panelChosen: true }, true)).toBe("data");
  });
  it("never throws where a panel is looked up", () => {
    expect(() => panelDef(unknown)).not.toThrow();
    expect(panelDef(unknown).place).toBe("side");
    expect(canFill(unknown)).toBe(false);
    expect(isFull(unknown, full)).toBe(false);
    expect(pageOnScreen({ ...full, panel: unknown, area: "recordings", runs: [] } as unknown as Parameters<typeof pageOnScreen>[0])).toBe(false);
  });
});
