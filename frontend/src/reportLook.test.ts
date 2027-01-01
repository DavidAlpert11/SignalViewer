import { beforeEach, describe, expect, it } from "vitest";
import { useApp } from "./store";
import { chooseView, editingKept, firstView, forgetEditing, readReport } from "./reportLook";

describe("a report opens read, the editor as left", () => {
  beforeEach(() => forgetEditing());
  it("a written report is read; one nobody wrote is there to be written", () => {
    expect(firstView(null, true)).toBe("show");
    expect(firstView(null, false)).toBe("both");
  });
  it("whoever was editing finds the editor; whoever comes to read does not", () => {
    chooseView("write");
    expect(firstView(editingKept(), true)).toBe("write");
    readReport();
    expect(useApp.getState().reportView).toBe("show");
    expect(firstView(editingKept(), true)).toBe("show");
    chooseView("both");
    forgetEditing();                                     // a session opened
    expect(useApp.getState().reportView).toBeNull();
    expect(editingKept()).toBeNull();
  });
});
