import { describe, expect, it, vi } from "vitest";
import { applyState } from "./files";
import { effectiveBase, withPhoto } from "./mapBase";
import { useApp } from "./store";
import { reset } from "./test/fixtures";

describe("the ground under the map", () => {
  it("a new session stands on the realistic ground; a saved one keeps its own, and one from before it the drawing", async () => {
    expect(useApp.getInitialState().geoBase).toBe("land");
    reset([]);
    vi.stubGlobal("fetch", vi.fn(async () => new Response(JSON.stringify([]), { status: 200, headers: { "Content-Type": "application/json" } })));
    const ws = structuredClone(useApp.getState().ws);
    for (const [saved, shown] of [["auto", "auto"], ["satellite", "satellite"], ["land", "land"], [undefined, "auto"], ["no such", "auto"]] as const) {
      useApp.setState({ geoBase: "land" });
      await applyState({ version: 1, ws, workspace: ws, runs: [], ui: saved === undefined ? {} : { geoBase: saved } }).catch(() => undefined);
      expect(useApp.getState().geoBase, String(saved)).toBe(shown);
    }
    vi.unstubAllGlobals();
  });
  it("a photo lies over the realistic ground, never over the drawing", () => {
    expect(withPhoto("land", true)).toBe("land+photo");
    expect(withPhoto("land", false)).toBe("land");
    expect(withPhoto("offline", true)).toBe("offline");
    expect(effectiveBase("auto", false)).toBe("offline");
  });
});
