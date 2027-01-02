import { beforeEach, expect, test, vi } from "vitest";

/* A link was stopped, and the status asked for just before it is answered after: the page said "recording" for good (seen as
   *Disconnect never ends* in a whole check of 2027-01-02). The order is forced: each answer is given by hand. */
type Answer = { running: boolean; path: string; written: number };
const on: Answer = { running: true, path: "/r/a.tlog", written: 0 }, off: Answer = { ...on, running: false };
const asked: Record<string, ((a: Answer | Error) => void)[]> = {};
const ask = (what: string) => () => new Promise<Answer>((ok, no) => { (asked[what] ??= []).push((a) => (a instanceof Error ? no(a) : ok(a))); });
vi.mock("./api", () => ({ api: { mavlinkStart: ask("start"), mavlinkStop: ask("stop"), mavlinkStatus: ask("status"), linkStart: ask("start"), linkStop: ask("stop"), linkStatus: ask("status") } }));
vi.mock("./files", () => ({ openPaths: vi.fn(async () => {}) }));
vi.mock("./live", () => ({ startLive: vi.fn(async () => {}) }));
vi.mock("./quality", () => ({ checkRecording: vi.fn() }));
const state: Record<string, unknown> = { lang: "en", runs: [], toast: vi.fn() };
vi.mock("./store", () => ({ useApp: { getState: () => state, setState: (x: object) => Object.assign(state, x) } }));

const give = async (what: string, a: Answer | Error) => { asked[what].shift()!(a); await vi.advanceTimersByTimeAsync(0); };

beforeEach(() => { vi.useFakeTimers(); vi.stubGlobal("window", globalThis); for (const k of Object.keys(asked)) asked[k] = []; });

for (const kind of ["mavlink", "rawlink"] as const) {
  const running = () => (state[kind] as Answer).running;
  const begin = async () => {
    const m = kind === "mavlink" ? await import("./mavlink") : await import("./link");
    const [start, stop] = "mavlinkConnect" in m ? [m.mavlinkConnect, m.mavlinkDisconnect] : [m.linkListen, m.linkStop];
    void start("udp:127.0.0.1:1", {});
    await give("start", on);
    await vi.advanceTimersByTimeAsync(1000);
    expect(asked.status.length).toBe(1);                      // the status is asked, and not answered yet
    void stop();
    return m;
  };

  test(`${kind}: a status answered after the stop does not bring the link back`, async () => {
    await begin();
    await give("stop", off);
    expect(running()).toBe(false);
    await give("status", on);
    expect(running()).toBe(false);
    await vi.advanceTimersByTimeAsync(5000);
    expect(asked.status.length).toBe(0);                      // and nothing goes on asking
  });

  test(`${kind}: a stop that failed, or that the link outlived, goes on being watched until it ends`, async () => {
    for (const a of [new Error("the server is busy"), on]) {
      await begin();
      await give("stop", a);
      await give("status", on);
      expect(running()).toBe(true);
      await vi.advanceTimersByTimeAsync(1000);
      await give("status", off);
      expect(running()).toBe(false);
      await vi.advanceTimersByTimeAsync(3000);
      expect(asked.status.length).toBe(0);
    }
  });
}
