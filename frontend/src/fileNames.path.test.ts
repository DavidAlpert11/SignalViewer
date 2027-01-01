import { describe, expect, it } from "vitest";
import { looksLikePath, startsSomewhere, typedOnList } from "./fileNames";

describe("typed letters in Open files", () => {
  it("a drive, ~ or a separator make a path", () => {
    for (const p of ["/", "/home", "\\\\server", "~", "~/runs", "C:", "c:\\data", "examples/x.csv"]) expect(looksLikePath(p)).toBe(true);
  });
  it("letters of a name filter the folder", () => {
    for (const p of ["c", "run_2", "a.csv", "x~1", "my file", "~backup", "~backup.csv"]) expect(looksLikePath(p)).toBe(false);
  });
  it("a space counts once letters were typed; ~ waits for what follows it", () => {
    expect(typedOnList("", " ")).toBeNull();
    expect(typedOnList("my", " ")).toEqual({ filter: "my " });
    expect(typedOnList("my dir", "/")).toEqual({ path: "my dir/" });
    expect(typedOnList("", "~")).toEqual({ filter: "~" });
    expect(typedOnList("~", "b")).toEqual({ filter: "~b" });
    expect(typedOnList("~", "/")).toEqual({ path: "~/" });
    expect(typedOnList("a", "Shift")).toBeNull();
  });
  it("~backup.csv goes from the folder listed, ~ and ~/ from home", () => {
    expect([startsSomewhere("~"), startsSomewhere("~/x"), startsSomewhere("~\\x"), startsSomewhere("~backup.csv")]).toEqual([true, true, true, false]);
  });
});
