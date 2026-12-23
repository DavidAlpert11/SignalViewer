// KB-1: one way to read a key for a shortcut - the same key on every keyboard layout
import { describe, expect, it } from "vitest";
import { isPressable, isTyping, keyOf, overlayOpen } from "./keys";

describe("keyOf", () => {
  it("a Latin letter is itself, lower case (Caps Lock, Shift)", () => {
    expect(keyOf({ key: "r", code: "KeyR" })).toBe("r");
    expect(keyOf({ key: "R", code: "KeyR" })).toBe("r");
  });
  it("another layout's Latin letter wins over the key's place (AZERTY: the key at Q's place types a)", () => {
    expect(keyOf({ key: "a", code: "KeyQ" })).toBe("a");
    expect(keyOf({ key: "z", code: "KeyW" })).toBe("z");
    expect(keyOf({ key: ",", code: "KeyM" })).toBe(",");
  });
  it("a Hebrew layout: every letter key by its place", () => {
    const HE: [string, string][] = [["ר", "KeyR"], ["ב", "KeyC"], ["ג", "KeyD"], ["פ", "KeyP"], ["צ", "KeyM"], ["מ", "KeyN"], ["ט", "KeyY"], ["א", "KeyT"],
      ["ך", "KeyL"], ["ן", "KeyI"], ["ל", "KeyK"], ["ם", "KeyO"], ["ד", "KeyS"], ["ז", "KeyZ"], ["נ", "KeyB"], ["כ", "KeyF"], ["ס", "KeyX"], ["ה", "KeyV"], ["ש", "KeyA"]];
    for (const [key, code] of HE) expect(keyOf({ key, code }), code).toBe(code[3].toLowerCase());
    // its two letter keys that type punctuation
    expect(keyOf({ key: "/", code: "KeyQ" })).toBe("q");
    expect(keyOf({ key: "'", code: "KeyW" })).toBe("w");
  });
  it("Russian, Greek, Arabic letters too", () => {
    expect(keyOf({ key: "к", code: "KeyR" })).toBe("r");
    expect(keyOf({ key: "ρ", code: "KeyR" })).toBe("r");
    expect(keyOf({ key: "ق", code: "KeyR" })).toBe("r");
  });
  it("the brackets by their place where the layout mirrors them; comma and slash where it types something else", () => {
    expect(keyOf({ key: "[", code: "BracketLeft" })).toBe("[");
    expect(keyOf({ key: "]", code: "BracketLeft" })).toBe("[");          // Hebrew
    expect(keyOf({ key: "[", code: "BracketRight" })).toBe("]");
    expect(keyOf({ key: "ת", code: "Comma" })).toBe(",");
    expect(keyOf({ key: ",", code: "Quote" })).toBe(",");                // where the Hebrew layout types a comma
    expect(keyOf({ key: ".", code: "Slash" })).toBe("/");
    expect(keyOf({ key: "?", code: "Slash", shiftKey: true })).toBe("?");
  });
  it("named keys, digits and signs as they are", () => {
    for (const key of ["Enter", "Escape", "ArrowLeft", "F5", "PageDown", " ", "+", "-", "=", "0", "7", "Backspace", "Delete", "Home"]) expect(keyOf({ key, code: "X" })).toBe(key);
    expect(keyOf({ key: "1", code: "Numpad1" })).toBe("1");
    expect(keyOf({ key: "Unidentified" })).toBe("Unidentified");
  });
});

describe("where a key may act", () => {
  const el = (tag: string, role?: string) => ({ tagName: tag, closest: (sel: string) => (sel.includes(tag.toLowerCase()) || (role && sel.includes(`[role="${role}"]`)) ? {} : null) });
  it("typing: fields only", () => {
    expect(isTyping({ tagName: "INPUT" })).toBe(true);
    expect(isTyping({ tagName: "TEXTAREA" })).toBe(true);
    expect(isTyping({ tagName: "SELECT" })).toBe(true);
    expect(isTyping({ tagName: "DIV", isContentEditable: true })).toBe(true);
    expect(isTyping({ tagName: "BUTTON" })).toBe(false);
    expect(isTyping(null)).toBe(false);
  });
  it("Space belongs to a button, a tab, a menu item - not to the body or a plot", () => {
    expect(isPressable(el("button"))).toBe(true);
    expect(isPressable(el("span", "tab"))).toBe(true);
    expect(isPressable(el("span", "menuitem"))).toBe(true);
    expect(isPressable(el("div"))).toBe(false);
    expect(isPressable(null)).toBe(false);
  });
  it("a key from inside a dialog or a menu is an overlay's", () => {
    expect(overlayOpen({ closest: () => ({}) })).toBe(true);
    expect(overlayOpen({ closest: () => null })).toBe(false);
  });
});
