import { beforeEach, describe, expect, it } from "vitest";
import { hintOnce, resetHints, watchHints } from "./hints";
import { getPrefValue, setPref } from "./prefs";
import { useApp } from "./store";

/* DS1 (d): a tip once, "No more tips" stops them all, Settings brings them back */
const hints = () => useApp.getState().toasts.filter((x) => x.cls === "hint-toast");

beforeEach(() => { setPref("hintsSeen", null); setPref("hintsOff", null); useApp.setState({ toasts: [], multi: [], area: "recordings" }); });

describe("DS1: tips shown once", () => {
  it("once per tip, remembered in the prefs", () => {
    expect(hintOnce("span", "hintSpan")).toBe(true);
    expect(hints()).toHaveLength(1);
    expect(hints()[0].text).toContain("right-click between them");
    expect(hintOnce("span", "hintSpan")).toBe(false);
    expect(getPrefValue("hintsSeen")).toEqual(["span"]);
    expect(hintOnce("made", "hintMade")).toBe(true);
    // UAT: one tip at a time - the newer one takes the older one's place
    expect(hints()).toHaveLength(1);
    expect(hints()[0].key).toBe("hint-made");
  });
  it("No more tips stops every tip; Show the tips again brings them back", () => {
    hintOnce("span", "hintSpan");
    hints()[0].action2!.run();                     // "No more tips"
    expect(hintOnce("made", "hintMade")).toBe(false);
    resetHints();
    expect(hintOnce("span", "hintSpan")).toBe(true);
  });
  it("the first two chips selected show the selection's tip, with Show me", () => {
    const off = watchHints();
    useApp.setState({ multi: [{ plotId: "p", sig: "a/x" }] });
    expect(hints()).toHaveLength(0);
    useApp.setState({ multi: [{ plotId: "p", sig: "a/x" }, { plotId: "p", sig: "a/y" }] });
    expect(hints()).toHaveLength(1);
    expect(hints()[0].action?.label).toBe("Show me");
    useApp.setState({ multi: [] }); useApp.setState({ multi: [{ plotId: "p", sig: "a/x" }, { plotId: "p", sig: "a/y" }] });
    expect(hints()).toHaveLength(1);              // once
    off();
  });
});
