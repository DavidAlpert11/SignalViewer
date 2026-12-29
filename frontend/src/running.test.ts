import { expect, test } from "vitest";
import { translate, type TFn } from "./i18n";
import { endedSince, ranWith, type Job, type Running } from "./running";
import { commandSaid } from "./sweeps/jobWords";

const job = (id: string, x: Partial<Job> = {}): Job => ({ id, study: `/s/${id}.svstudy.json`, ...x });
const list = (running: Job[], ended: Job[]): Running => ({ running, ended, computer: { cores: 4, set: false, of: 4, tell: true, command: "" }, used: 0 });

test("the first look tells what ended with no page open; later ones what was seen to end, once", () => {
  const first = list([job("a")], [job("b", { unseen: true }), job("c")]);
  expect(endedSince(null, first).map((x) => x.id)).toEqual(["b"]);
  const next = list([], [job("a", { how: "converged" }), job("b", { unseen: true }), job("c")]);
  expect(endedSince(first, next).map((x) => x.id)).toEqual(["a"]);
  expect(endedSince(next, next)).toEqual([]);
});

test("what went wrong with the command at the end", () => {
  const t: TFn = (k, v) => translate("en", k, v);
  expect(commandSaid(t, { late: 60 })).toContain("60 seconds");
  expect(commandSaid(t, { code: 3, text: "no such mail" })).toBe("The command at its end failed (exit code 3). \u2068no such mail\u2069");
  expect(commandSaid(t, { text: "" })).toBe("The command at its end could not be started.");
});

test("what ran is found by every word, in its name or its folder", () => {
  const ran = [{ id: "1", study: "/work/wing/aim.svstudy.json", name: "Aim", ended_at: 2 }, { id: "2", study: "/work/tail/drag.svstudy.json", name: "drag", ended_at: 1 }];
  expect(ranWith(ran, "").length).toBe(2);
  expect(ranWith(ran, " WING aim").map((x) => x.id)).toEqual(["1"]);
  expect(ranWith(ran, "wing drag")).toEqual([]);
});
