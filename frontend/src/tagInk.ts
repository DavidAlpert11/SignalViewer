/* R48-F2: the letter on a file's tag is dark or white, whichever reads better on the file's colour (WCAG contrast;
   the better of the two is always at least 4.58:1, so AA 4.5:1 holds for any colour, also one the user picked). */
import type { CSSProperties } from "react";

const DARK = "#000000", LIGHT = "#ffffff";

function lum(hex: string): number | null {
  const m = /^#?([0-9a-f]{6}|[0-9a-f]{3})$/i.exec(hex.trim());
  if (!m) return null;
  const h = m[1].length === 3 ? m[1].replace(/./g, (c) => c + c) : m[1];
  const ch = [0, 2, 4].map((i) => {
    const v = parseInt(h.slice(i, i + 2), 16) / 255;
    return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * ch[0] + 0.7152 * ch[1] + 0.0722 * ch[2];
}

export function contrast(a: string, b: string): number {
  const la = lum(a), lb = lum(b);
  if (la === null || lb === null) return 1;
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

/** the letter colour for a tag of this colour (white when the colour is not a hex we can read: the old look) */
export function tagInk(color: string): string {
  if (lum(color) === null) return LIGHT;
  return contrast(color, DARK) >= contrast(color, LIGHT) ? DARK : LIGHT;
}

/** the style of a `.file-tag`: its colour and the letter's colour */
export function tagStyle(color: string | undefined, extra?: CSSProperties): CSSProperties {
  return { ["--tag" as string]: color, ["--tag-ink" as string]: tagInk(color ?? ""), ...extra };
}
