// KB-1: the app's keys - on a Latin and on a Hebrew layout, Space = fit, C = the cursor, nothing through an overlay
import { beforeEach, describe, expect, it, vi } from "vitest";

const prefs = new Map<string, unknown>();
vi.mock("./prefs", async (orig) => ({ ...(await orig<typeof import("./prefs")>()),
  getPrefValue: (k: string) => prefs.get(k), setPref: (k: string, v: unknown) => { prefs.set(k, v); } }));

import { actions, activeTab, useApp } from "./store";
import { reset, run } from "./test/fixtures";
import { handleKey, TEXT_SCALES } from "./shortcuts";
import { markFocus, registerFit } from "./keys";
import { applyKeymap, NO_KEYMAP, SPACE_IS_CURSOR } from "./keymap";

type Ev = Partial<Pick<KeyboardEvent, "key" | "code" | "ctrlKey" | "shiftKey" | "altKey" | "metaKey">> & { target?: unknown };
const BODY = { tagName: "BODY", closest: () => null };
const BUTTON = { tagName: "BUTTON", closest: (sel: string) => (sel.startsWith("button") ? {} : null) };
const INPUT = { tagName: "INPUT", closest: () => null };
const IN_DIALOG = { tagName: "DIV", closest: (sel: string) => (sel.includes('[role="dialog"]') ? {} : null) };
function press(e: Ev) {
  let prevented = false;
  const ev = { key: "", code: "", ctrlKey: false, shiftKey: false, altKey: false, metaKey: false, defaultPrevented: false, target: BODY, ...e,
    preventDefault() { prevented = true; (ev as { defaultPrevented: boolean }).defaultPrevented = true; } };
  handleKey(ev as unknown as KeyboardEvent);
  return prevented;
}
const st = () => useApp.getState();
const tab = () => activeTab(st().ws);
const xKey = () => tab().id;                // the tab's time axes are linked by default

beforeEach(() => {
  prefs.clear();
  reset([run("a", ["Speed", "RPM"])]);
  actions.setLayout(2, 1);
  actions.addSignal("a/Speed");
  useApp.setState({ area: "recordings", ranges: {}, yRanges: {}, zoomHistory: {}, xViews: {}, cursor: { on: false, dual: false, t1: null, t2: null },
    uiScale: 1, soloPlot: false, panel: "data", inspectorOpen: false, selected: null, menu: null, paletteOpen: false, helpOpen: false, settingsOpen: false });
});

/* every plain key: [Latin key, its code, the Hebrew layout's character on that key] */
const LETTERS: Record<string, [string, string, string]> = {
  c: ["c", "KeyC", "ב"], d: ["d", "KeyD", "ג"], r: ["r", "KeyR", "ר"], m: ["m", "KeyM", "צ"], y: ["y", "KeyY", "ט"], t: ["t", "KeyT", "א"],
  l: ["l", "KeyL", "ך"], i: ["i", "KeyI", "ן"], p: ["p", "KeyP", "פ"], k: ["k", "KeyK", "ל"], o: ["o", "KeyO", "ם"], z: ["z", "KeyZ", "ז"], b: ["b", "KeyB", "נ"],
};
const LAYOUTS = [["Latin", 0], ["Hebrew", 2]] as const;

