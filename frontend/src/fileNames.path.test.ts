import { describe, expect, it } from "vitest";
import { looksLikePath } from "./fileNames";

describe("typed letters in Open files", () => {
  it("a drive, ~ or a separator make a path", () => {
    for (const p of ["/", "/home", "\\\\server", "~", "~/runs", "C:", "c:\\data", "examples/x.csv"]) expect(looksLikePath(p)).toBe(true);
  });
  it("letters of a name filter the folder", () => {
    for (const p of ["c", "run_2", "a.csv", "x~1", "my file"]) expect(looksLikePath(p)).toBe(false);
  });
});
