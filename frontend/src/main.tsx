import "./localeGuard";            // must stay the first import (see the file)
import "./polyfills";              // before any code that calls them (old offline engines)
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./index.css";
// UX5.5: index.css's later parts, in their old order - right after it, so nothing changes in the cascade
import "./styles/tools.css";
import "./styles/mapobjects.css";
import "./styles/features.css";
import "./styles/messages.css";
// W0 (2026-11-13): one stylesheet per lane of the round, after the global one - a line each
// by area, after index.css (the same order as before: welcome, Sweeps' study, app, plots, the review's touches)
import "./styles/welcome.css";
import "./styles/study.css";
import "./styles/app.css";
import "./styles/plots.css";
import "./styles/review.css";
import "./styles/panels.css";   // L5: the side panels (D7+)
import "./styles/spread.css";    // why did this jump here, drawn
import "./styles/map.css";       // B6: the map / 3D chrome, after the rest
import App from "./App";
import { openExample as openExampleHook } from "./components/Welcome";   // already in the main bundle (App)
import { useApp } from "./store";
import { drawInHebrew, pastePlain } from "./i18n/drawn";
import { installErrorReporting } from "./errorReport";
import "./madeHistory";
import { noteRecordings } from "./moment";
import { setRunNames } from "./desired";
import { watchSiteModels } from "./siteModels";
import { loadPrefs, setPref } from "./prefs";
import { loadOperations, toldMissing } from "./operations";
import { loadMyPlaces } from "./places";
import { loadMapPrefs } from "./mapDefaults";
import { applySettings } from "./settings";
import { watchNewerOnDisk } from "./fileTimes";
import { watchReadAs } from "./readAs";
import { watchGroups } from "./recGroups";
import { watchOrder } from "./recOrder";
import { installClosePrompt } from "./unsaved";
import { installNarrowFold } from "./narrowFold";
import { loadLang } from "./i18n";
import { watchHints } from "./hints";
import { watchDirection } from "./shell/effects";
// FINB: What's new's check is loaded after the start; its words (i18n/commandWords.ts) only when the dialog shows
const maybeShowWhatsNew = (force = false) => import("./whatsNew").then((m) => m.maybeShowWhatsNew(force));

installErrorReporting();             // T38: UI errors into the local log
// REV-S3: the page's pair finder reads each open run's names file, as the server's does
useApp.subscribe((st, prev) => { if (st.runs !== prev.runs) { setRunNames(st.runs); noteRecordings(st.runs); } });       // (moment.ts: how a clock's time is said)
watchSiteModels();
installClosePrompt();                // W10: ask before closing with unsaved work
installNarrowFold();                 // REV-S4: a narrow window holds a side panel or the Inspector, not both

// read-only hook for the automated conformance tests (tests/e2e)
// The Sweeps hooks of the end-to-end tests exist before the Sweeps code is fetched (PF-1 fetches it later): a wait on
// them then waits instead of throwing. sweeps/state.ts and sweeps/studyStore.ts replace them when they load.
{
  const w = window as unknown as { __svSweeps?: unknown; __svStudy?: unknown };
  w.__svSweeps ??= new Proxy({}, { get: () => () => undefined });
  w.__svStudy ??= { state: () => ({}) };
}
(window as unknown as { __sv: unknown }).__sv = { state: () => useApp.getState(), setState: useApp.setState,   // for the end-to-end tests
  // EX: an example opened by its id, as its menu entry does (tools/view_example.py; an id may not be in the menu yet)
  openExample: async (id: string) => {
    const { api } = await import("./api");
    const ex = (await api.examples()).find((x) => x.id === id);
    if (!ex) throw new Error(`no example ${id}`);
    openExampleHook(ex);
  },
  // DS1: What's new's once-after-an-update rule, run as at the start but also under automation (test_discoverability),
  // with the version last seen and whether the tour was taken, when given
  whatsNewCheck: (seen?: string | null, tourDone?: boolean) => {
    if (seen !== undefined) setPref("whatsNewSeen", seen);
    if (tourDone !== undefined) setPref("tourDone", tourDone);
    return maybeShowWhatsNew(true);
  } };

// T18 / F30: the user's settings first (the UI reads them while it starts)
void Promise.allSettled([loadPrefs(), loadOperations()]).then(async () => {
  applySettings();
  // UR23: a Hebrew start waits for its words (a local chunk, milliseconds) - no English first frame; a switch to Hebrew
  // fetches them at once; an English start fetches them a few seconds later, for a Hebrew report or export
  await loadLang(useApp.getState().lang).catch(() => undefined);
  toldMissing();
  useApp.subscribe((st, prev) => { if (st.lang !== prev.lang) void loadLang(st.lang); });
  window.setTimeout(() => { void loadLang("he"); }, 4000);
  void maybeShowWhatsNew();    // DS1: What's new, once after an update (never for a new user, never under automation)
  watchHints();                // DS1: what left its place, said once - never under automation
  watchNewerOnDisk();          // Q123: a file saved again on the disk - its time turns amber, click to read it
  watchGroups();               // RG3: the workspace's joined recordings -> the backend
  watchOrder();                // LY4: the recordings' order (who is A) -> the backend
  watchReadAs();               // 26.A5: the user's "read as a state / a value" -> the backend
  void loadMyPlaces();         // P7: My places (the app's places.json)
  watchDirection();            // Hebrew: the page's direction, before the first drawing in it
  loadMapPrefs();              // P8: Settings > Map and objects
  // the direction marks of a Hebrew line are put on where it is drawn (i18n/drawn.ts)
  drawInHebrew(useApp.getState().lang === "he");
  useApp.subscribe((s) => drawInHebrew(s.lang === "he"));
  document.addEventListener("paste", pastePlain);        // the marks a Hebrew page is drawn with stay on it
  createRoot(document.getElementById("root")!).render(<StrictMode><App /></StrictMode>);
  // AG10: started by `signalviewer-cli render` - make the session's file, headless
  if (new URLSearchParams(window.location.search).has("render")) void import("./render").then((m) => m.runRender());
  // 1.40: the splash (index.html) gives way once the app has drawn its first frame
  requestAnimationFrame(() => requestAnimationFrame(() => {
    const sp = document.getElementById("sv-splash");
    if (!sp) return;
    sp.classList.add("sv-gone");
    window.setTimeout(() => sp.remove(), 300);
  }));
});
