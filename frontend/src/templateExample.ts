/* How an example opens when it is more than files (Help -> Examples; the steps of its line are in demoGuide.ts):
   - recordings with a layout of their own (EX: most examples) - the example's template in the app's language makes the
     tabs, the map's objects and the written report;
   - a table or a study file in Sweeps - the line waits for it to be on screen with its answer;
   - the report example's two steps (RT1, owner 2026-12-06: "a way to keep the template; think how it fits with the
     recordings and Sweeps having to be loaded"): the written report kept as the user's own template, and a Sweeps
     table's answer joined to it. */
import { api, type ExampleId, type Template } from "./api";
import { openPaths } from "./files";
import { actions, useApp } from "./store";
import { translate } from "./i18n";
import { saveMyReport } from "./reportReady";
import { readReport } from "./reportLook";
import { appendToDoc, docText, metaOf } from "./reportDoc";
import { prompt } from "./components/Overlays";
import { announceOpened, applyTemplate } from "./templates";

const base = (p: string) => (p.split(/[\\/]/).pop() ?? p).replace(/\.[^.]+$/, "").toLowerCase();
const until = async (ok: () => boolean, ms = 30000): Promise<boolean> => {
  const end = Date.now() + ms;
  while (Date.now() < end && !ok()) await new Promise((r) => window.setTimeout(r, 100));
  return ok();
};

/** A Sweeps table (its .svsweep) is on screen with its answer - false when it did not come (the area said why). */
export async function sweepAnswered(svsweep: string): Promise<boolean> {
  const { useSweeps, sweepsIdle } = await import("./sweeps/state");
  return until(() => !!useSweeps.getState().error
    || (sweepsIdle() && useSweeps.getState().studies.some((s) => base(s.name) === base(svsweep) && !!s.answer)))
    .then((ok) => ok && !useSweeps.getState().error);
}

/** The study file asked of Sweeps (sweeps/studyOpen.ts) is open there. */
export async function studyOpened(): Promise<boolean> {
  const { useSweeps } = await import("./sweeps/state");
  return until(() => useSweeps.getState().common.open && !!useSweeps.getState().common.study);
}

/** A table open in Sweeps (once - an open table of that name is used as it is) and its answer there. */
async function openSweep(svsweep: string): Promise<void> {
  const [{ useSweeps }, { openStudyPath }] = await Promise.all([import("./sweeps/state"), import("./sweeps/fileMenu"), import("./sweeps/reportPart")]);
  if (!useSweeps.getState().studies.some((s) => base(s.name) === base(svsweep))) await openStudyPath(svsweep);
  const err = useSweeps.getState().error;
  if (err) throw new Error(err);
  await sweepAnswered(svsweep);
}

/** The report example's second step: the report on screen kept as the user's own template under a name (the same name
 *  replaces it), offered under Ready reports - its parts fill from whatever is open when it is picked. */
export async function keepCurrentReport(): Promise<void> {
  const st = useApp.getState(), lang = st.lang;
  const text = st.ws.report?.doc?.text ?? "";
  if (!text.trim()) throw new Error("no report");
  const name = await prompt(translate(lang, "rpSaveMine"), translate(lang, "rpSaveMineAsk"), translate(lang, "rpReadyAuto"));
  // cancelled: nothing kept - the line goes (Help -> Examples offers it again; the Report's own button stays)
  if (!name?.trim()) { useApp.setState({ demoGuide: null }); return; }
  saveMyReport(name.trim(), text);
  useApp.getState().toast({ kind: "info", text: translate(lang, "rpSavedMine", { name: name.trim() }) });
}

/** The report example's last step: the tuning table of the Sweeps example opened there, its answer a section of the
 *  report on screen (once: a report that has it is only shown). One Undo step. */
export async function addSweepSection(): Promise<void> {
  const ex = await api.prepareExample("sweepTable");
  const svsweep = ex.paths[ex.paths.length - 1];
  await openSweep(svsweep);
  const st = useApp.getState(), lang = metaOf(st.ws, st.lang).lang as "en" | "he";
  // by the table's name (TR8): another table chosen in Sweeps later does not change the report
  if (!/\[\[\s*sweep\b/i.test(docText(st.ws, st.lang)))
    st.commit((w) => appendToDoc(w, st.lang, `## ${translate(lang, "rpHTuning")}\n\n[[sweep ${base(svsweep)}]]`));
  readReport();
  actions.openReport();
}

/** An example that opens with a layout of its own: its recordings, then its template in the app's language - the same
 *  as a template opened from the library on those files: the tabs, the map's objects, the written report (set when
 *  the session has none) - one Undo step; then the demo's line. */
let laying: Promise<unknown> | null = null;
/** An example's own views on their way: its files are in (and offer what was found in them) before its tabs are. Whoever draws waits. */
export const layoutOnItsWay = () => laying;
export function openLayoutExample(id: ExampleId, paths: string[], templates: Template[]): Promise<void> {
  const of = layOut(id, paths, templates);
  const mine: Promise<unknown> = of.catch(() => null).then(() => { if (laying === mine) laying = null; });
  laying = mine;
  return of;
}

async function layOut(id: ExampleId, paths: string[], templates: Template[]): Promise<void> {
  const recs = paths.filter((p) => !p.endsWith(".json"));
  const opened = await openPaths(recs, undefined, { noStart: true });
  const ids = opened.length === recs.length ? opened
    : recs.map((p) => useApp.getState().runs.find((r) => r.path === p)?.id).filter((x): x is string => !!x);
  const lang = useApp.getState().lang;
  const tpl = templates.find((t) => t.id.endsWith(`-${lang}`)) ?? templates[0];
  if (tpl && ids.length) {
    const { bind } = await api.bindTemplate(tpl, [tpl]);
    announceOpened(tpl, await applyTemplate(tpl, [tpl], bind));
  }
  await (await import("./demoGuide")).startDemoGuide(id, ids);
}
