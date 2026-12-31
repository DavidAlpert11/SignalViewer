import { afterEach, describe, expect, it, vi } from "vitest";
import { askNow, holdBack, whenAsked } from "./held";
import { openView } from "./smartStart";
import { useApp } from "./store";

afterEach(() => { askNow(); useApp.setState({ panel: null }); });

describe("a file held on the empty plot", () => {
  it("is the default: no saved choice opens on the empty plot", () => expect(openView()).toBe("empty"));
  it("is not asked about by plotting a signal, or by the other panels", () => {
    holdBack(["a"]);
    useApp.getState().commit((w) => { w.tabs[0].plots[0].signals = [{ sig: "a/x", color: "#888", width: 1, scale: 1, offset: 0 }]; return w; });
    useApp.setState({ panel: "data" });
    useApp.setState({ panel: "analysis" });
    expect(useApp.getState().held).toEqual(["a"]);
  });
  it("does its heavy work only once asked about", () => {
    const work = vi.fn(), other = vi.fn();
    holdBack(["a"]);
    whenAsked("a", work);
    whenAsked("b", other);                 // (not held: at once)
    expect(work).not.toHaveBeenCalled();
    expect(other).toHaveBeenCalledOnce();
    askNow();
    askNow();
    expect(work).toHaveBeenCalledOnce();
    expect(useApp.getState().held).toEqual([]);
  });
  it("is asked about by opening Checks, Compare, Investigate or the report, and is not held where one is open", () => {
    for (const panel of ["log", "compare", "investigate", "report"] as const) {
      holdBack(["a"]);
      useApp.setState({ panel });
      expect(useApp.getState().held).toEqual([]);
      useApp.setState({ panel: null });
    }
    useApp.setState({ panel: "log" });
    holdBack(["c"]);
    expect(useApp.getState().held).toEqual([]);
  });
});
