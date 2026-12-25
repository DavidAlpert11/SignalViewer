// What a person set in the window kept as a file: the places written into a site file are that file's from then on; and the two
// switches that had no "off": a plot left out of its tab in a report, the marks of the health check
import { expect, test } from "vitest";
import { actions, useApp, type Place } from "./store";
import { currentState } from "./files";
import { defaultDocText } from "./reportDoc";
import { reset, run } from "./test/fixtures";

test("the places that became a site file's are replaced by its own, one Undo; the others and a map's compared place stay", () => {
  reset([run("a", ["lat"])]);
  const pl = (id: string, name: string, more = {}): Place => ({ id, name, kind: "point", lat: 1, lon: 2, ...more });
  useApp.getState().commit((ws) => { ws.places = [pl("pl1", "Tower", { note: "mine", hidden: true }), pl("pl2", "Home")]; ws.tabs[0].plots[0].relPlace = "pl1"; return ws; });
  actions.placesOfFile(["pl1"], [pl("site-x-m0", "Tower"), pl("site-x-m1", "Not on this map")]);
  const ws = useApp.getState().ws;
  expect(ws.places!.map((p) => p.id)).toEqual(["pl2", "site-x-m0"]);
  expect(ws.places![1]).toMatchObject({ note: "mine", hidden: true });
  expect(ws.tabs[0].plots[0].relPlace).toBe("site-x-m0");
  useApp.getState().undo();
  expect(useApp.getState().ws.places!.map((p) => p.id)).toEqual(["pl1", "pl2"]);
});

test("a tab whose one plot is left out of the report is not in the report made for it", () => {
  reset([run("a", ["vib"])]);
  const id = useApp.getState().ws.tabs[0].plots[0].id;
  actions.updatePlot(id, { signals: [{ sig: "a/vib", color: "#000000", width: 1, scale: 1, offset: 0 }] });
  const whole = defaultDocText(useApp.getState().ws, "en");
  actions.updatePlot(id, { excludeFromReport: true });
  expect(defaultDocText(useApp.getState().ws, "en").length).toBeLessThan(whole.length);
});

test("the marks of the health check: off is saved with the session, on is not written", () => {
  reset([run("a", ["vib"])]);
  expect(currentState().ui).not.toHaveProperty("findingMarksOn");
  useApp.setState({ findingMarksOn: false });
  expect(currentState().ui).toMatchObject({ findingMarksOn: false });
  useApp.setState({ findingMarksOn: true });
});
