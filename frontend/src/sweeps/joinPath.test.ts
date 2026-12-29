import { describe, expect, it } from "vitest";
import { joinPath } from "./fileMenu";

describe("joinPath", () => {
  it("takes the .. of a table beside the file out, keeping the system's separator", () => {
    expect(joinPath("/data/studies", "../tables/t.csv")).toBe("/data/tables/t.csv");
    expect(joinPath("/data/studies/", "./t.csv")).toBe("/data/studies/t.csv");
    expect(joinPath("C:\\data\\studies", "../t.csv")).toBe("C:\\data\\t.csv");
  });
});