describe.each(LAYOUTS)("the keys on a %s layout", (_name, at) => {
  const ev = (letter: keyof typeof LETTERS, more: Ev = {}): Ev => ({ key: LETTERS[letter][at], code: LETTERS[letter][1], ...more });

  it("C puts the cursor, D the second one", () => {
    press(ev("c"));
    expect(st().cursor.on).toBe(true);
    expect(st().cursor.t1).toBe(5);
    press(ev("d"));
    expect(st().cursor.dual).toBe(true);
    press(ev("c"));
    expect(st().cursor.on).toBe(false);
  });
  it("R fits the view; Y the values only, T the time only", () => {
    const yKey = tab().plots[0].id;
    useApp.setState({ ranges: { [xKey()]: [2, 4] }, yRanges: { [yKey]: [0, 1] } });
    press(ev("y"));
    expect(st().ranges[xKey()]).toEqual([2, 4]);
    expect(st().yRanges[yKey] ?? null).toBeNull();
    useApp.setState({ yRanges: { [yKey]: [0, 1] } });
    press(ev("t"));
    expect(st().ranges[xKey()] ?? null).toBeNull();
    expect(st().yRanges[yKey]).toEqual([0, 1]);
    useApp.setState({ ranges: { [xKey()]: [2, 4] } });
    press(ev("r"));
    expect(st().ranges[xKey()] ?? null).toBeNull();
    expect(st().yRanges[yKey] ?? null).toBeNull();
  });
  it("M one plot at a time, L links the time axes, I the Inspector, P plays", () => {
    press(ev("m"));
    expect(st().soloPlot).toBe(true);
    const linked = !!tab().linkX;
    press(ev("l"));
    expect(!!tab().linkX).toBe(!linked);
    press(ev("i"));
    expect(st().inspectorOpen).toBe(true);
    const playing = st().playing;
    press(ev("p"));
    expect(st().playing).toBe(!playing);
    press(ev("p"));
  });
  it("Ctrl+K the palette, Ctrl+O the files, Ctrl+Z / Ctrl+Y undo and redo, Ctrl+B the Data panel", () => {
    expect(press(ev("k", { ctrlKey: true }))).toBe(true);
    expect(st().paletteOpen).toBe(true);
    useApp.setState({ paletteOpen: false });
    press(ev("o", { ctrlKey: true }));
    expect(st().browserOpen).toBe(true);
    useApp.setState({ browserOpen: false });
    const n = () => tab().plots[0].signals.length;
    expect(n()).toBe(1);
    press(ev("z", { ctrlKey: true }));
    expect(n()).toBe(0);
    press(ev("y", { ctrlKey: true }));
    expect(n()).toBe(1);
    press(ev("b", { ctrlKey: true }));
    expect(st().panel).toBeNull();
    press(ev("b", { ctrlKey: true }));
    expect(st().panel).toBe("data");
  });
  it("the comma (Ctrl+, = Settings) and the brackets by their place", () => {
    press(at ? { key: "ת", code: "Comma", ctrlKey: true } : { key: ",", code: "Comma", ctrlKey: true });
    expect(st().settingsOpen).toBe(true);
  });
  it("a letter typed into a field is text, not a shortcut", () => {
    for (const k of ["c", "d", "m", "l", "i"] as const) press(ev(k, { target: INPUT }));
    expect(st().cursor.on).toBe(false);
    expect(st().soloPlot).toBe(false);
    expect(st().inspectorOpen).toBe(false);
  });
});

describe("Space", () => {
  it("fits the view, says so once, and leaves the cursor alone", () => {
    useApp.setState({ ranges: { [xKey()]: [2, 4] } });
    expect(press({ key: " ", code: "Space" })).toBe(true);
    expect(st().ranges[xKey()] ?? null).toBeNull();
    expect(st().cursor.on).toBe(false);
    expect(st().toasts.map((x) => x.key)).toEqual(["space-fit"]);
    useApp.setState({ toasts: [] });
    press({ key: " ", code: "Space" });
    expect(st().toasts).toEqual([]);                   // once
  });
  it("fits a view with its own camera (the map, 3D) when that is the active plot", () => {
    let fitted = 0;
    const off = registerFit(tab().plots[tab().active].id, () => { fitted++; });
    press({ key: " ", code: "Space" });
    expect(fitted).toBe(1);
    off();
    press({ key: " ", code: "Space" });
    expect(fitted).toBe(1);
  });
  it("Settings: Space is the cursor again (no word about the change)", () => {
    applyKeymap(SPACE_IS_CURSOR);
    useApp.setState({ ranges: { [xKey()]: [2, 4] } });
    press({ key: " ", code: "Space" });
    expect(st().cursor.on).toBe(true);
    expect(st().ranges[xKey()]).toEqual([2, 4]);
    expect(st().toasts).toEqual([]);
    markFocus(BUTTON, true);                                        // and still presses a button the keyboard reached
    press({ key: " ", code: "Space", target: BUTTON });
    expect(st().cursor.on).toBe(true);
    press({ key: "r", code: "KeyR" });
    applyKeymap(NO_KEYMAP);
    expect(st().ranges[xKey()] ?? null).toBeNull();
  });
  it("on a button the keyboard reached it presses the button: the app does nothing", () => {
    useApp.setState({ ranges: { [xKey()]: [2, 4] } });
    markFocus(BUTTON, true);
    expect(press({ key: " ", code: "Space", target: BUTTON })).toBe(false);
    expect(st().ranges[xKey()]).toEqual([2, 4]);
    expect(st().cursor.on).toBe(false);
  });
  it("on a button a click left the focus on it is the plots' key, not a second press (RV11)", () => {
    useApp.setState({ ranges: { [xKey()]: [2, 4] } });
    markFocus(BUTTON, false);
    expect(press({ key: " ", code: "Space", target: BUTTON })).toBe(true);
    expect(st().ranges[xKey()] ?? null).toBeNull();
  });
});

