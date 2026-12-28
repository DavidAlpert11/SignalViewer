// DRV-1 (6): what he had to ask for - "degrees to radians, multiply by something, the magnitude of several" - in the menu itself
import { beforeEach, expect, test, vi } from "vitest";
import { api } from "./api";
import { createSignalItem } from "./createSignalMenu";
import { fitRows } from "./menuRows";
import { quickOpItems, loadVectorOps } from "./quickOps";
import { useApp, type MenuItem } from "./store";
import { reset, run } from "./test/fixtures";

const ask = vi.hoisted(() => ({ v: "2" as string | null }));
vi.mock("./components/Overlays", () => ({ confirmAsk: vi.fn(), prompt: vi.fn(async () => ask.v) }));
const labels = (id: string | string[]) => createSignalItem(id).items!.map((x) => x.label);
const press = (id: string, label: string) => createSignalItem(id).items!.find((x) => x.label === label)!.run();
beforeEach(() => {
  reset([run("a", ["Roll [deg]", "Yaw [rad]", "p [rad/s]", "Speed [m/s]"], { tag: "A", name: "a.csv" }), run("b", ["Roll [deg]"], { tag: "B", name: "b.csv" })]);
  useApp.setState({ lang: "en", toasts: [] });
  vi.spyOn(api, "createDerived").mockReset().mockImplementation((async () => ({ id: "derived/n", runs: useApp.getState().runs })) as never);
  vi.spyOn(api, "operationStep").mockReset().mockImplementation((async (op: string, _p: object, name: string) => ({ op: "expr", params: { expr: `${op.slice(2)}(v0)`, text: `${op.slice(2)}({${name}})` }, step: null })) as never);
});

test("the conversion that fits the angle, beside the derivative; none for a speed or for angles in two units", () => {
  expect(labels("a/Roll [deg]").slice(0, 4)).toEqual(["Derivative (d/dt)", "Integral (∫ dt)", "Degrees → radians", "× a number…"]);
  expect(labels("a/Yaw [rad]")).toContain("Radians → degrees");
  expect(labels("a/p [rad/s]")).toContain("Radians → degrees");
  expect(labels("a/Speed [m/s]").filter((x) => /adians/.test(x))).toEqual([]);
  expect(labels(["a/Roll [deg]", "a/Yaw [rad]"]).filter((x) => /adians/.test(x))).toEqual([]);
});

test("a new signal, its name one to read; the file in it only when another has such a signal", async () => {
  press("a/Yaw [rad]", "Radians → degrees");
  await vi.waitFor(() => expect(api.createDerived).toHaveBeenCalledWith("expr", ["a/Yaw [rad]"], { expr: "deg(v0)", text: "deg({Yaw [rad]})" }, "deg(Yaw)", "auto"));
  press("a/Roll [deg]", "Degrees → radians");
  await vi.waitFor(() => expect(api.createDerived).toHaveBeenLastCalledWith("expr", ["a/Roll [deg]"], expect.anything(), "rad(Roll (a.csv))", "auto"));
});

test("× a number: asked; a word is refused with what to write; cancelled, nothing", async () => {
  ask.v = "0,5";
  press("a/Speed [m/s]", "× a number…");
  await vi.waitFor(() => expect(api.createDerived).toHaveBeenCalledWith("affine", ["a/Speed [m/s]"], { gain: 0.5 }));
  ask.v = "two";
  press("a/Speed [m/s]", "× a number…");
  await vi.waitFor(() => expect(useApp.getState().toasts.at(-1)?.text).toContain("\"two\" is not a number"));
  ask.v = null;
  press("a/Speed [m/s]", "× a number…");
  await new Promise((r) => setTimeout(r, 5));
  expect(api.createDerived).toHaveBeenCalledTimes(1);
});

test("the magnitude of three stays in the menu when the rest goes to More with these", async () => {
  await loadVectorOps();
  const ids = ["a/Roll [deg]", "a/Yaw [rad]", "a/Speed [m/s]"], top = quickOpItems(ids, undefined, 4).map((x) => x.label);
  expect(top).toContain("Magnitude ‖·‖ of the 3");
  expect(quickOpItems(ids, undefined, 4).filter((x) => !x.sep && !x.heading)).toHaveLength(4);
  const it = (label: string, main = false): MenuItem => ({ label, run: () => {}, ...(main ? { main } : {}) });
  expect(fitRows([it("a"), it("b"), it("c"), it("d", true), it("e")], 3, it("more")).map((x) => x.label)).toEqual(["a", "d", "more"]);
});
