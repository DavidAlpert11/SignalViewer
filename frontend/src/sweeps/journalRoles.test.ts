/* A changed role in the journal and the report, in the page's words and its language - never its code ("ignore → hold"). */
import { expect, it } from "vitest";
import { translate, type TFn } from "../i18n";
import { journalLine } from "./journal";
import type { LogEntry } from "./model";

it("names the roles as the Columns page does", () => {
  const e = { at: "2026-12-24T10:00:00Z", kind: "roles", args: { key: "roles", list: "wind: ignore → hold, x y: param → output" } } as unknown as LogEntry;
  const line = (l: "en" | "he") => journalLine(((k: never, a?: never) => translate(l, k, a)) as unknown as TFn, e);
  for (const l of ["en", "he"] as const) {
    const s = line(l);
    expect(s).not.toMatch(/\bignore\b|→ hold\b|\bparam\b/);
    expect(s).toContain(`wind: ${translate(l, "swRoleIgnore")}`);
    expect(s).toContain(translate(l, "swOneOutput"));
  }
});
