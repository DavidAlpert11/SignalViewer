import { describe, expect, it } from "vitest";
import { autosaveKept, autosaveReasonIsNew } from "./autosaveNotice";

describe("the autosave's failure notice (RB-1)", () => {
  it("is said once per reason, and again after it worked in between", () => {
    autosaveKept();
    expect(autosaveReasonIsNew("the disk is full")).toBe(true);
    expect(autosaveReasonIsNew("the disk is full")).toBe(false);
    expect(autosaveReasonIsNew("the folder cannot be written to")).toBe(true);
    autosaveKept();
    expect(autosaveReasonIsNew("the folder cannot be written to")).toBe(true);
  });
});
