import { beforeEach, describe, expect, it } from "vitest";
import { useApp, type Workspace } from "./store";
import { reset, run } from "./test/fixtures";
import { translate } from "./i18n";
import { PARTS, addToReport, appendToDoc, conclusionOf, cursorNumbersText, defaultDocText, docText, placePiece, plotRef, prepareDoc, resolveRef, resolveValue, tabRef } from "./reportDoc";

const line = (sig: string) => ({ sig, color: "#3D8BFD", width: 1.5, scale: 1, offset: 0 });
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const R = (x: unknown) => x as any;
function setup(): Workspace {
  reset([run("r1", ["Roll", "RollDes", "Mode"]), run("r2", ["Speed", "Roll"])]);
  useApp.getState().commit((w) => {
    w.tabs[0].name = "Attitude";
    w.tabs[0].plots = [{ id: "p1", title: "Roll", signals: [line("r1/Roll")] }, { id: "p2", title: "", signals: [line("r1/RollDes")] }];
    w.tabs.push({ id: "t2", name: "Nav.Speed", rows: 1, cols: 1, active: 0, plots: [{ id: "p3", title: "Speed", signals: [line("r2/Speed")] }] } as Workspace["tabs"][0]);
    w.conditions = [{ id: "c1", name: "Auto", color: "#000", visible: true, text: "{Mode} > 0.5" }];
    return w;
  });
  return useApp.getState().ws;
}

