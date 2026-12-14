import { describe, expect, it } from "vitest";
import { findingText } from "./components/HealthRow";
import { translate, type TKey } from "./i18n";
import type { HealthFinding } from "./api";

const req = { status: "fail", message: "Roll: 3 times outside, first at 1.2 s; worst 4.5 above the upper limit at 2 s",
  violations: 3, first: 1.2, worst: 4.5, worstT: 2 };
const f: HealthFinding = { code: "rule", level: "error", t: 1.2, spans: [], signals: ["Roll"],
  vals: { profile: "Lab", name: "Roll", msg: req.message }, req };

describe("a profile's failed limit in the page's language (RC4)", () => {
  it("reads in Hebrew in the Hebrew page", () => {
    const he = findingText((k: TKey, v) => translate("he", k, v), f);
    expect(he).toContain("חריגות");
    expect(he).not.toContain("times outside");
  });
  it("keeps the English sentence's facts", () => {
    expect(findingText((k: TKey, v) => translate("en", k, v), f)).toContain("Roll: 3 times outside, first at 1.200 s; worst 4.5 above the upper limit at 2.000 s");
  });
  it("leaves a finding saved before (no req) as written", () => {
    const { req: _r, ...old } = f;
    expect(findingText((k: TKey, v) => translate("he", k, v), old)).toContain("3 times outside");
  });
});
