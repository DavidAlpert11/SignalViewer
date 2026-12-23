import { describe, expect, it } from "vitest";
import { forgetServer, serverRestarted } from "./serverRestart";

describe("the page notices that its server was started again (RB-1)", () => {
  it("the first answer is the mark, another start is a restart - said once", () => {
    forgetServer();
    expect(serverRestarted(undefined)).toBe(false);     // an older server: no id, nothing said
    expect(serverRestarted("100-1")).toBe(false);
    expect(serverRestarted("100-1")).toBe(false);
    expect(serverRestarted("200-9")).toBe(true);
    expect(serverRestarted("200-9")).toBe(false);
  });
});
