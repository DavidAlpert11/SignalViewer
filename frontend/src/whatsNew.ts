/* DS1 (e): What's new - each version's highlights in the app's own words (en + he), offline: opened once after an
   update (the version differs from prefs `whatsNewSeen`), from Help ▸ What's new, Ctrl+K and the "Updated to X" message.
   Filled from CHANGELOG.md's highlights when a version is prepared (skill sv-release): an entry per version, its lines'
   words wn_<version digits>_<n> in i18n/commands.ts + he/commands.ts; `cmd` (a registry command) gives a line *Try it*.
   commands.test.ts checks that the current version has an entry and every `cmd` exists. */
import { api } from "./api";
import type { TKey } from "./i18n";
import { getPrefValue, setPref } from "./prefs";
import { useApp } from "./store";

export interface WhatsNewItem { key: TKey; cmd?: string }
export interface WhatsNew { version: string; items: WhatsNewItem[] }

export const WHATS_NEW: WhatsNew[] = [
  { version: "1.65.1", items: [{ key: "wn_1651_1", cmd: "area-sweeps" }, { key: "wn_1651_2", cmd: "area-sweeps" }] },
  { version: "1.65.0", items: [{ key: "wn_165_1", cmd: "area-sweeps" }, { key: "wn_165_2", cmd: "runs-window" }, { key: "wn_165_3", cmd: "area-sweeps" }, { key: "wn_165_4", cmd: "area-sweeps" }, { key: "wn_165_5", cmd: "sw-compare-studies" }, { key: "wn_165_6" }, { key: "wn_165_7", cmd: "keys" }, { key: "wn_165_8" }] },
  { version: "1.64.0", items: [{ key: "wn_164_3" }, { key: "wn_164_1" }, { key: "wn_164_2" }] },
  { version: "1.63.0", items: [{ key: "wn_163_1" }, { key: "wn_163_2", cmd: "map-clean" }, { key: "wn_163_3", cmd: "placeModel" }, { key: "wn_163_4", cmd: "area-sweeps" }, { key: "wn_163_5", cmd: "area-sweeps" }, { key: "wn_163_6", cmd: "auto-report" }, { key: "wn_163_7" }, { key: "wn_163_8", cmd: "runs-parted" }, { key: "wn_163_9" }, { key: "wn_163_10", cmd: "keys" }] },
  { version: "1.62.0", items: [{ key: "wn_162_1", cmd: "area-sweeps" }, { key: "wn_162_2", cmd: "area-sweeps" }, { key: "wn_162_3" }, { key: "wn_162_4", cmd: "reset" }, { key: "wn_162_5", cmd: "auto-report" }, { key: "wn_162_6" }, { key: "wn_162_7", cmd: "tplSave" }, { key: "wn_162_8" }, { key: "wn_162_9" }] },
  { version: "1.61.0", items: [{ key: "wn_161_1" }, { key: "wn_161_2" }, { key: "wn_161_3" }, { key: "wn_161_4" }, { key: "wn_161_5" }, { key: "wn_161_6" }] },
  { version: "1.60.0", items: [{ key: "wn_160_1", cmd: "runs-parted" }, { key: "wn_160_2", cmd: "upg-check" }, { key: "wn_160_3", cmd: "sw-scenarios" }] },
  { version: "1.59.0", items: [{ key: "wn_159_1", cmd: "runs-parted" }, { key: "wn_159_2", cmd: "cases" }] },
  { version: "1.58.1", items: [{ key: "wn_1581_1", cmd: "startpage" }] },
  { version: "1.58.0", items: [
    { key: "wn_158_24", cmd: "upg-check" }, { key: "wn_158_33", cmd: "upg-guide" }, { key: "wn_158_1", cmd: "howto" }, { key: "wn_158_25", cmd: "plot-highlight" },
    { key: "wn_158_26", cmd: "mrj-join" }, { key: "wn_158_27", cmd: "sel-ops" }, { key: "wn_158_2", cmd: "sel-sub" },
    { key: "wn_158_3", cmd: "ly-remove-plot" }, { key: "wn_158_4" }, { key: "wn_158_19", cmd: "plot-size" },
    { key: "wn_158_5", cmd: "plot-add-beside" }, { key: "wn_158_20", cmd: "plots-remove" },
    { key: "wn_158_28", cmd: "templates" }, { key: "wn_158_29", cmd: "span-changed" }, { key: "wn_158_30", cmd: "fx-edit" },
    { key: "wn_158_31", cmd: "mrs-tab" }, { key: "wn_158_32", cmd: "sw-scenarios" },
    { key: "wn_158_14", cmd: "line-find" }, { key: "wn_158_13", cmd: "span-fft" },
    { key: "wn_158_9", cmd: "vec-dot" }, { key: "wn_158_10", cmd: "vec-compare" }, { key: "wn_158_11", cmd: "sel-delay" },
    { key: "wn_158_12", cmd: "fn-unwrap" },
    { key: "wn_158_18", cmd: "line-tonewplot" }, { key: "wn_158_17", cmd: "plot-instead" },
    { key: "wn_158_16", cmd: "line-samefrom" }, { key: "wn_158_15", cmd: "link-tabs" },
    { key: "wn_158_7" }, { key: "wn_158_8" }, { key: "wn_158_21", cmd: "plot-copyimg" },
    { key: "wn_158_22", cmd: "sel-group" }, { key: "wn_158_23", cmd: "sel-ops" }, { key: "wn_158_6" },
    { key: "wn_158_40", cmd: "rdcursor" }, { key: "wn_158_41", cmd: "rdpdf" },
  ] },
  { version: "1.57.0", items: [
    { key: "wn_157_1", cmd: "mrj-join" }, { key: "wn_157_2", cmd: "report" }, { key: "wn_157_3" }, { key: "wn_157_4" },
  ] },
];

const SEEN = "whatsNewSeen";
export const whatsNewFor = (v: string) => WHATS_NEW.find((w) => w.version === v);

/** Once after an update: the dialog's What's new tab, when this version has an entry and was not shown yet. A new user
 *  (no tour taken, nothing seen) does not get it - the version is only remembered. Not under automation (as the tour),
 *  unless `force` (the e2e test of this very rule). */
export async function maybeShowWhatsNew(force = false): Promise<boolean> {
  if (!force && ((navigator as { webdriver?: boolean }).webdriver || new URLSearchParams(window.location.search).has("render"))) return false;
  let v = useApp.getState().upgVersion;
  if (!v) try { v = (await api.diagnostics()).version; } catch { return false; }
  const seen = getPrefValue<string>(SEEN);
  if (seen === v) return false;
  setPref(SEEN, v);
  if (!whatsNewFor(v) || (!seen && !getPrefValue("tourDone"))) return false;
  useApp.setState({ capsOpen: true, capsTab: "new" });
  return true;
}
