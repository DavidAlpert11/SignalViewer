/* What the app can do, in one list (owner, 2026-12-08: "the app has many abilities but it is not clear how a user can
   get to know them all"). One source for three ways in: the *What can it do?* map (CapabilitiesDialog: by the user's
   job, each with where it lives and *Show me*), the welcome screen's cards and the command palette (Ctrl+K: each
   ability found by its words). A new ability is one row here and its three strings (cap_<id>, _d what it does,
   _w where it is) in i18n/welcome.ts, en + he. */
import { api, type ExampleId } from "./api";
import { actions, useApp, type AppState, type PanelId } from "./store";
import type { TKey } from "./i18n";
import { openExample } from "./components/Welcome";

type CapGroup = "in" | "look" | "compare" | "check" | "sweeps" | "bytes" | "share";
export const CAP_GROUPS: CapGroup[] = ["in", "look", "compare", "check", "sweeps", "bytes", "share"];

interface Capability {
  id: string;
  group: CapGroup;
  /** the ready example that shows it (Help -> Examples), opened by *Show me* */
  example?: ExampleId;
  /** the place itself, opened by *Open* - a side panel needs a file open (the panel then says what to do) */
  open?: { panel?: PanelId; run?: () => void };
}

const set = (s: Partial<AppState>) => () => useApp.setState(s);

export const CAPABILITIES: Capability[] = [
  { id: "open", group: "in", example: "canBus", open: { run: set({ browserOpen: true, startOpen: false }) } },
  // DS1: every command found by what you want to do (Ctrl+K, How do I…?)
  { id: "findit", group: "in", open: { run: () => window.setTimeout(() => useApp.setState({ paletteOpen: true, paletteMode: "all" }), 0) } },
  { id: "naming", group: "in", example: "gncEndToEnd", open: { run: set({ namingOpen: true }) } },
  { id: "folder", group: "in", example: "folderOfFlights" },
  { id: "live", group: "in", open: { run: set({ liveMenuOpen: true }) } },
  { id: "found", group: "look", example: "gncEndToEnd" },
  { id: "create", group: "look", example: "bench", open: { panel: "analysis" } },
  { id: "quickops", group: "look", example: "simVsFlight" },
  { id: "layouts", group: "look" },
  { id: "map", group: "look", example: "ardupilot" },
  { id: "attitude", group: "look", example: "gncEndToEnd" },
  { id: "spectra", group: "look", example: "engineMap" },
  { id: "video", group: "look" },
  { id: "compare", group: "compare", example: "simVsFlight", open: { panel: "compare" } },
  { id: "align", group: "compare", example: "simVsFlight" },
  { id: "byrec", group: "compare", example: "folderOfFlights" },
  { id: "envelope", group: "compare", example: "folderOfFlights" },
  { id: "checks", group: "check", example: "servoStep", open: { panel: "log" } },
  { id: "investigate", group: "check", example: "investigate", open: { panel: "investigate" } },
  { id: "events", group: "check", example: "gncEndToEnd" },
  { id: "health", group: "check", example: "ardupilot" },
  { id: "sweeps", group: "sweeps", example: "sweepTable", open: { run: set({ area: "sweeps", startOpen: false }) } },
  { id: "across", group: "sweeps", example: "sweepAssumptions" },
  { id: "nextRuns", group: "sweeps", example: "smartSweepDemo" },
  { id: "messages", group: "bytes", example: "serialLink", open: { panel: "messages" } },
  { id: "structures", group: "bytes", example: "serialLink" },
  { id: "report", group: "share", example: "reportDemo", open: { run: () => actions.openReport() } },
  { id: "templates", group: "share", example: "reportDemo", open: { run: set({ templatesOpen: true }) } },
  { id: "export", group: "share" },
  { id: "cli", group: "share" },
];

export const capKey = (c: Capability, part: "" | "_d" | "_w" = "") => `cap_${c.id}${part}` as TKey;
export const capGroupKey = (g: CapGroup) => `capG_${g}` as TKey;

/** *Show me*: the ability's example, opened as a new user would (with its guided line, where it has one) */
export async function showCapability(c: Capability): Promise<void> {
  if (!c.example) return;
  useApp.setState({ capsOpen: false });
  try {
    const ex = (await api.examples()).find((x) => x.id === c.example);
    if (ex) openExample(ex);
  } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
}

/** whether *Open* can go there now (a side panel works on the open files) */
export const canOpen = (c: Capability, hasFiles: boolean) => !!c.open && (!c.open.panel || hasFiles);

export function openCapability(c: Capability): void {
  if (!c.open) return;
  useApp.setState({ capsOpen: false });
  if (c.open.panel) useApp.setState({ area: "recordings", startOpen: false, panel: c.open.panel, panelChosen: true });
  else c.open.run?.();
}
