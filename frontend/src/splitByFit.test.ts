// RW-1.14: one rule for what a list of templates shows for the open files (the library, *Include a template*)
import { expect, test } from "vitest";
import type { Template } from "./api";
import { splitByFit } from "./templates";

const tpl = (id: string, group?: string) => ({ id, name: id, group }) as unknown as Template;
const list = [tpl("ardupilot-full", "ArduPilot"), tpl("px4-rates", "PX4"), tpl("quicklook", "General"), tpl("my-view", "mine"), tpl("my-grouped", "Team")];
const fits = new Map([["ardupilot-full", 0], ["px4-rates", 0.1], ["quicklook", 1]]);

test("two CSVs: only what fits them and the user's own - the flight views are the rest", () => {
  const { fit, rest } = splitByFit(list, fits, true, new Set(["my-grouped"]));
  expect(fit.map((x) => x.id)).toEqual(["quicklook", "my-view", "my-grouped"]);
  expect(rest.map((x) => x.id)).toEqual(["ardupilot-full", "px4-rates"]);
});

test("no file open: nothing to fit, every template is listed", () => {
  const { fit, rest } = splitByFit(list, new Map(), false, new Set());
  expect(fit).toHaveLength(5);
  expect(rest).toHaveLength(0);
});
