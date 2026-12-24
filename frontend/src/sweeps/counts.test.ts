import { describe, expect, it } from "vitest";
import { translate, type TFn } from "../i18n";
import { said } from "./conclusion";
import type { Concluded } from "./model";

const t = ((k, a) => translate("en", k, a)) as TFn, plain = (x: string) => x.replace(/[\u2066-\u2069]/g, "");
const c = (code: string, args: Record<string, unknown>) => ({ code, args, text: "" }) as unknown as Concluded;

describe("a count is a whole number, never four digits of it (U9)", () => {
  it("in every sentence of the server's", () => {
    expect(plain(said(t, c("tried", { n: 12, of: 12832 })))).toContain("12,832");
    expect(plain(said(t, c("h_meet", { k: 12345, of: 1234567 })))).toMatch(/12,345.*1,234,567/);
  });
  it("and a value keeps its digits", () => {
    expect(plain(said(t, c("h_val", { goal: "miss", then: 12.34567 })))).toContain("12.35");
  });
});
