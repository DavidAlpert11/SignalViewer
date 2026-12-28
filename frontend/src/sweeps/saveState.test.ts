import { describe, expect, it } from "vitest";
import { saveSaid } from "./saveState";

const at = new Date(2026, 0, 2, 12, 40).getTime();

describe("the word beside Save", () => {
  it("not saved: there is no file", () => expect(saveSaid({ file: false, changed: true }, "en")).toMatchObject({ key: "svNever", unsaved: true }));
  it("saved, with the time it was written", () => expect(saveSaid({ file: true, changed: false, at }, "en")).toEqual({ key: "svAt", time: "12:40", unsaved: false }));
  it("changed since that time", () => expect(saveSaid({ file: true, changed: true, at }, "he")).toEqual({ key: "svSince", time: "12:40", unsaved: true }));
  it("opened from a file: saved, or changed, with no time", () => {
    expect(saveSaid({ file: true, changed: false }, "en").key).toBe("svSaved");
    expect(saveSaid({ file: true, changed: true }, "en").key).toBe("svChanged");
  });
});
