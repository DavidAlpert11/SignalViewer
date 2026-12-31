import { api, type HealthFinding, type Template } from "./api";
import { activeTab, tabHasContent, useApp } from "./store";
import { announceOpened, applyTemplate, askableRecordings, defaultTabIdx, expand, fits, rankTemplates } from "./templates";
import { askRecordings, type RecordingChoice } from "./whichRecordings";
import type { Golden } from "./judge";
import { getPref } from "./prefs";
import { translate } from "./i18n";
import { detectObjects } from "./objectDetect";
import { addable } from "./objectAdd";
import { whenAsked } from "./held";

/**
 * Smart start (T29): when the first file goes into an empty workspace, a small card suggests the
 * template that fits it best (the backend's matching, ranked like the library does) and, for a
 * flight log, the three findings of its health check most worth a look. Nothing is applied by
 * itself; the card goes away when closed or when its template is opened.
 */
export interface StartCard {
  runId: string;
  template: { id: string; name: string; fit: number } | null;
  health: HealthFinding[] | null;      // the worst findings (errors, then warnings); [] = nothing found
  files?: number;                      // F20: opened together with others - the card offers Compare
  /** 26.U4: a golden run with this file's signals - "Judge it against …" */
  golden?: (Golden & { share: number }) | null;
}

const FIT_MIN = 0.5;                   // a suggestion must have at least half of what it plots
const FLIGHT = new Set(["bin", "tlog", "ulg"]);

/** Called by openPaths when it opened files into an empty workspace. */
/** WA-5: how a file opens into an empty workspace - "empty" (the default: the empty plot offers the views, and nothing heavy
 *  is worked out until one is asked for; owner, 2026-12-31), "drawn" (the view that fits it is opened: a run with its chain on the
 *  map, a view of the user's own that fits, else Quick look) or "fit" (the same without the Quick look). Settings. (1.65 reads "fit" as "drawn".) */
export type OpenView = "drawn" | "fit" | "empty";
export const openView = (): OpenView => { const v = getPref("sv3.openView"); return v === "drawn" || v === "fit" ? v : "empty"; };

/** `quick`: a file no view fits opens with the Quick look (an example always does). */
export async function offerStart(runId: string, files = 1, auto = false, chain = false, quick = !chain || openView() !== "fit") {
  if (!auto) return offer(runId, files, auto, chain, quick);
  const mine = { runId, tabId: activeTab(useApp.getState().ws).id };
  useApp.setState({ starting: mine });
  try { await offer(runId, files, auto, chain, quick); } finally { if (useApp.getState().starting === mine) useApp.setState({ starting: null }); }
}

