// The settings as a file (owner, 2026-12-26): what was chosen goes out and comes back whole; what is not known is said and left out
import { beforeEach, expect, it, vi } from "vitest";
vi.stubGlobal("fetch", async () => new Response("{}"));                // (what is kept goes to the server a moment later)
import { prefNames, setPref } from "./prefs";
import { applySettings, settingsAsFile, takeSettings } from "./settings";
import { useApp } from "./store";

beforeEach(() => { for (const k of prefNames()) setPref(k, null); });

it("out and in again, with the keys and the map's choices; Undo gives back what was", () => {
  applySettings();
  useApp.setState({ theme: "light" });
  useApp.setState({ theme: "dark", lineWidth: 3, keymap: { set: "left", keys: { cursor: "J" } } });
  setPref("sv3.map.units", "imperial"); setPref("sv3.panelW", 300); setPref("updatesFolder", "/x");
  const file = settingsAsFile();
  expect(file).toMatchObject({ theme: "dark", lineWidth: 3, keymap: { set: "left", keys: { cursor: "J" } }, "sv3.map.units": "imperial" });
  expect(Object.keys(file)).not.toContain("sv3.panelW");                       // a panel's width, the updates: of this computer
  expect(Object.keys(file)).not.toContain("updatesFolder");
  useApp.setState({ theme: "light", lineWidth: 2, keymap: { set: "own", keys: {} } }); setPref("sv3.map.units", null);
  const got = takeSettings(JSON.stringify(file));
  expect(got.left).toEqual([]);
  expect([useApp.getState().theme, useApp.getState().lineWidth, useApp.getState().keymap.set, useApp.getState().mapPrefs.units]).toEqual(["dark", 3, "left", "imperial"]);
  got.back();
  expect([useApp.getState().theme, useApp.getState().lineWidth, useApp.getState().keymap.set, useApp.getState().mapPrefs.units]).toEqual(["light", 2, "own", "metric"]);
});
it("what is not known, or is not a value of it, is left out and named; another file is refused", () => {
  const got = takeSettings(JSON.stringify({ theme: "pink", lineWidth: 4, updatesMode: "online", keymap: { set: "own", keys: { cursor: "Esc" } } }));
  expect([got.taken, got.left]).toEqual([1, ["theme", "updatesMode", "keymap"]]);
  for (const bad of ["", "[1]", "3", "{}", '{"structures": []}', "null"]) expect(() => takeSettings(bad), bad).toThrow();
});
it("1.62's Space for the cursor is taken as a key", () => {
  takeSettings(JSON.stringify({ spaceDoes: "cursor" }));
  expect(useApp.getState().keymap.keys).toEqual({ cursor: "Space", fitView: "" });
});
