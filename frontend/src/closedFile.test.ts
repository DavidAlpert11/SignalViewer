import { beforeEach, describe, expect, it } from "vitest";
import { useApp } from "./store";

describe("an answer that came after its file was closed", () => {
  beforeEach(() => useApp.setState({ runs: [{ id: "a1" }] as never, toasts: [] }));
  const said = (text: string) => { useApp.getState().toast({ kind: "error", text }); return useApp.getState().toasts.length; };
  it("says nothing of a file closed here", () => {
    expect(said("This file was closed (run b2).")).toBe(0);
  });
  it("says it of a file the page still shows, and every other error", () => {
    expect(said("This file was closed (run a1).")).toBe(1);
    expect(said("Could not read the file.")).toBe(2);
  });
});