async function offer(runId: string, files: number, auto: boolean, chain: boolean, quickToo: boolean) {
  const st = useApp.getState();
  const run = st.runs.find((r) => r.id === runId);
  if (!run || st.mavlink?.running) return;            // a live link opens its own recording: no card
  let template: StartCard["template"] = null;
  if (files >= 2) {                                    // F20: files opened together are compared
    try {
      const cmp = (await api.templates()).builtin.find((x) => x.generator === "compare");
      if (cmp) {
        const card: StartCard = { runId, template: { id: cmp.id, name: cmp.name, fit: 1 }, health: null, files };
        useApp.setState({ startCard: card });
        if (auto) await openSuggested(card, false);           // T48: an example opens ready to look at
      }
    } catch { /* no suggestion */ }
    return;
  }
  try {
    const r = await api.templates();
    const all = [...r.builtin, ...r.templates];
    const fitOf = await fits(all, [run]);      // this file's own: a map "fits" no plain file for the run open beside it
    // RV5: a template made for other formats (an ArduPilot view for a .bin) is not the first thing a CSV
    // with similar names is offered - its own position on the map, if it has one, is
    const forMe = (x: Template) => x.slots.every((sl) => !sl.formats?.length || sl.formats.includes(run.format));
    const best = rankTemplates(all.filter((x) => !x.generator && forMe(x) && (fitOf.get(x.id) ?? 0) >= FIT_MIN), fitOf, run.format)[0]
      ?? r.builtin.find((x) => x.generator === "objects" && (fitOf.get(x.id) ?? 0) >= FIT_MIN);
    // nothing fits: no card - the empty plot itself offers Quick look and the views that fit (W3)
    // WA-5: a run with its chain opens as it is checked (found.ts endToEnd: the map first) - unless a view of the
    // user's own fits it
    if (chain && !(best && r.templates.some((x) => x.id === best.id))) {
      const found = await import("./found");
      // a truth and a navigation without the rest of the chain: the same question, on the map first
      if (found.findIn(run, useApp.getState().runs).some((f) => f.id === "gnc" || f.id === "truthnav")) { await found.runFind("gnc", run); return; }
      // objects in metres from a start that is known (no latitude of their own, so no view fits them): on the map, where a person looks for them
      if (auto && !best && detectObjects(run).candidates.some((c) => addable(c) && !c.aim)) {
        await found.runFind("objects", run);
        useApp.getState().commit((w) => { const tb = w.tabs.find((x) => x.id === w.activeTab); if (tb?.plots.some((p) => p.objects?.length)) { tb.name = translate(st.lang, "tplObjTab"); tb.check ??= "look"; } return w; });
        return;
      }
    }
    if (best) template = { id: best.id, name: best.name, fit: fitOf.get(best.id) ?? 0 };
    // E4: an example opens ready to look at even when no view fits its data (a test bench, any custom
    // format) - the generic Quick look, as the empty plot would offer
    const quick = r.builtin.find((x) => x.generator === "quicklook");
    if (!template && auto && quick && quickToo) template = { id: quick.id, name: quick.name, fit: 1 };
  } catch { /* no suggestion */ }
  let health: HealthFinding[] | null = null;
  if (FLIGHT.has(run.format) && run.log) {
    // a file held on the empty plot is checked when asked about: its findings and their marks come then, beside whatever was opened
    if (st.held.includes(runId)) whenAsked(runId, () => { void healthOf(runId).then((late) => {
      if (late?.length && useApp.getState().runs.some((x) => x.id === runId))
        useApp.setState((s) => ({ startCard: s.startCard?.runId === runId ? { ...s.startCard, health: late } : s.startCard ?? { runId, template: null, health: late } }));
    }); });
    else health = await healthOf(runId);
  }
  let golden: StartCard["golden"] = null;
  try { golden = await (await import("./judge")).goldenFor(runId); } catch { /* no golden run */ }
  if (!template && health === null && !golden) return;
  if (!useApp.getState().runs.some((r) => r.id === runId)) return;      // closed meanwhile
  const card: StartCard = { runId, template, health, golden };
  useApp.setState({ startCard: card, findingsOpen: false });
  if (auto && template && !golden) {
    await openSuggested(card, false);      // T48: an example opens ready to look at
    // WA-8: what stands out in the recording is said over the view it opened with
    if (chain) useApp.getState().commit((w) => { const tb = w.tabs.find((x) => x.id === w.activeTab); if (tb && !tb.check) tb.check = "look"; return w; });
  }
}

/** A flight log's three findings most worth a look ([] = nothing found, null = no health check). */
async function healthOf(runId: string): Promise<HealthFinding[] | null> {
  try {
    const h = await api.runHealth(runId);
    const rank = (f: HealthFinding) => (f.level === "error" ? 0 : 1);
    const bad = h ? h.findings.filter((f) => f.level !== "ok") : [];
    // U2: every finding with a moment, as a mark on the timeline (kept after the card is closed)
    if (bad.length) useApp.setState((s) => ({ findingMarks: { ...s.findingMarks, [runId]: bad.filter((f) => f.t !== null || f.spans.length) } }));
    return h ? [...bad].sort((a, b) => rank(a) - rank(b)).slice(0, 3) : null;
  } catch { return null; }
}

/** Whether openPaths should offer a start: the workspace has nothing plotted yet. */
export const isEmptyStart = () => !useApp.getState().ws.tabs.some(tabHasContent);

