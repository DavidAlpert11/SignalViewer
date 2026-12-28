import { describe, expect, it } from "vitest";
import src from "./shortcuts.ts?raw";
import swSrc from "./sweeps/keys.ts?raw";
import { DESKTOP_ROWS, KEY_ROWS, keyRows } from "./shortcutRows";

/* DS1 (f): every key the app reacts to (shortcuts.ts, Sweeps' keys.ts) is on the shortcuts sheet (Help ▸ Keyboard shortcuts, ?) */
// a key as the code reads it (through keyOf) -> the words its row shows
const SHOWN: Record<string, string> = {
  " ": "Space", "?": "?", F1: "F1", F5: "F5", F6: "F6", ",": "Ctrl+,", "=": "Ctrl+Plus", "+": "+ / −", "-": "Ctrl+Minus", _: "Ctrl+Minus", "0": "Ctrl+0",
  PageDown: "PgDn", PageUp: "PgUp", Tab: "Ctrl+Tab", r: "R", z: "Ctrl+Z", y: "Ctrl+Y", k: "Ctrl+K", j: "Ctrl+J", p: "P", o: "Ctrl+O", s: "Ctrl+S",
  c: "C", d: "D", m: "M", n: "N", t: "T", l: "L", i: "I", b: "Ctrl+B", "]": "]", "[": "[", Backspace: "Backspace", ArrowLeft: "←", ArrowRight: "→", Home: "Home", End: "End",
  Delete: "Delete", Escape: "Esc", Enter: "Ctrl+Enter",
};
const keysOf = (code: string) => new Set([...code.matchAll(/\bk === "([^"]+)"/g)].map((m) => m[1]));

describe("DS1: the shortcuts sheet lists every key", () => {
  it("each key the app handles has a row", () => {
    const keys = new Set([...keysOf(src), ...keysOf(swSrc)]);
    expect(keys.size).toBeGreaterThan(35);
    const rows = keyRows(true).map(([k]) => k).join(" | ");
    const missing = [...keys].filter((k) => !SHOWN[k] || !rows.includes(SHOWN[k]));
    expect(missing, "add the key's row to shortcutRows.ts (and its words to SHOWN here)").toEqual([]);
    for (const extra of ["N", "Home / End", "Alt+←", "Y", "1 – 9", "1 – 4", "Space · R", "Ctrl+← →"]) expect(rows).toContain(extra);
  });
  it("no handler reads e.key past keyOf (a Hebrew layout would lose the key)", () => {
    for (const code of [src, swSrc]) expect(code.replace(/handleKeyUp[^\n]*/g, "")).not.toMatch(/\be\.key\b/);
  });
  it("Ctrl+Tab is promised only in the app's own window (a browser keeps it)", () => {
    expect(KEY_ROWS.map(([k]) => k).join(" ")).not.toContain("Ctrl+Tab");
    expect(DESKTOP_ROWS[0][0]).toContain("Ctrl+Tab");
    expect(keyRows(false)).toBe(KEY_ROWS);
  });
});
