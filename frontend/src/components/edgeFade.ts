/* LK-1: a row that scrolls sideways without a scrollbar (the tabs of the stage bar, Settings' sections) says where it
   goes on: `data-clip` = "l" / "r" / "lr" on the scroller while something is cut at that edge, and index.css fades that
   edge. Physical sides, read from the children - the same in Hebrew. */
import { useEffect, type RefObject } from "react";

export function clipOf(box: { left: number; right: number }, first?: { left: number; right: number }, last?: { left: number; right: number }): "" | "l" | "r" | "lr" {
  if (!first || !last) return "";
  const lo = Math.min(first.left, last.left), hi = Math.max(first.right, last.right);
  return `${lo < box.left - 1 ? "l" : ""}${hi > box.right + 1 ? "r" : ""}` as "" | "l" | "r" | "lr";
}

export function useEdgeFade(ref: RefObject<HTMLElement | null>, dep: unknown) {
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const check = () => {
      const clip = clipOf(el.getBoundingClientRect(), el.firstElementChild?.getBoundingClientRect(), el.lastElementChild?.getBoundingClientRect());
      if (clip) el.dataset.clip = clip; else delete el.dataset.clip;
    };
    check();
    el.addEventListener("scroll", check, { passive: true });
    const ro = new ResizeObserver(check);
    ro.observe(el);
    return () => { el.removeEventListener("scroll", check); ro.disconnect(); };
  }, [ref, dep]);
}