/** "Open it": the suggested template on that file, as the library would open it. */
export async function openSuggested(card: StartCard, asked = true) {
  const st = useApp.getState();
  if (!card.template) return;
  try {
    const r = await api.templates();
    const all = [...r.builtin, ...r.templates];
    const t = all.find((x) => x.id === card.template!.id);
    if (!t) return;
    const b = await api.bindTemplate(t, all, card.runId);
    // MR8: other recordings open too - on which ones (this file's preselected). A view the app opens by itself is this file's: no question
    const cands = asked ? askableRecordings(t, all, useApp.getState().runs, b.slots[0]?.counts) : null;
    const on = cands && cands.length > 1 ? await askRecordings({ preselect: card.runId, candidates: cands }) : undefined;
    if (on === null) return;
    const res = await applyTemplate(t, all, b.bind, defaultsOf(t, all), on ? { on } : {});     // U1: no question here
    // the view is open: the card keeps only the log's findings (each a click from its moment), if any
    const now = useApp.getState().startCard, health = card.health ?? (now?.runId === card.runId ? now.health : null);      // (they may have come meanwhile)
    useApp.setState({ startCard: health?.length ? { ...card, health, template: null } : null, findingsOpen: false });
    announceOpened(t, res, false, asked);
  } catch (e) {
    st.toast({ kind: "error", text: String((e as Error).message) });
  }
}

/** U1: the default tabs to open without asking - undefined (every tab, exactly as before) when
 *  the template names none or all of them. */
function defaultsOf(t: Template, all: Template[]): number[] | undefined {
  const tabs = expand(t, all).tabs;
  const idx = defaultTabIdx(t, tabs);
  return idx.length < tabs.length ? idx : undefined;
}

/** T48: a template chip opens its template at once when nothing has to be asked - every file slot
 *  finds its own file. Otherwise (or when it cannot tell) the library opens on it, as before.
 *  MR8: two or more recordings fit a one-file template - *On which recordings?* (`preselect`: started from that
 *  recording's menu). Returns whether it opened (or the question was answered with Cancel). */
export async function openTemplateNow(id: string, preselect?: string): Promise<boolean> {
  const st = useApp.getState();
  // the press is heard at once (the status bar's Loading…): what is asked of the server before anything opens takes seconds on a slow computer
  let working = true;
  const heard = () => { if (working) { working = false; useApp.setState((s) => ({ busy: Math.max(0, s.busy - 1) })); } };
  useApp.setState((s) => ({ busy: s.busy + 1 }));
  try {
    const r = await api.templates();
    const all = [...r.builtin, ...r.templates];
    const t = all.find((x) => x.id === id);
    if (!t || t.broken) return false;
    const b = await api.bindTemplate(t, all, preselect ?? null);
    const cands = askableRecordings(t, all, st.runs, b.slots[0]?.counts);
    let on: RecordingChoice | undefined;
    if (cands && cands.length > 1) {
      heard();                                          // a question stands now: nothing is being worked on
      const ch = await askRecordings({ ...(preselect ? { preselect } : {}), candidates: cands });
      if (!ch) return true;                              // cancelled: nothing opens (not the library either)
      on = ch;
    }
    const files = Object.values(b.bind).filter(Boolean);
    if (!on && (!b.slots.length || files.length < b.slots.length || new Set(files).size < files.length)) return false;
    // a slot is settled when its file is the clear best (more of the template's signals than any
    // other open file) or it takes all files ("*all": Compare); a tie is a question for the library
    const settled = !!on || b.slots.every((sl) => {
      const v = b.bind[sl.id];
      if (v === "*all") return true;
      const mine = sl.counts[v] ?? 0;
      return !Object.entries(sl.counts).some(([rid, n]) => rid !== v && n >= mine);
    });
    if (!settled) return false;
    // U1: several tabs - which ones? (unless Settings says: the template's default tabs at once)
    if (expand(t, all).tabs.length > 1 && st.tplTabChoice === "ask") {
      useApp.setState({ tabChoice: { tpl: t, all, bind: b.bind, ...(on ? { on } : {}) } });
      return true;
    }
    const res = await applyTemplate(t, all, b.bind, defaultsOf(t, all), on ? { on } : {});
    if (res.tabs) useApp.setState({ startCard: null });
    announceOpened(t, res, true);
    return true;
  } catch {
    return false;
  } finally {
    heard();
  }
}
