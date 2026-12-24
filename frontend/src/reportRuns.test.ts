import { beforeEach, describe, expect, it } from "vitest";
import { reportRuns, writtenDoc } from "./reportDoc";
import { useApp, type Workspace } from "./store";
import type { RunInfo } from "./api";

const run = (id: string, name = id, path = `/d/${name}`) => ({ id, name, path, format: "csv" }) as unknown as RunInfo;
const ws = (about?: { path: string; name: string }[], text = "# R") => ({ report: { doc: { v: 1, text, about } } }) as unknown as Workspace;
const ids = (rs: RunInfo[]) => rs.map((r) => r.id);

describe("WA-4: a report stays about the recordings it was written about", () => {
  const [a, b, c] = [run("1", "a.csv"), run("2", "b.csv"), run("3", "c.csv")];
  beforeEach(() => useApp.setState({ runs: [a, b] }));

  it("a recording opened later is not in it, and is said", () => {
    const w = ws(writtenDoc({ report: null } as unknown as Workspace, "# R").about);
    const r = reportRuns(w, [a, b, c]);
    expect([ids(r.runs), ids(r.others), r.missing]).toEqual([["1", "2"], ["3"], []]);
  });
  it("the text changed later keeps its recordings; a report emptied begins again", () => {
    const w = ws([{ path: "/d/a.csv", name: "a.csv" }]);
    expect(writtenDoc(w, "# R, more").about).toEqual([{ path: "/d/a.csv", name: "a.csv" }]);
    expect(writtenDoc(ws([{ path: "/d/a.csv", name: "a.csv" }], ""), "# New").about?.map((x) => x.name)).toEqual(["a.csv", "b.csv"]);
  });
  it("found by its name on another computer; one that is closed is said", () => {
    const r = reportRuns(ws([{ path: "C:\\x\\a.csv", name: "a.csv" }, { path: "C:\\x\\z.csv", name: "z.csv" }]), [a, b]);
    expect([ids(r.runs), ids(r.others), r.missing]).toEqual([["1"], ["2"], ["z.csv"]]);
  });
  it("a report from before, or none of its recordings open: every open one", () => {
    expect(ids(reportRuns(ws(undefined), [a, b, c]).runs)).toEqual(["1", "2", "3"]);
    expect(reportRuns(ws([{ path: "/d/q", name: "q" }]), [a, b])).toEqual({ runs: [a, b], others: [], missing: [] });
  });
});
