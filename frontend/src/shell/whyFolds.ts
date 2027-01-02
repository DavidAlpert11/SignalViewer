import { useSyncExternalStore } from "react";
import { shownPanel } from "../components/rail";
import { useApp, type PanelId } from "../store";

const NARROW = "(max-width: 1199px)";
const onWidth = (f: () => void) => { const m = window.matchMedia?.(NARROW); m?.addEventListener("change", f); return () => m?.removeEventListener("change", f); };
/** The picture of *Why did this jump here?* stands and the window is narrow: the side panel is folded under it, as it is, and comes back with the plots. */
export function useWhyFolds(): boolean {
  const why = useApp((s) => !!s.why);
  const narrow = useSyncExternalStore(onWidth, () => !!window.matchMedia?.(NARROW).matches);
  return why && narrow;
}

/** A panel's button or key: it opens, and a second press closes it (the one that is shown: with no file open the chosen one is not). One that is folded under the picture is not seen: the press brings it, and leaves the picture. */
export function pressPanel(id: PanelId): void {
  const st = useApp.getState(), folded = !!st.why && !!window.matchMedia?.(NARROW).matches;
  useApp.setState({ panel: shownPanel(st, st.runs.some((r) => r.format !== "derived")) === id && !folded ? null : id, panelChosen: true, ...(folded ? { why: null } : {}) });
}
