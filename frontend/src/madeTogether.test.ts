import { beforeEach, expect, it, vi } from "vitest";
vi.mock("./api", async (real) => ({ ...(await real<object>()), api: { listRuns: vi.fn(async () => [{ id: "now" }]) } }));
import { api } from "./api";
import { putRuns, runsNow, together, whileMaking } from "./madeTogether";
import { useApp } from "./store";

const list = (...ids: string[]) => ids.map((id) => ({ id, signals: [] })) as never;
const ids = () => useApp.getState().runs.map((r) => r.id);
beforeEach(() => { useApp.setState({ runs: list("a") }); vi.mocked(api.listRuns).mockClear(); });

it("signals made together are put in the list once, and are known to one another before that", async () => {
  let changes = 0;
  const stop = useApp.subscribe((s, p) => { if (s.runs !== p.runs) changes++; });
  await together(async () => {
    await together(async () => putRuns(list("a", "1")));
    expect(runsNow().length).toBe(2); expect(ids()).toEqual(["a"]);
    putRuns(list("a", "1", "2"));
  });
  stop();
  expect(ids()).toEqual(["a", "1", "2"]); expect(changes).toBe(1);
});
it("one that fails leaves what the server has, and a file opened meanwhile is not lost", async () => {
  await expect(together(async () => { putRuns(list("a", "1")); throw new Error("no"); })).rejects.toThrow("no");
  expect(ids()).toEqual(["a", "1"]);
  await together(async () => { putRuns(list("a", "1", "2")); useApp.setState({ runs: list("a", "new file") }); });
  expect(api.listRuns).toHaveBeenCalledTimes(1); expect(ids()).toEqual(["now"]);
  putRuns(list("a")); expect(ids()).toEqual(["a"]);
});
it("whoever draws all the time is told when it begins and when it is over, once", async () => {
  const heard: boolean[] = [], stop = whileMaking((on) => heard.push(on));
  await together(() => together(async () => {}));
  await together(async () => { throw new Error("no"); }).catch(() => {});
  stop(); await together(async () => {});
  expect(heard).toEqual([true, false, true, false]);
});
