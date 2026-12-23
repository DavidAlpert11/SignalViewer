import { describe, expect, it } from "vitest";
import CSV from "../../../examples/run_envelope/columns.csv?raw";
import STUDY from "../../../examples/run_envelope/bin_xml.svstudy.json?raw";
import { columnsText } from "./columnsFile";
import { newSetupStudy, setEnvelope, setLink, setMonteCarlo, setPlanRole, type PlanRole } from "./setup";
import type { Study } from "./studyTypes";

const put = (s: Study, name: string, role: PlanRole, text = "") => { s = setPlanRole(s, name, role); return text ? setEnvelope(s, name, text) : s; };

describe("the columns as a file", () => {
  // the server reads this very file back as the study's columns and goal (backend test_setup_file.py)
  it("of the example study is the example's columns.csv: values, files, the goal and its weights", () => {
    const study = JSON.parse(STUDY) as Study;
    expect(columnsText(study)).toBe(CSV.replace(/^\uFEFF/, "").replace(/\r/g, ""));
  });
  it("has the links, a condition and Monte Carlo on lines of their own, and no goal when there is none", () => {
    let s = put(put(put(newSetupStudy("x"), "a", "param", "1, 2, 3"), "b", "param", "4, 5, 6"), "wind", "hold", "0, 5");
    s = setMonteCarlo(setLink(s, ["a", "b"], "A"), { on: true, count: 4 });
    s.search = { ...s.search!, constraints: ["a + b < 8"] };
    const lines = columnsText(s).split("\n");
    expect(lines.slice(0, 5)).toEqual(["name,role,values,file,link", 'a,parameter,"1, 2, 3",,A', 'b,parameter,"4, 5, 6",,A', 'wind,scenario,"0, 5",,', ",condition,a + b < 8,,"]);
    expect(lines[5]).toMatch(/^seed,monte_carlo,/);
  });
});
