import { beforeEach, describe, expect, it } from "vitest";
import { useApp } from "./store";
import { chooseView, editingKept, enterScreen, firstView, forgetEditing, readReport } from "./reportLook";

describe("a report opens read, the editor as left", () => {
  beforeEach(() => { forgetEditing(); localStorage.clear(); useApp.setState((s) => ({ ws: { ...s.ws, report: undefined } })); });
  const write = (text: string) => useApp.setState((s) => ({ ws: { ...s.ws, report: { title: "", intro: "", summary: "", lang: "en", theme: "light", scope: "tab", doc: { v: 1, text } } } }));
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
  it("an empty report is not left in Preview by what was read before", () => {
    readReport();
    enterScreen(false, false);
    expect(useApp.getState().reportView).toBeNull();
    readReport();
    enterScreen(false, true);                            // a ready report is on its way
    expect(useApp.getState().reportView).toBe("show");
    enterScreen(true, false);
    expect(useApp.getState().reportView).toBe("show");
  });
  it("the editor of somebody with a text of their own is never forgotten", () => {
    write("# Mine");
    chooseView("write");
    readReport();                                        // an automatic report over it; Undo brings the text back
    expect(useApp.getState().reportView).toBe("write");
    expect(editingKept()).toBe("write");
  });
  it("1.65.1's Write is found after the update; its own default, Both, says nothing", () => {
    localStorage.setItem("sv.rdView", "both");
    expect(editingKept()).toBeNull();
    localStorage.setItem("sv.rdView", "write");
    expect(editingKept()).toBe("write");
    chooseView("show");
    expect(editingKept()).toBeNull();
  });
});
