/* A Sweeps chart pane as a picture (PNG) or a page of its own - a pane's ⋯ and the Export dialog (TB5). Out of
   Desk.tsx so that file exports components only. */
/** A chart's drawing with the colours it has on screen baked in (a copy needs no stylesheet). */
function bakedSvg(g: SVGSVGElement): SVGSVGElement {
  const copy = g.cloneNode(true) as SVGSVGElement;
  const src = [g, ...g.querySelectorAll("*")], dst = [copy, ...copy.querySelectorAll("*")];
  src.forEach((e, i) => {
    const cs = getComputedStyle(e), d = dst[i] as SVGElement;
    for (const k of ["fill", "stroke", "stroke-width", "stroke-dasharray", "opacity", "font-size", "font-family", "font-weight", "text-anchor"]) d.style.setProperty(k, cs.getPropertyValue(k));
  });
  const r = g.getBoundingClientRect();
  copy.setAttribute("width", String(r.width)); copy.setAttribute("height", String(r.height));
  if (!copy.getAttribute("viewBox")) copy.setAttribute("viewBox", `0 0 ${r.width} ${r.height}`);
  copy.setAttribute("xmlns", "http://www.w3.org/2000/svg");
  return copy;
}
/** the chart's drawing: its largest canvas or SVG */
function mainDrawing(el: HTMLElement): HTMLCanvasElement | SVGSVGElement | null {
  const area = (e: Element) => { const r = e.getBoundingClientRect(); return r.width * r.height; };
  const c = [...el.querySelectorAll("canvas")].sort((a, b) => area(b) - area(a))[0];
  const g = [...el.querySelectorAll("svg")].filter((x) => x.getBoundingClientRect().width > 60).sort((a, b) => area(b) - area(a))[0];
  return c && (!g || area(c) >= area(g)) ? c : g ?? null;
}
import { drawn } from "../i18n/drawn";
const pageBg = () => getComputedStyle(document.body).backgroundColor || "#fff";

/** A chart as a PNG - `scale` times its pixels on screen (2: for a report). A drawn chart (SVG) is
 *  drawn again at that size; a canvas is scaled up. */
export async function paneImage(el: HTMLElement, scale = 1): Promise<string | null> {
  const d = mainDrawing(el);
  if (!d) return null;
  const r = d.getBoundingClientRect(), k = Math.max(1, scale) * (window.devicePixelRatio || 1);
  const cv = document.createElement("canvas");
  cv.width = Math.round(r.width * k); cv.height = Math.round(r.height * k);
  const ctx = cv.getContext("2d")!;
  ctx.fillStyle = pageBg(); ctx.fillRect(0, 0, cv.width, cv.height);
  if (d instanceof HTMLCanvasElement) {
    if (scale <= 1) return d.toDataURL("image/png");
    ctx.imageSmoothingQuality = "high";
    ctx.drawImage(d, 0, 0, cv.width, cv.height);
  } else {
    const img = new Image();
    img.src = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(new XMLSerializer().serializeToString(bakedSvg(d)));
    await img.decode();
    ctx.drawImage(img, 0, 0, cv.width, cv.height);
  }
  return cv.toDataURL("image/png");
}

/** A chart as a page of its own: the drawing itself (SVG - sharp at any zoom), or a sharp picture
 *  of a canvas chart; its title and when it was made. */
export async function paneHtml(el: HTMLElement, title: string): Promise<string | null> {
  const d = mainDrawing(el);
  if (!d) return null;
  const body = d instanceof HTMLCanvasElement ? `<img alt="" style="max-width:100%" src="${await paneImage(el, 2)}">`
    : new XMLSerializer().serializeToString(bakedSvg(d)).replace(/ width="[^"]*" height="[^"]*"/, ' style="width:100%;height:auto"');
  const esc = (x: string) => x.replace(/&/g, "&amp;").replace(/</g, "&lt;");
  return `<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>${esc(title)}</title>
<style>body{margin:24px;font-family:system-ui,sans-serif;background:${pageBg()};color:${getComputedStyle(document.body).color}}main{max-width:1100px;margin:auto}</style></head>
<body><main><h1 style="font-size:1.2rem">${esc(drawn(title))}</h1>${body}<p style="opacity:.6;font-size:.8rem">${esc(new Date().toLocaleString())} · Signal Viewer</p></main></body></html>`;
}
