import { describe, expect, it } from "vitest";
import src from "./shortcuts.ts?raw";
import { KEY_ROWS } from "./shortcutRows";

/* DS1 (f): every key the app reacts to (shortcuts.ts) is on the shortcuts sheet (Help ▸ Keyboard shortcuts, ?) */
// a key as shortcuts.ts reads it -> the words its row shows
const SHOWN: Record<string, string> = {
  " ": "Space", "?": "?", F1: "F1", F5: "F5", ",": "Ctrl+,", "=": "Ctrl+Plus", "+": "Ctrl+Plus", "-": "Ctrl+Minus", "0": "Ctrl+0",
  PageDown: "PgDn", PageUp: "PgUp", Tab: "Ctrl+Tab", r: "R", z: "Ctrl+Z", y: "Ctrl+Y", k: "Ctrl+K", p: "P", o: "Ctrl+O", s: "Ctrl+S",
  d: "D", m: "M", n: "N", "]": "]", "[": "[", Backspace: "Backspace", ArrowLeft: "←", ArrowRight: "→", Home: "Home", End: "End",
  Delete: "Delete", Escape: "Esc",
};

describe("DS1: the shortcuts sheet lists every key", () => {
  it("each e.key the app handles has a row", () => {
    const keys = new Set([...src.matchAll(/e\.key(?:\.toLowerCase\(\))? === "([^"]+)"/g)].map((m) => m[1]));
    expect(keys.size).toBeGreaterThan(20);
    const rows = KEY_ROWS.map(([k]) => k).join(" | ");
    const missing = [...keys].filter((k) => !SHOWN[k] || !rows.includes(SHOWN[k]));
    expect(missing, "add the key's row to shortcutRows.ts (and its words to SHOWN here)").toEqual([]);
    for (const extra of ["N", "Home / End", "Alt+←"]) expect(rows).toContain(extra);
  });
});
