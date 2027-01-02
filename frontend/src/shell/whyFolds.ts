import { useSyncExternalStore } from "react";
import { useApp } from "../store";

const NARROW = "(max-width: 1199px)";
const onWidth = (f: () => void) => { const m = window.matchMedia?.(NARROW); m?.addEventListener("change", f); return () => m?.removeEventListener("change", f); };
/** The picture of *Why did this jump here?* stands and the window is narrow: the side panel is folded under it, as it is, and comes back with the plots. */
export function useWhyFolds(): boolean {
  const why = useApp((s) => !!s.why);
  const narrow = useSyncExternalStore(onWidth, () => !!window.matchMedia?.(NARROW).matches);
  return why && narrow;
}