describe("no shortcut through a dialog, a menu or a popover", () => {
  it("letters, Space and the file chords do nothing; the browser's own chord is still held back", () => {
    for (const key of ["c", "d", "m", "l", "i", "p", "r", " ", "1", "2", "PageDown", "Home", "?"]) press({ key, code: "", target: IN_DIALOG });
    expect(st().cursor.on).toBe(false);
    expect(st().soloPlot).toBe(false);
    expect(st().inspectorOpen).toBe(false);
    expect(st().playing).toBeFalsy();
    expect(st().helpOpen).toBe(false);
    expect(tab().active).toBe(0);
    expect(press({ key: "o", code: "KeyO", ctrlKey: true, target: IN_DIALOG })).toBe(true);
    expect(st().browserOpen).toBeFalsy();
    expect(press({ key: "k", code: "KeyK", ctrlKey: true, target: IN_DIALOG })).toBe(true);
    expect(st().paletteOpen).toBe(false);
  });
  it("the command palette is a launcher: Ctrl+O acts from it, and it gives way", () => {
    useApp.setState({ paletteOpen: true });
    press({ key: "o", code: "KeyO", ctrlKey: true, target: IN_DIALOG });
    expect(st().browserOpen).toBe(true);
    expect(st().paletteOpen).toBe(false);
    useApp.setState({ browserOpen: false });
  });
});

describe("the time axis and the plots from the keyboard", () => {
  it("+ / - zoom about the middle, or about the cursor when it is in view", () => {
    press({ key: "+", code: "Equal", shiftKey: true });
    expect(st().ranges[xKey()]).toEqual([1, 9]);                  // the whole recording is 0 - 10
    press({ key: "-", code: "Minus" });
    expect(st().ranges[xKey()]![0]).toBeCloseTo(0);
    expect(st().ranges[xKey()]![1]).toBeCloseTo(10);
    useApp.setState({ ranges: {}, cursor: { on: true, dual: false, t1: 2, t2: null } });
    press({ key: "=", code: "Equal" });
    expect(st().ranges[xKey()]![0]).toBeCloseTo(0.4);
    expect(st().ranges[xKey()]![1]).toBeCloseTo(8.4);
  });
  it("Ctrl+arrows move the window a quarter; Backspace goes back", () => {
    useApp.setState({ ranges: { [xKey()]: [2, 6] } });
    press({ key: "ArrowRight", code: "ArrowRight", ctrlKey: true });
    expect(st().ranges[xKey()]).toEqual([3, 7]);
    press({ key: "ArrowLeft", code: "ArrowLeft", ctrlKey: true });
    expect(st().ranges[xKey()]).toEqual([2, 6]);
    press({ key: "Backspace", code: "Backspace" });
    expect(st().ranges[xKey()]).toEqual([3, 7]);
  });
  it("PgDn / PgUp the next / previous plot, around the ends; 1-9 by number", () => {
    expect(tab().plots.length).toBe(2);
    press({ key: "PageDown", code: "PageDown" });
    expect(tab().active).toBe(1);
    press({ key: "PageDown", code: "PageDown" });
    expect(tab().active).toBe(0);
    press({ key: "PageUp", code: "PageUp" });
    expect(tab().active).toBe(1);
    press({ key: "1", code: "Digit1" });
    expect(tab().active).toBe(0);
  });
  it("Ctrl+Plus / Minus: the text size up to 200 % and back; Ctrl+0 100 %", () => {
    for (let i = 0; i < 6; i++) press({ key: "+", code: "Equal", ctrlKey: true, shiftKey: true });
    expect(st().uiScale).toBe(2);
    expect(TEXT_SCALES[TEXT_SCALES.length - 1]).toBe(2);
    press({ key: "-", code: "Minus", ctrlKey: true });
    expect(st().uiScale).toBe(1.5);
    press({ key: "0", code: "Digit0", ctrlKey: true });
    expect(st().uiScale).toBe(1);
    expect(st().ranges[xKey()] ?? null).toBeNull();            // never also a zoom of the plot
  });
});

