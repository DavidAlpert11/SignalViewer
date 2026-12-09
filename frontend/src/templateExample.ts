/* RT1 (owner, 2026-12-06: "a template for a full flight and test, one for Sweeps, one that joins them - all in the
   examples, with a way to keep the template; think how it fits with the recordings and Sweeps having to be loaded").
   A report template is text with generic parts ([[overview]], [[requirements]], [[sweep]]…): it names no file - the
   data comes from what is open when the report is made, and a part with nothing open says so in its place (TR8: a
   [[sweep]] report opened before Sweeps was opens the last studies by itself). So an example opens the data first -
   the recordings in Recordings, the table in Sweeps - then writes the template from it in the Report, and its one step
   keeps the template (Ready reports ★, any session). */
import { api, type ExampleId, type Template } from "./api";
import { openPaths } from "./files";
import { useApp } from "./store";
import { translate } from "./i18n";
import { openTemplateReport, saveMyReport } from "./reportReady";
import { startDemoGuide } from "./demoGuide";
import { prompt } from "./components/Overlays";
import { announceOpened, applyTemplate } from "./templates";

type TemplateId = "fullTest" | "sweeps" | "combined";
export const TEMPLATE_OF: Partial<Record<ExampleId, TemplateId>> = {
  reportFullTemplate: "fullTest", reportSweepsTemplate: "sweeps", reportCombinedTemplate: "combined",
};
const LABEL = { fullTest: "rpReadyFull", sweeps: "rpReadySweeps", combined: "rpReadyCombined" } as const;

/** the template each example wrote (what its step keeps - not the rest of a report written before it) */
const written: Partial<Record<TemplateId, string>> = {};

const base = (p: string) => (p.split(/[\\/]/).pop() ?? p).replace(/\.[^.]+$/, "").toLowerCase();

/** The example's table open in Sweeps (once - an open table of that name is used as it is) and its answer there. */
async function openSweep(svsweep: string): Promise<void> {
  const [{ useSweeps, sweepsIdle }, { openStudyPath }] = await Promise.all([import("./sweeps/state"), import("./sweeps/fileMenu"), import("./sweeps/reportPart")]);
  const st = useSweeps.getState();
  if (!st.studies.some((s) => base(s.name) === base(svsweep))) await openStudyPath(svsweep);
  const err = useSweeps.getState().error;
  if (err) throw new Error(err);
  const until = Date.now() + 30000;
  const answered = () => useSweeps.getState().studies.some((s) => base(s.name) === base(svsweep) && !!s.answer);
  while (Date.now() < until && !(sweepsIdle() && answered())) await new Promise((r) => window.setTimeout(r, 100));
}

/** Help -> Examples -> Report templates: the data, the template written from it, the line to keep it. */
export async function openTemplateExample(id: ExampleId, paths: string[]): Promise<void> {
  const tpl = TEMPLATE_OF[id];
  if (!tpl) return;
  const svsweep = paths.find((p) => p.endsWith(".svsweep"));
  const table = svsweep ? svsweep.replace(/\.svsweep$/, ".csv") : "";
  const recs = paths.filter((p) => p !== svsweep && p !== table && !p.endsWith(".json"));
  const opened = recs.length ? await openPaths(recs, undefined, { autoView: true }) : [];
  // the example's runs, in the order of its files - those just opened, or the ones that were open already
  const ids = opened.length === recs.length ? opened
    : recs.map((p) => useApp.getState().runs.find((r) => r.path === p)?.id).filter((x): x is string => !!x);
  if (svsweep) {
    await openSweep(svsweep);
    // the Report opened from Sweeps comes back there when closed (TR7)
    if (!recs.length) useApp.setState({ area: "sweeps", startOpen: false });
  }
  written[tpl] = await openTemplateReport(tpl);
  await startDemoGuide(id, ids);
}

/** The example's step: the template kept under a name (the same name replaces it), offered under Ready reports. */
export async function keepTemplate(id: ExampleId): Promise<void> {
  const tpl = TEMPLATE_OF[id];
  const text = tpl && written[tpl];
  if (!tpl || !text) throw new Error("no template");
  const lang = useApp.getState().lang;
  const name = await prompt(translate(lang, "rpSaveMine"), translate(lang, "rpSaveMineAsk"), translate(lang, LABEL[tpl]));
  // cancelled: nothing kept - the line goes (Help -> Examples offers it again; the Report's own button stays)
  if (!name?.trim()) { useApp.setState({ demoGuide: null }); return; }
  saveMyReport(name.trim(), text);
  useApp.getState().toast({ kind: "info", text: translate(lang, "rpSavedMine", { name: name.trim() }) });
}

/** An example that opens with a layout of its own (the exterior-ballistics lecture): its recordings, then its template
 *  in the app's language - the same as a template opened from the library on those files: the tabs, the map's objects,
 *  the written report (set when the session has none) - one Undo step; then the demo's line. */
export async function openLayoutExample(id: ExampleId, paths: string[], templates: Template[]): Promise<void> {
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
  await startDemoGuide(id, ids);
}
