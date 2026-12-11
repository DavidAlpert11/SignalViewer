// REV-S4 (b): the Sweeps charts are SVGs of a fixed viewBox scaled to their card, so in a narrow card (a 900 px window,
// the Decide page beside a panel) their words shrank to 5-7 px. This ref keeps the words at their own size: it measures
// the drawn width and sets --sw-k (viewBox width / drawn width) on the SVG; the CSS multiplies the font sizes by it.
// Capped, so a very narrow card still keeps the labels from running into each other.
const MAX_K = 1.8;

export function fitText(svg: SVGSVGElement | null): (() => void) | void {
  if (!svg || typeof ResizeObserver === "undefined") return;
  const put = () => {
    const vw = svg.viewBox.baseVal?.width || 0, w = svg.clientWidth || svg.getBoundingClientRect().width;
    const k = vw > 0 && w > 0 ? Math.min(MAX_K, Math.max(1, vw / w)) : 1;
    svg.style.setProperty("--sw-k", k.toFixed(3));
  };
  put();
  const ro = new ResizeObserver(put);
  ro.observe(svg);
  return () => ro.disconnect();
}
