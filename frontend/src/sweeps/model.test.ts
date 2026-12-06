// TR7: the Report tab left Sweeps - an older study saved on it opens on the parameter sets (nothing saved is renamed)
import { describe, expect, test } from "vitest";
import { MAIN_CENTERS, normCenter, normStep } from "./model";

describe("normCenter / normStep", () => {
  test("a study saved on the Report tab or step opens on Results' lines", () => {
    expect(normCenter("report")).toBe("lines");
    expect(normStep("report")).toBe("results");
    expect(MAIN_CENTERS).not.toContain("report");
  });
  test("the results' views stay as they are; older views open the lines", () => {
    for (const c of ["lines", "charts", "next", "across"] as const) expect(normCenter(c)).toBe(c);
    expect(normCenter("explore")).toBe("lines");
  });
});
