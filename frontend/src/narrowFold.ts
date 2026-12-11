/* REV-S4 (c): a narrow window (under 1000 px) holds a side panel or the Inspector, not both - with both open the plots
   were left about 200 px wide. Opening one folds the other (UI state only: no Undo), said once with a hint; the
   folded panel comes back when the Inspector closes, if nothing else was opened meanwhile. */
import { translate } from "./i18n";
import { useApp } from "./store";
import type { PanelId } from "./store/types";

export const NARROW = 1000;

export function installNarrowFold() {
  let folded: PanelId | null = null;
  let told = false;
  useApp.subscribe((s, prev) => {
    if (typeof window === "undefined" || window.innerWidth >= NARROW) return;
    const say = () => {
      if (told) return;
      told = true;
      s.toast({ kind: "info", key: "narrowFold", text: translate(s.lang, "narrowFold") });
    };
    if (s.inspectorOpen && !prev.inspectorOpen && s.panel) {
      folded = s.panel;
      useApp.setState({ panel: null });
      say();
    } else if (s.panel && s.panel !== prev.panel && s.inspectorOpen) {
      folded = null;
      useApp.setState({ inspectorOpen: false });
      say();
    } else if (!s.inspectorOpen && prev.inspectorOpen && folded && !s.panel) {
      const back = folded;
      folded = null;
      useApp.setState({ panel: back });
    }
  });
}
