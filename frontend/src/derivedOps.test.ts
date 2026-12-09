// the "Made X" toast: its Undo deletes the made signal and its plot line (a made signal lives on the server)
import { beforeEach, expect, test, vi } from "vitest";
import { useApp } from "./store";
import { reset, run, sig } from "./test/fixtures";

vi.mock("./api", () => ({ api: {
  deleteDerived: vi.fn(async () => ({})), restoreDerived: vi.fn(async () => ({})),
  listRuns: vi.fn(async () => []),
} }));
vi.mock("./components/Overlays", () => ({ confirmAsk: vi.fn(async () => true), prompt: vi.fn(async () => null) }));
import { api } from "./api";
import { announceMade } from "./derivedOps";

beforeEach(() => reset([run("a", ["Speed"]),
  { ...run("derived", []), format: "derived", signals: [sig("derived", "d(Speed)", { op: "derivative", sources: ["a/Speed"] } as never)] }]));

test("Undo on the made-signal toast deletes it from the server and from the plot", async () => {
  useApp.getState().commit((ws) => {
    ws.tabs[0].plots[0].signals = [{ sig: "derived/d(Speed)", color: "#000000", width: 1, scale: 1, offset: 0 }];
    return ws;
  });
  announceMade(["derived/d(Speed)"]);
  const t = useApp.getState().toasts.find((x) => x.action);
  expect(t?.text).toContain("d(Speed)");
  t!.action!.run();
  await vi.waitFor(() => expect(api.deleteDerived).toHaveBeenCalledWith("d(Speed)"));
  await vi.waitFor(() => expect(useApp.getState().ws.tabs[0].plots[0].signals).toHaveLength(0));
});
