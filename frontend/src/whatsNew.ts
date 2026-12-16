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
  { version: "1.58.0", items: [
    { key: "wn_158_1", cmd: "howto" }, { key: "wn_158_2", cmd: "sel-sub" }, { key: "wn_158_3", cmd: "ly-remove-plot" },
    { key: "wn_158_4" }, { key: "wn_158_5", cmd: "plot-add-beside" }, { key: "wn_158_6", cmd: "upg-check" },
    { key: "wn_158_7" }, { key: "wn_158_8" },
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
