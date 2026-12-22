/* LK-1: the messages - one offer at a time; an Undo and an error are never pushed out by an offer. */
import { beforeEach, describe, expect, it } from "vitest";
import { useApp } from "../store";
import { isOffer } from "./slices/ui";

const run = () => {};
const texts = () => useApp.getState().toasts.map((x) => x.text);

describe("offers", () => {
  beforeEach(() => useApp.setState({ toasts: [], lang: "en" }));
  it("an offer is an info message whose button is not Undo", () => {
    expect(isOffer({ kind: "info", action: { label: "To the right axis", run } }, "Undo")).toBe(true);
    expect(isOffer({ kind: "info", action: { label: "Undo", run } }, "Undo")).toBe(false);
    expect(isOffer({ kind: "info", action: { label: "Back", run }, undoesWs: true }, "Undo")).toBe(false);
    expect(isOffer({ kind: "info" }, "Undo")).toBe(false);
    expect(isOffer({ kind: "error", action: { label: "Open Settings", run } }, "Undo")).toBe(false);
  });
  it("a new offer takes the place of the one before it; an Undo, a plain message and an error stay", () => {
    const { toast } = useApp.getState();
    toast({ kind: "info", text: "made", action: { label: "Undo", run } });
    toast({ kind: "error", text: "could not read" });
    toast({ kind: "info", text: "plain" });
    toast({ kind: "info", text: "offer 1", action: { label: "To the right axis", run } });
    expect(texts()).toEqual(["made", "could not read", "plain", "offer 1"]);
    toast({ kind: "info", text: "offer 2", action: { label: "Join", run } });
    expect(texts()).toEqual(["made", "could not read", "plain", "offer 2"]);
  });
});
