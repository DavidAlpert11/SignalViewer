/* LK-1: the messages - one offer about the plots at a time; an Undo, an error and a file's offer are never pushed out. */
import { beforeEach, describe, expect, it } from "vitest";
import { useApp } from "../store";
import { isOffer } from "./slices/ui";

const run = () => {};
const texts = () => useApp.getState().toasts.map((x) => x.text);

describe("offers about the plots", () => {
  beforeEach(() => useApp.setState({ toasts: [] }));
  it("an offer is an info message about the plots with a button that does not undo the workspace", () => {
    expect(isOffer({ kind: "info", plots: true, action: { label: "To the right axis", run } })).toBe(true);
    expect(isOffer({ kind: "info", plots: true, action: { label: "Undo", run }, undoesWs: true })).toBe(false);
    expect(isOffer({ kind: "info", action: { label: "Open as 3 files", run } })).toBe(false);
    expect(isOffer({ kind: "info", plots: true })).toBe(false);
    expect(isOffer({ kind: "error", plots: true, action: { label: "Open Settings", run } })).toBe(false);
  });
  it("a new offer takes the place of the one before it; an Undo, a file's offer and an error stay", () => {
    const { toast } = useApp.getState();
    toast({ kind: "info", text: "made", action: { label: "Undo", run } });
    toast({ kind: "error", text: "could not read" });
    toast({ kind: "info", text: "starts again", action: { label: "Open as 3 files", run } });
    toast({ kind: "info", text: "offer 1", key: "flat|p1", plots: true, action: { label: "To the right axis", run } });
    expect(texts()).toEqual(["made", "could not read", "starts again", "offer 1"]);
    toast({ kind: "info", text: "offer 2", key: "flat|p2", plots: true, action: { label: "To its own plot", run } });
    expect(texts()).toEqual(["made", "could not read", "starts again", "offer 2"]);
  });
});
