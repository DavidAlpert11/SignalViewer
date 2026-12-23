import { describe, expect, it } from "vitest";
import { detailText } from "./api";
import { jsonWhere } from "./sweeps/fileMenu";

describe("messages of files that cannot be read (RB-1)", () => {
  it("a 422 answer's list of problems is a sentence, not [object Object]", () => {
    expect(detailText([{ loc: ["body", "state", "ws"], msg: "Field required" }, { loc: ["body", "path"], msg: "Input should be a valid string" }]))
      .toBe("state.ws: Field required; path: Input should be a valid string");
    expect(detailText("File not found.")).toBe("File not found.");
    expect(detailText(undefined)).toBeUndefined();
  });
  it("a cut-off JSON file says the line and the column", () => {
    const text = '{\n "kind": "signalviewer-sweep",\n "name": "abc';
    let err: unknown;
    try { JSON.parse(text); } catch (e) { err = e; }
    expect(jsonWhere(text, err)).toMatch(/^line 3, column \d+$/);
    expect(jsonWhere(text, new Error("Unexpected token at position 3"))).toBe("line 2, column 2");
    expect(jsonWhere("", new Error("Unexpected end of JSON input"))).toBe("the file is empty");
  });
});
