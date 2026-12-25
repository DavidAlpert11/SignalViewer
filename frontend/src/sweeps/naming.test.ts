import { expect, it } from "vitest";
import { chosenEntry } from "./journal";
import { called, ofTable } from "./naming";
import { fmtValue } from "./scales";

it("a combination is named with the table it is from, wherever several are looked at", () => {
  expect(called({ Kp: 2.61, Ki: 0.32, q: null }, "design_A.csv")).toBe("Kp 2.61, Ki 0.32 (design_A)");
  expect(called(ofTable({ Kp: 2.61 }, "design_B.csv"))).toBe("Kp 2.61 (design_B)");
  expect(called({ Kp: 2.61 })).toBe("Kp 2.61");
  expect(chosenEntry({ set: { Kp: 0.89, Ki: 0.08 }, table: "design_C.csv", why: "quiet" }).args.list).toBe("Kp 0.89, Ki 0.08 (design_C)");
});

it("a value keeps its whole part", () => {
  expect([28583, 1234567, 12345.6, 8.6049, 0.0123456, 25e9].map((v) => fmtValue(v))).toEqual(["28583", "1234567", "12346", "8.605", "0.01235", "2.50e+10"]);
});