/* The picture of a jump stands in the plots' place (WhyHere.tsx): what cannot be seen is not acted on. */
describe("with the picture of a jump in the plots' place", () => {
  const CHORDS: Ev[] = ["c", "d", "r", "y", "t", "+", "=", "-", "_", "l", "i", "m", "n", "N", "]", "[", "Backspace", "Home", "End", "PageUp", "PageDown", "p", "1", "2", "ArrowLeft", "ArrowRight", "ArrowUp", "ArrowDown", "Delete", " ", "q", "x", "f"]
    .flatMap((key): Ev[] => [{ key }, { key, shiftKey: true }]).concat([{ key: "ArrowLeft", altKey: true }],
      ["ArrowLeft", "ArrowRight", "PageUp", "PageDown", "Tab"].map((key) => ({ key, ctrlKey: true })), ["Left", "Right", "Up", "Down"].map((k) => ({ key: `Arrow${k}`, ctrlKey: true, shiftKey: true })));
  const all = () => JSON.stringify(st(), (_k, v) => (typeof v === "function" ? undefined : v));
  beforeEach(() => {
    actions.addTab();
    actions.addSignal("a/Speed");
    useApp.setState({ selected: { plotId: tab().plots[0].id, sig: "a/Speed" }, cursor: { on: true, dual: true, t1: 3, t2: 4 } as ReturnType<typeof st>["cursor"], ranges: { [xKey()]: [2, 4] }, playing: false, why: null });
  });
  it("none of the plots' keys does anything, and the browser keeps them (Space and Page Down scroll it)", () => {
    useApp.setState({ why: { about: "a/Speed", a: 1, b: 2 } });
    const was = all();
    for (const e of CHORDS) {
      const held = press(e);
      expect(all(), JSON.stringify(e)).toBe(was);
      if (!e.ctrlKey) expect(held, JSON.stringify(e)).toBe(false);
    }
  });
  it("each of them is one of the plots': without the picture most do something", () => {
    let acted = 0;
    for (const e of CHORDS) { const was = all(); press(e); if (all() !== was) acted++; useApp.setState({ playing: false }); }
    expect(acted).toBeGreaterThan(25);
  });
  it("Undo, the files and Ctrl+K are as everywhere", () => {
    useApp.setState({ why: { about: "a/Speed", a: 1, b: 2 } });
    const past = st().past.length;
    press({ key: "z", code: "KeyZ", ctrlKey: true });
    expect(st().past.length).toBe(past - 1);
    press({ key: "k", ctrlKey: true });
    expect(st().paletteOpen).toBe(true);
    useApp.setState({ paletteOpen: false });
    press({ key: "o", ctrlKey: true });
    expect(st().browserOpen).toBe(true);
    useApp.setState({ browserOpen: false });
  });
  it("Ctrl+B under the width where the panel folds brings it, and never closes one that is not seen", () => {
    const wide = window.matchMedia;
    try {
      for (const [narrow, panel, why] of [[true, "data", false], [false, null, true]] as const) {
        window.matchMedia = (() => ({ matches: narrow })) as unknown as typeof window.matchMedia;
        useApp.setState({ panel: "data", why: { about: "a/Speed", a: 1, b: 2 } });
        press({ key: "b", ctrlKey: true });
        expect([st().panel, !!st().why]).toEqual([panel, why]);
      }
    } finally { window.matchMedia = wide; }
  });
});
