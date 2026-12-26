// The direction marks of a Hebrew line are for the screen: nothing that is saved, copied, exported or sent holds one (i18n/drawn.ts)
import { afterEach, expect, test, vi } from "vitest";
import { api } from "./api";
import { copyText } from "./errorReport";
import { translate } from "./i18n";
import { marked } from "./i18n/drawn";
import { cursorNumbersText, defaultDocText } from "./reportDoc";
import { actions, useApp } from "./store";
import { templateFromTabs } from "./templates";
import { derivedLabel } from "./derivedLabel";
import { reset, run, sig } from "./test/fixtures";

const MARKS = /[\u200e\u200f\u2066-\u2069]|\\u20(?:0[ef]|6[6-9])/i;
afterEach(() => { vi.unstubAllGlobals(); });

test("in Hebrew: a derived signal, a report, a template, a session, a table and the clipboard are written plain", async () => {
  const sent: [string, string][] = [];
  vi.stubGlobal("fetch", async (url: string, o: { body?: string }) => { sent.push([url, o.body ?? ""]); return { ok: true, json: async () => ({ runs: [], id: "derived/x" }) }; });
  let copied = "";
  vi.stubGlobal("navigator", { ...globalThis.navigator, clipboard: { writeText: async (s: string) => { copied = s; } } });
  reset([run("a", ["INS1.lat", "INS1.lon"], { name: "ניסוי_3.csv" })]);
  useApp.setState({ lang: "he", cursor: { on: true, dual: false, t1: 7, t2: null } } as never);
  const he = (k: Parameters<typeof translate>[1], v: Record<string, string>) => translate("he", k, v);
  const name = he("navCheckGroup", { name: "INS1" }), title = he("navTitle_off", { name: "INS1", ref: marked`\u2068${"GPS"}\u2069` });      // (a caller that holds a name itself)
  actions.plotTabs([{ name: he("relTabCompare", { frame: "NED", p: "INS1" }), plots: [{ title, ids: ["a/INS1.lat"] }] }]);
  const st = useApp.getState();
  await api.createDerived("expr", ["a/INS1.lat"], { expr: "v0", text: title, group: name }, `${name}.position`);
  await api.saveSession("x.svsession", { ws: st.ws });
  await api.putAutosave({ ws: st.ws });
  await api.saveTemplate(templateFromTabs(st.ws.tabs, he("navCheckGroup", { name: "INS1" })).template);
  await api.saveText("a.csv", `${title},${he("relDiff", { what: "צפון", frame: "NED", p: "INS1" })}`);
  await api.saveText("r.md", `${defaultDocText(st.ws, "he")}\n${cursorNumbersText("he")}\n${title}`, ".md");
  await copyText(`${title} ${he("savedTo", { path: "/tmp/a.csv" })}`);
  expect(sent.length).toBe(6);
  for (const [url, body] of sent) expect(body, url).not.toMatch(MARKS);
  expect(sent.map(([, b]) => b).join()).toContain("INS1");
  expect(copied).not.toMatch(MARKS); expect(copied).toContain("/tmp/a.csv");
  expect(derivedLabel(useApp.getState().runs, sig("derived", "q", { op: "quat2euler", sources: ["a/INS1.lat"], params: {} }), "he") ?? "").not.toMatch(MARKS);
});

test("a file, a path or a note that has such characters of its own is sent as it is", async () => {
  const sent: string[] = [];
  vi.stubGlobal("fetch", async (_u: string, o: { body?: string }) => { sent.push(o.body ?? ""); return { ok: true, json: async () => ({}) }; });
  const own = "/data/a\u2068b\u2069.csv";
  await api.trashPath(own);
  await api.saveSession(own, { notes: [{ text: "\u2068mine\u2069" }] });
  expect(sent[0]).toContain(own); expect(sent[1]).toContain(own); expect(sent[1]).toContain("\u2068mine\u2069");
});
