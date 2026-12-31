import { afterEach, describe, expect, it, vi } from "vitest";
import { askNow, holdBack, whenAsked } from "./held";
import { openView } from "./smartStart";
import { useApp } from "./store";

afterEach(() => { askNow(); useApp.setState({ panel: null }); });

describe("a file held on the empty plot", () => {
  it("is the default: no saved choice opens on the empty plot", () => expect(openView()).toBe("empty"));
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
  it("is asked about by opening Checks or a report, and is not held where Checks is open already", () => {
    for (const panel of ["log", "report"] as const) {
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
