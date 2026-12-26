// KB-2: the keys a person changed
import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { applyKeymap, chordOf, isFixedKey, keysNow, KEY_COMMANDS, KEY_SETS, NO_KEYMAP, shownKeys, SPACE_IS_CURSOR, takenBy, validKeymap, withKey, type Keymap } from "./keymap";
import src from "./shortcuts.ts?raw";
import { translate } from "./i18n";
import { KEY_ROWS } from "./shortcutRows";
import { handleKey } from "./shortcuts";
import { actions, useApp } from "./store";
import { reset, run } from "./test/fixtures";

type Ev = Partial<Pick<KeyboardEvent, "key" | "code" | "ctrlKey" | "shiftKey" | "altKey" | "metaKey">> & { target?: unknown };
function press(e: Ev) {
  let prevented = false;
  const ev = { key: "", code: "", ctrlKey: false, shiftKey: false, altKey: false, metaKey: false, defaultPrevented: false, target: { tagName: "BODY", closest: () => null }, ...e,
    preventDefault() { prevented = true; } };
  handleKey(ev as unknown as KeyboardEvent);
  return prevented;
}
const INPUT = { tagName: "INPUT", closest: () => null };
const use = (m: Keymap) => { expect(validKeymap(m)).toBe(true); applyKeymap(m); useApp.setState({ keymap: m }); };
const on = () => useApp.getState().cursor.on;

beforeEach(() => {
  reset([run("a", ["Speed", "RPM"])]);
  actions.addSignal("a/Speed");
  useApp.setState({ area: "recordings", cursor: { on: false, dual: false, t1: null, t2: null }, browserOpen: false, soloPlot: false, settingsOpen: false, menu: null, paletteOpen: false });
});
afterEach(() => use(NO_KEYMAP));

describe("the table", () => {
  it("each set gives every command one key of its own, and none that is fixed", () => {
    for (const set of Object.keys(KEY_SETS) as (keyof typeof KEY_SETS)[]) {
      const keys = [...keysNow({ set, keys: {} }).values()];
      expect(new Set(keys).size, set).toBe(keys.length);
      for (const k of Object.values(KEY_SETS[set])) expect(isFixedKey(k), k).toBe(false);
      expect(validKeymap({ set, keys: {} })).toBe(true);
    }
  });
  it("every key of the table is one the shortcuts sheet says, and the app reacts to", () => {
    const said = KEY_ROWS.flatMap(([k]) => k.split(/ · | \/ /));
    for (const [id, , k] of KEY_COMMANDS) if (id !== "noteSpan") expect(said, id).toContain(k);
    expect(src).toContain("asBuilt(pressed)");
  });
  it("a key that is taken is swapped; back to the set's leaves nothing saved", () => {
    const m = withKey(NO_KEYMAP, "cursor", "M");
    expect(m.keys).toEqual({ cursor: "M", solo: "C" });
    expect(takenBy(m, "cursor", "C")).toBe("solo");
    expect(withKey(m, "cursor", "C")).toEqual(NO_KEYMAP);
  });
  it("what was saved is used only whole", () => {
    for (const bad of [null, 3, { set: "x", keys: {} }, { set: "own" }, { set: "own", keys: { nothing: "J" } }, { set: "own", keys: { cursor: "Esc" } }, { set: "own", keys: { cursor: "D" } }, { set: "own", keys: { cursor: 4 } }])
      expect(validKeymap(bad), JSON.stringify(bad)).toBe(false);
  });
  it("Space is a key like the others: 1.62's choice of it for the cursor is a keymap, and may be swapped back", () => {
    expect(validKeymap(SPACE_IS_CURSOR)).toBe(true);
    expect(withKey(NO_KEYMAP, "cursor", "Space").keys).toEqual({ cursor: "Space", fitView: "C" });
    expect(withKey(SPACE_IS_CURSOR, "fitView", "Space").keys).toEqual({ cursor: "" });
  });
  it("a key is written the same on every layout", () => {
    expect(chordOf({ key: "ב", code: "KeyC", ctrlKey: false, metaKey: false, altKey: false, shiftKey: false })).toBe("C");
    expect(chordOf({ key: "?", code: "Slash", ctrlKey: false, metaKey: false, altKey: false, shiftKey: true })).toBe("?");
    expect(chordOf({ key: "O", code: "KeyO", ctrlKey: true, metaKey: false, altKey: false, shiftKey: true })).toBe("Ctrl+Shift+O");
    expect(chordOf({ key: "Shift", code: "ShiftLeft", ctrlKey: false, metaKey: false, altKey: false, shiftKey: true })).toBe("");
  });
});

describe("pressed", () => {
  it("the new key does it, on a Hebrew layout too; the old one does nothing, with Shift neither", () => {
    use(withKey(NO_KEYMAP, "cursor", "J"));
    press({ key: "c", code: "KeyC" }); press({ key: "C", code: "KeyC", shiftKey: true });
    expect(on()).toBe(false);
    press({ key: "ח", code: "KeyJ" });
    expect(on()).toBe(true);
  });
  it("two that were swapped each do the other's", () => {
    use(withKey(NO_KEYMAP, "cursor", "M"));
    press({ key: "c", code: "KeyC" });
    expect([on(), useApp.getState().soloPlot]).toEqual([false, true]);
    press({ key: "m", code: "KeyM" });
    expect(on()).toBe(true);
  });
  it("a file command given a letter is not fired by typing it, and the browser does not get the key given up", () => {
    use(withKey(NO_KEYMAP, "open", "J"));
    expect(press({ key: "j", code: "KeyJ", target: INPUT })).toBe(false);
    expect(useApp.getState().browserOpen).toBe(false);
    expect(press({ key: "o", code: "KeyO", ctrlKey: true })).toBe(true);
    expect(useApp.getState().browserOpen).toBe(false);
    press({ key: "j", code: "KeyJ" });
    expect(useApp.getState().browserOpen).toBe(true);
  });
  it("Ctrl+Z in a field stays the text's own when Undo has another key", () => {
    use(withKey(NO_KEYMAP, "undo", "Ctrl+U"));
    expect(press({ key: "z", code: "KeyZ", ctrlKey: true, target: INPUT })).toBe(false);
    const was = useApp.getState().ws;
    actions.setLayout(2, 1);
    press({ key: "u", code: "KeyU", ctrlKey: true });
    expect(useApp.getState().ws).toEqual(was);
  });
  it("the ready sets work, and the keys they do not name stay", () => {
    use({ set: "matlab", keys: {} });
    press({ key: "i", code: "KeyI", ctrlKey: true });
    expect(on()).toBe(true);
    press({ key: "d", code: "KeyD" });
    expect(useApp.getState().cursor.dual).toBe(true);
  });
});

it("every sentence and row says the key there is now, in both languages", () => {
  expect(translate("en", "need_cursor")).toBe("the cursor on (C)");
  use(withKey(withKey(NO_KEYMAP, "cursor", "J"), "evNext", "K"));
  expect(translate("en", "need_cursor")).toBe("the cursor on (J)");
  expect(translate("he", "cursorOff")).toContain("(J)");
  expect([shownKeys("C · Space"), shownKeys("] / ["), shownKeys("Ctrl+K")]).toEqual(["J · Space", "K / [", "Ctrl+K"]);
  expect(translate("en", "g3CamAboveHint")).toContain("(T)");             // the map's own key, not one of these
});
