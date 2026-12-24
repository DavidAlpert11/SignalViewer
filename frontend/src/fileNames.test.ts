import { expect, it } from "vitest";
import { freeName } from "./fileNames";

it("a new file never takes the name of one that is there", () => {
  const ext = ".svstudy.json";
  expect(freeName("Program.svstudy.json", ["other.csv"], ext)).toBe("Program.svstudy.json");
  expect(freeName("Program.svstudy.json", ["program.svstudy.json"], ext)).toBe("Program 2.svstudy.json");
  expect(freeName("Program 2.svstudy.json", ["Program.svstudy.json", "Program 2.svstudy.json", "Program 3.svstudy.json"], ext)).toBe("Program 4.svstudy.json");
  expect(freeName("a.b.csv", ["a.b.csv"])).toBe("a.b 2.csv");
  expect(freeName("run", ["run"])).toBe("run 2");
});
