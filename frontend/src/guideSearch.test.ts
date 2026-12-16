import { describe, expect, it } from "vitest";
import { searchGuide } from "./guideSearch";

/* DS1: the guide's search (F1) - the parts that hold the words, under their headings */
const MD = "# Guide\n\nIntro text.\n\n## Plots\n\nAbout plots.\n\n### Remove a plot\n\nThe plot's menu ▸ Remove this plot.\n\n## Files\n\nOpen files with Ctrl+O.";

describe("DS1: searching the guide", () => {
  it("nothing typed: the whole guide", () => { expect(searchGuide(MD, " ")).toBe(MD); });
  it("a part found keeps its headings above it, and nothing else", () => {
    const r = searchGuide(MD, "remove");
    expect(r).toContain("# Guide"); expect(r).toContain("## Plots"); expect(r).toContain("Remove this plot");
    expect(r).not.toContain("Ctrl+O"); expect(r).not.toContain("About plots");
  });
  it("every word must be in the part; none found: empty", () => {
    expect(searchGuide(MD, "open ctrl")).toContain("## Files");
    expect(searchGuide(MD, "quaternion").trim()).toBe("");
  });
});
