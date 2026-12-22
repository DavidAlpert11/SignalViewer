import { describe, expect, it } from "vitest";
import { ColumnsFileError, columnsText, readColumns, withColumns } from "./columnsFile";
import { mcOf, newSetupStudy, planColumns, setMonteCarlo, setRun } from "./setup";
import type { Study } from "./studyTypes";

const TEXT = `name,role,values,file,link
azimuth,parameter,0:10:180,,
distance,parameter,500:250:3000,../model/config.xml,
a,parameter,"1, 2, 3",,A
b,parameter,"4, 5, 6",,A
wind,scenario,"0, 5",,
temp,assumption,"20, 40",,
mode,option,"fast, slow",,
miss_m,output,,,
note,ignore,,,
,condition,azimuth + wind < 170,,
`;
const load = (s: Study, text: string) => withColumns(s, readColumns(text));
const start = () => setRun(newSetupStudy("x"), { where: "pc", command: "p.exe {{param_pairs}}" });

describe("the columns' file", () => {
  it("gives every column its role, values, file and link, and nothing else", () => {
    const was = load(start(), "name,role,values\nold,parameter,1:3\ngone,output,\n");
    const s = load(structuredClone(was), TEXT);
    expect(planColumns(s).map((c) => [c.name, c.role, c.text])).toEqual([["azimuth", "param", "0:10:180"], ["distance", "param", "500:250:3000"],
      ["a", "param", "1, 2, 3"], ["b", "param", "4, 5, 6"], ["mode", "option", "fast, slow"], ["wind", "hold", "0, 5"], ["temp", "assume", "20, 40"],
      ["miss_m", "output", ""], ["note", "ignore", ""]]);
    expect(s.launcher?.sources).toEqual({ distance: "../model/config.xml" });
    expect(s.search?.constraints).toEqual(["azimuth + wind < 170"]);
    expect(s.search?.params?.a?.link).toBe("A");
    expect(s.launcher?.submit).toEqual(["p.exe", "{{param_pairs}}"]);
  });
  it("is written and read back the same - design choices and Monte Carlo too", () => {
    const s = setMonteCarlo(load(start(), TEXT), { on: true, count: 4 });
    const back = load(start(), columnsText(s));
    expect(columnsText(back)).toBe(columnsText(s));
    expect(back.options).toEqual(s.options);
    expect(mcOf(back)?.count).toBe(4);
  });
  it("reads Excel's semicolons, a BOM and other columns in any order", () => {
    const s = load(start(), '\uFEFFRole;Name;Unit;Values\r\nparam;x;m;"1, 2"\r\nhold;w;;0:5:10\r\n;;;\r\n');
    expect(planColumns(s).map((c) => [c.name, c.role, c.count])).toEqual([["x", "param", 2], ["w", "hold", 3]]);
  });
  it("says the line that is wrong", () => {
    const err = (text: string) => { try { readColumns(text); return null; } catch (e) { return e instanceof ColumnsFileError ? [e.kind, e.line, e.word] : e; } };
    expect(err("a,b\n1,2\n")).toEqual(["header", 1, "a, b"]);
    expect(err("name,role\nx,parameter\ny,speed\n")).toEqual(["role", 3, "speed"]);
    expect(err("name,role\nx,output\nx,output\n")).toEqual(["twice", 3, "x"]);
    expect(err("name,role\n")).toEqual(["empty", 1, ""]);
    expect(err("name,role,values\nx,output,\n,choices,{oops\n")).toEqual(["extra", 3, "choices"]);
  });
});