describe("RE1: references in the written report", () => {
  beforeEach(() => { setup(); });

  it("[[tab]] and [[tab.plot]] by name or by position; a tab name with a dot is written tab<n>", () => {
    const ws = useApp.getState().ws;
    expect(tabRef(ws, ws.tabs[0])).toBe("Attitude");
    expect(tabRef(ws, ws.tabs[1])).toBe("tab2");                       // "Nav.Speed" would read as tab.plot
    expect(plotRef(ws, ws.tabs[0], 0)).toBe("Attitude.Roll");
    expect(plotRef(ws, ws.tabs[0], 1)).toBe("Attitude.plot2");
    const one = R(resolveRef(ws, "Attitude.Roll", "en"));
    expect(one.kind).toBe("plots"); expect(one.plots.map((p: { title: string }) => p.title)).toEqual(["Roll"]);
    expect(R(resolveRef(ws, "tab1", "en")).plots).toHaveLength(2);
    expect(R(resolveRef(ws, "Nav.Speed", "en")).plots).toHaveLength(1);   // the whole name is a tab first
    expect(R(resolveRef(ws, "tab1.plot2 | 10..60, no table", "en")))
      .toMatchObject({ table: "none", plots: [{ range: [10, 60] }] });
  });

  it("RP5: a whole tab of two columns keeps its grid; one plot of it, or a one-column tab, does not", () => {
    const ws = useApp.getState().ws;
    const two = { ...ws, tabs: [{ ...ws.tabs[0], rows: 1, cols: 2, colSizes: [2, 1] }, ...ws.tabs.slice(1)] };
    expect(R(resolveRef(two, "Attitude", "en")).grid).toEqual({ rows: 1, cols: 2, colSizes: [2, 1], cells: [0, 1] });
    expect(R(resolveRef(two, "Attitude.Roll", "en")).grid).toBeUndefined();
    expect(R(resolveRef(ws, "Nav.Speed", "en")).grid).toBeUndefined();
  });

  it("a tab named like a part: [[requirements]] is still the part, [[Requirements]] is the tab", () => {
    const base = useApp.getState().ws;
    const ws = { ...base, tabs: [{ ...base.tabs[0], name: "Requirements" }, ...base.tabs.slice(1)] };
    expect(R(resolveRef(ws, "requirements", "en"))).toMatchObject({ kind: "part", part: "requirements" });
    expect(R(resolveRef(ws, "Requirements", "en")).kind).toBe("plots");
    expect(R(resolveRef({ ...ws, tabs: [{ ...ws.tabs[0], name: "requirements" }] }, "requirements", "en")).kind).toBe("plots");   // written as the tab is
  });

  it("what cannot be found says so", () => {
    const ws = useApp.getState().ws;
    expect(resolveRef(ws, "Nope", "en")).toMatchObject({ kind: "error" });
    expect(R(resolveRef(ws, "Attitude.Pitch", "en")).error).toContain("Pitch");
    expect(R(resolveRef(ws, "Attitude | weird", "en")).error).toContain("weird");
  });

  it("{{ }} values: names to ids, quoted condition names and variables left alone, a format at the end", () => {
    const ws = useApp.getState().ws;
    const v = resolveValue(ws, ' rms({r1.csv:Roll} - RollDes, when="Auto") :.2f ', [], "en") as Record<string, unknown>;
    expect(v).toMatchObject({ expr: 'rms(v0 - v1, when="Auto")', sources: ["r1/Roll", "r1/RollDes"], fmt: ".2f" });
    const amb = resolveValue(ws, "max(Speed)", [], "en") as Record<string, unknown>;
    expect(amb).toMatchObject({ expr: "max(v0)", sources: ["r2/Speed"], fmt: "" });
    const a = resolveValue(ws, "peak = max({r1.csv:Roll}, 1, 2)", [], "en") as Record<string, unknown>;
    expect(a).toMatchObject({ assign: "peak", expr: "max(v0, 1, 2)", sources: ["r1/Roll"] });
    expect(resolveValue(ws, "peak * 2", ["peak"], "en")).toMatchObject({ expr: "peak * 2", sources: [] });
    const c = resolveValue(ws, 'holds("Auto", {r1.csv:Mode})', [], "en") as Record<string, unknown>;
    expect(c.expr).toBe('holds("Auto", v0)'); expect(c.conds).toEqual({ Auto: { text: "{Mode} > 0.5", exit: "", minDur: 0, mergeGap: 0 } });
  });

  it("a name in two files asks for the file, as formulas do", () => {
    const v = resolveValue(useApp.getState().ws, "max(Roll)", [], "en") as Record<string, unknown>;
    expect(String(v.error)).toContain("{");
  });

  it("prepareDoc: markers in order, code left as written, problems listed", async () => {
    const ws = useApp.getState().ws;
    const p = await prepareDoc(ws, "A {{ max(Speed) }} `{{ max(x) }}`\n\n[[Attitude.Roll]]\n\n```\n[[nope]]\n```\n[[Missing]]\n[[notes]]", "en");
    expect(p.text).toBe("A ⟦0⟧ `{{ max(x) }}`\n\n⟦1⟧\n\n```\n[[nope]]\n```\n⟦2⟧\n⟦3⟧");
    expect(p.items.map((x) => x.kind)).toEqual(["value", "plots", "error", "notes"]);
    expect(p.problems).toHaveLength(1); expect(p.plots).toBe(1);
  });

  it("RE4: a Markdown comment is left out, its references too - not inside code", async () => {
    const ws = useApp.getState().ws;
    const p = await prepareDoc(ws, "one\n<!-- [[Missing]] -->\n<!-- [[Attitude.Roll]]\n{{ max(Speed) }} -->\ntwo\n`<!-- [[x]] -->`", "en");
    expect(p.items).toHaveLength(0);
    expect(p.problems).toEqual([]);
    expect(p.text).toBe("one\ntwo\n`<!-- [[x]] -->`");
  });

  it("an old session's report opens as the document its form made; Add to report appends", () => {
    useApp.getState().commit((w) => { w.report = { title: "Flight 12", intro: "Why", summary: "", lang: "en", theme: "light", scope: "all" }; return w; });
    const ws = useApp.getState().ws;
    const d = defaultDocText(ws, "en");
    expect(d.startsWith("# Flight 12\n\nWhy\n\n[[process]]")).toBe(true);
    expect(d).toContain("[[Attitude]]"); expect(d).toContain("[[tab2]]");
    expect(ws.report?.doc).toBeUndefined();                             // not written until the user changes it
    addToReport(ws.tabs[0], 0);
    const after = useApp.getState().ws;
    expect(docText(after, "en")).toMatch(/\[\[Attitude\.Roll\]\]\n\n## Summary/);   // FINB: above the closing Summary
    useApp.getState().undo();
    expect(useApp.getState().ws.report?.doc).toBeUndefined();          // one undo step
    expect(appendToDoc(structuredClone(after), "en", "x").report?.doc?.text).toMatch(/\nx\n\n## Summary/);
  });
});

describe("FINB: where Add to report puts its piece", () => {
  it("goes above a closing Summary / Conclusions heading, else at the end", () => {
    expect(placePiece("# R\n\nIntro\n\n## Summary\n\nAll good.\n", "X")).toBe("# R\n\nIntro\n\nX\n\n## Summary\n\nAll good.\n");
    expect(placePiece("# R\n\n## 4. Conclusions:\n\nok", "X")).toContain("X\n\n## 4. Conclusions:");
    expect(placePiece("# ד\n\n## סיכום\n\nטוב", "X")).toContain("X\n\n## סיכום");
    // a Summary that is not the last heading: the end (the reader's order is the writer's)
    expect(placePiece("# R\n\n## Summary\n\ns\n\n## Appendix\n\na\n", "X")).toBe("# R\n\n## Summary\n\ns\n\n## Appendix\n\na\n\nX\n");
    expect(placePiece("# R\n\n```\n## Summary\n```\n", "X").endsWith("X\n")).toBe(true);     // a heading in code is not one
    expect(placePiece("\\documentclass{article}\n\\begin{document}\nA\n\\section{Conclusions}\nc\n\\end{document}\n", "X"))
      .toContain("A\n\nX\n\n\\section{Conclusions}");
    expect(placePiece("\\documentclass{article}\n\\begin{document}\nA\n\\end{document}\n", "X")).toContain("A\n\nX\n\n\\end{document}");
  });
});

describe("RE2: ready-made parts and plots written in the text", () => {
  beforeEach(() => { setup(); });
  it("a part is sent to the server with its words, its options in their case and the open files", () => {
    const ws = useApp.getState().ws;
    const p = R(resolveRef(ws, "tracking roll | tol 2, ref GPS", "en"));
    expect(p).toMatchObject({ kind: "part", part: "tracking", arg: "roll", opts: ["tol 2", "ref GPS"], runs: ["r1", "r2"] });
    expect(R(resolveRef(ws, "summary", "en")).part).toBe("summary");
  });
  it("[[plot …]]: a name in two files is drawn from each, a window and an unknown name said", () => {
    const ws = useApp.getState().ws;
    const p = R(resolveRef(ws, "plot Roll, RollDes | 10..60", "en"));
    expect(p.kind).toBe("plots");
    expect(p.plots[0].signals.map((s: { id: string }) => s.id)).toEqual(["r1/Roll", "r2/Roll", "r1/RollDes"]);
    expect(p.plots[0].range).toEqual([10, 60]);
    expect(R(resolveRef(ws, "plot {r2.csv:Roll}", "en")).plots[0].signals.map((s: { id: string }) => s.id)).toEqual(["r2/Roll"]);
    expect(R(resolveRef(ws, "plot xy Speed, Roll", "en")).plots[0]).toMatchObject({ mode: "xy", xSignal: "r2/Speed" });
    expect(R(resolveRef(ws, "plot Nope", "en")).error).toMatch(/Nope/);
  });
  it("a tab named like a part keeps its name: it is written tab<n>", () => {
    useApp.getState().commit((w) => { w.tabs[0].name = "tracking"; return w; });
    const ws = useApp.getState().ws;
    expect(tabRef(ws, ws.tabs[0])).toBe("tab1");
    expect(R(resolveRef(ws, "tracking", "en")).kind).toBe("plots");        // an old reference to that tab still finds it
  });
});

describe("1.50: [[health]] and [[runs]] are the server's parts", () => {
  it("[[health]] is sent as a part (one check, also from the command line); [[runs max X > 30]] keeps its words", async () => {
    setup();
    const p = await prepareDoc(useApp.getState().ws, "# T\n\n[[health]]\n\n[[runs max Speed > 30 | pattern kp_{kp}, top 5]]\n", "en");
    expect(p.items.map((x) => [x.kind, x.part, x.arg])).toEqual([["part", "health", ""], ["part", "runs", "max Speed > 30"]]);
    expect(p.items[1].opts).toEqual(["pattern kp_{kp}", "top 5"]);
    expect(p.problems).toEqual([]);
  });
  it("[[sweep NAME why COLUMN > 3]]: the table's name, then what the server reads", async () => {
    const { sweepRef } = await import("./reportDoc");
    expect(sweepRef("why Overshoot > 3")).toEqual({ name: "", arg: "why Overshoot > 3" });
    expect(sweepRef("gains.csv why Overshoot")).toEqual({ name: "gains.csv", arg: "why Overshoot" });
    expect(sweepRef("gains.csv across summary")).toEqual({ name: "gains.csv", arg: "across summary" });
    expect(sweepRef("auto")).toEqual({ name: "", arg: "auto" });                       // AR 4
    expect(sweepRef("gains.csv auto")).toEqual({ name: "gains.csv", arg: "auto" });
  });
});

describe("RP (1.58): what the screen shows reaches the report", () => {
  beforeEach(() => {
    reset([run("a", ["Speed", "Gear"], { tag: "A", color: "#1F6FC5" }), run("b", ["Speed"], { tag: "B", color: "#D55E00" }),
      run("c", ["Speed"], { tag: "C", color: "#00936B" })]);
    useApp.getState().commit((w) => {
      w.tabs[0].name = "Drive";
      w.tabs[0].plots = [{ id: "p1", title: "", signals: [line("a/Speed"), { ...line("b/Speed"), scale: 2, offset: 1, tOffset: 0.5 }, line("c/Speed"), { ...line("a/Gear"), state: true }] }];
      return w;
    });
    useApp.setState({ hiddenRecs: [], highlightRec: {}, cursor: { on: false, dual: false, t1: null, t2: null }, ranges: {}, inspectorScope: "active" });
  });

  it("a line is named with its recording's tag; a hidden recording and a highlighted one are said under the plot", () => {
    useApp.setState({ hiddenRecs: ["c"], highlightRec: { p1: "b" } });
    const p = R(resolveRef(useApp.getState().ws, "Drive", "en")).plots[0];
    expect(p.signals.map((s: { label: string }) => s.label)).toEqual(["Speed · A a.csv", "Speed · B b.csv", "Gear · A a.csv"]);
    expect(p.caption).toBe("Not drawn: C c.csv - hidden with the eye in the app. B b.csv highlighted; the other recordings thin and grey.");
    expect(p.signals[0].color).toBe("#9AA3AD");                      // as on the screen: the others thin grey
    expect(p.signals[1].width).toBeGreaterThan(1.5);
    expect(R(resolveRef(useApp.getState().ws, "Drive", "he")).plots[0].caption).toContain("הוסתר בעין");
  });

  it("the conditions shaded on the plot go to the page, named under it (only the files it draws)", () => {
    useApp.getState().commit((w) => { w.conditions = [{ id: "c1", name: "Fast", color: "#8E5CD9", visible: true, text: "{Speed} > 30" },
      { id: "c2", name: "Off", color: "#000", visible: false, text: "{Speed} > 1" }]; return w; });
    useApp.setState({ condResults: { c1: { a: { intervals: [[6, 19]] }, z: { intervals: [[1, 2]] } }, c2: { a: { intervals: [[0, 30]] } } } as never });
    const p = R(resolveRef(useApp.getState().ws, "Drive", "en")).plots[0];
    expect(p.conds).toEqual([{ name: "Fast", color: "#8E5CD9", iv: [[6, 19]] }]);
    expect(p.caption).toBe("Shaded: Fast.");
  });

  it("the Inspector's numbers: between the cursors as values the server computes (scale, offset, time offset as drawn)", () => {
    useApp.setState({ cursor: { on: true, dual: true, t1: 20, t2: 5 } });
    const md = cursorNumbersText("en")!;
    expect(md).toContain("**Between the cursors** - Drive · Plot 1: T1 = 5 s, T2 = 20 s, ΔT = 15 s, 1/ΔT = 0.06667 Hz");
    expect(md).toContain("| Signal | T1 | T2 | Δ | Min | Max | Mean | RMS |");
    expect(md).toContain("| Speed · A a.csv | {{ at({a.csv:Speed}, 5) }} | {{ at({a.csv:Speed}, 20) }} |");
    expect(md).toContain("{{ mean(({b.csv:Speed} * 2 + 1), 4.5, 19.5) }}");    // its line as drawn: scaled, shifted 0.5 s
    expect(md).not.toContain("Gear");                                         // a state lane has no statistics
    useApp.setState({ cursor: { on: true, dual: false, t1: 7, t2: null } });
    expect(cursorNumbersText("he")).toContain("**בסמן** - Drive · גרף 1: T = 7 ש'");
    useApp.setState({ cursor: { on: false, dual: false, t1: null, t2: null } });
    expect(cursorNumbersText("en")).toMatch(/^\*\*Over the window shown\*\*/);
    // the values resolve as report values (at() is one of them)
    const v = R(resolveValue(useApp.getState().ws, " at({a.csv:Speed}, 5) ", [], "en"));
    expect(v.error).toBeUndefined(); expect(v.expr).toBe("at(v0, 5)");
  });
});

describe("the conclusion typed in the document", () => {
  // SF-1: *What was done* said "Conclusion: not written yet" above a conclusion the writer typed
  it("is the first line under the closing heading, not the line that asks for one", () => {
    expect(conclusionOf("# R\n\n[[process]]\n\n## Summary\n\nTake design B at wind 0.\n\nMore.")).toBe("Take design B at wind 0.");
    expect(conclusionOf("# R\n\n## מסקנה\n\nלבחור ב-B.\n\n## Data\n\nx")).toBe("לבחור ב-B.");
    expect(conclusionOf(`# R\n\n## Summary\n\n${translate("en", "rdSummaryHint")}\n\n[[notes]]`)).toBe("");
    expect(conclusionOf("# R\n\n## Data\n\nx")).toBe("");
  });
});

describe("the editor's help (?)", () => {
  it("names every ready-made part, in both languages", () => {
    // twelve parts (the verification's, [[answer]], [[runs]], [[fidelity]]...) were missing from the list a writer reads
    for (const lang of ["en", "he"] as const) {
      const help = translate(lang, "rdHelpText");
      expect(PARTS.filter((p) => !help.includes(`[[${p}`))).toEqual([]);
    }
  });
});

describe("the ground of a report's maps", () => {
  const base = (raw: string) => {
    const ws = useApp.getState().ws, r = R(resolveRef(ws, raw, "en"));
    return r.kind === "part" ? r.mapBase : r.plots[0].geo.base;
  };
  it("the drawing, whatever the app shows; the landscape only where the author wrote it; a map chosen by hand stays", () => {
    setup();
    useApp.getState().commit((w) => {
      w.tabs.push({ id: "tm", name: "Way", rows: 1, cols: 1, active: 0, plots: [{ id: "pm", title: "Track", mode: "3d", signals: [], objects: [{ id: "o", name: "A", kind: "uav", color: "#000", lat: "r1/Roll", lon: "r1/RollDes" }] }] } as unknown as Workspace["tabs"][0]);
      return w;
    });
    useApp.setState({ offlineOnly: false, offlineForced: false, geoPhoto: true });
    for (const app of ["land", "auto", "offline"] as const) {
      useApp.setState({ geoBase: app });
      expect(base("Way.Track")).toBe("offline");
      expect(base("trajectory")).toBe("offline");
      expect(base("Way.Track | landscape")).toBe("land+photo");
      expect(base("trajectory | landscape")).toBe("land+photo");
    }
    expect(R(resolveRef(useApp.getState().ws, "trajectory | landscape, top 3", "en")).opts).toEqual(["top 3"]);
    useApp.setState({ geoBase: "satellite" });
    expect(base("Way.Track")).toBe("satellite");
    useApp.setState({ geoBase: "auto" });
  });
});
