import { expect, test } from "vitest";
import { translate, type TFn } from "../i18n";
import { missingWord, playWord } from "./runBar";

const t: TFn = (key, vars) => translate("en", key, vars);
const at = { idle: false, until: false, left: false, runs: 24, k: 2 };

test("the button says what the press will run", () => {
  expect(playWord(t, at, "en")).toBe("Run 24 runs");
  expect(playWord(t, { ...at, runs: 1 }, "en")).toBe("Run 1 run");
  expect(playWord(t, { ...at, runs: 1200 }, "en")).toBe("Run 1,200 runs");
  expect(playWord(t, { ...at, runs: null }, "en")).toBe("Run round 2");
  expect(playWord(t, { ...at, left: true, runs: 3 }, "en")).toBe("Go on with the missing 3");
  expect(playWord(t, { ...at, until: true }, "en")).toBe("Run until it converges");
  expect(playWord(t, { ...at, idle: true }, "en")).toBe("Run");
  expect(playWord(t, { ...at, until: true, rounds: 5 }, "en")).toBe("Run 5 rounds");
  expect(playWord(t, { ...at, until: true, inAll: 2000 }, "en")).toBe("Run 2,000 runs in all");
});

test("one thing missing is said: what Columns lacks, then the command", () => {
  expect(missingWord(t, [], [])).toBe("");
  expect(missingWord(t, ["command"], [])).toBe("Missing: the command");
  expect(missingWord(t, ["values", "command"], ["kp", "ki"])).toBe("Missing: values for kp, ki");
  expect(missingWord(t, ["params", "command"], [])).toBe("Missing: a column to choose, with its values");
  expect(missingWord(t, ["params"], [])).toBe("Missing: a column to choose, with its values");
});
