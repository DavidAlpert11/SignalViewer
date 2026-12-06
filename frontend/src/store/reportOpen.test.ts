// TR7: the report is opened and closed in one way - closing it goes back to the area it was opened from
import { beforeEach, describe, expect, test } from "vitest";
import { actions, useApp } from "../store";

const shown = () => { const s = useApp.getState(); return s.area === "recordings" && s.panel === "report"; };

describe("openReport / closeReport", () => {
  beforeEach(() => useApp.setState({ area: "recordings", panel: "data", reportFrom: null, startOpen: false }));

  test("from Sweeps: the report shows, closing it goes back to Sweeps", () => {
    useApp.setState({ area: "sweeps" });
    actions.openReport();
    expect(shown()).toBe(true);
    expect(useApp.getState().reportFrom).toBe("sweeps");
    actions.closeReport();
    expect(useApp.getState().area).toBe("sweeps");
    expect(useApp.getState().panel).toBeNull();
    expect(useApp.getState().reportFrom).toBeNull();
  });

  test("from Recordings: closing it stays in Recordings with no panel; opening twice keeps the origin", () => {
    useApp.setState({ area: "sweeps", startOpen: true });
    actions.openReport();
    actions.openReport();          // a second way in (a toast, Ctrl+K) while it shows: the origin stays Sweeps
    expect(useApp.getState().reportFrom).toBe("sweeps");
    expect(useApp.getState().startOpen).toBe(false);
    actions.closeReport();
    useApp.setState({ area: "recordings" });
    actions.openReport();
    actions.closeReport();
    expect(useApp.getState().area).toBe("recordings");
    expect(useApp.getState().panel).toBeNull();
  });

  test("nothing of it is a workspace change (no Undo step)", () => {
    const past = useApp.getState().past.length;
    actions.openReport();
    actions.closeReport();
    expect(useApp.getState().past.length).toBe(past);
  });
});
