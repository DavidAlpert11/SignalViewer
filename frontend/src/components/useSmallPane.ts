import { useEffect, useState, type RefObject } from "react";

/* R48-E1: on a small map pane the docks' cards (data box, track keys, relation, flight display) would cover the
   camera bar and the map itself. "Small" is measured on the pane, not the window. Each card then collapses to
   one line that opens on click - one at a time - so every value stays reachable and nothing lies over the bar. */
const SMALL_PANE = { w: 560, h: 320 };

export function useSmallPane(ref: RefObject<HTMLElement | null>): boolean {
  const [small, setSmall] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const measure = () => { const r = el.getBoundingClientRect(); setSmall(r.width < SMALL_PANE.w || r.height < SMALL_PANE.h); };
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, [ref]);
  return small;
}
