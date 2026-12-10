// FI 14: the plot's colours keep their contrast in both themes - a state's word on its lane (4.5:1, WCAG text), the
// limit line, the cursors and the axis (3:1, WCAG graphics); a pale lane is outlined in the light theme instead
import { expect, test } from "vitest";
import { PLOT_THEME } from "./components/chartUtil";
import { inkOn, stateColor } from "./values";

const lum = (hex: string) => {
  const n = parseInt(hex.slice(1), 16);
  const c = [(n >> 16) & 255, (n >> 8) & 255, n & 255].map((x) => { const s = x / 255; return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2];
};
const ratio = (a: string, b: string) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => p - q); return (y + 0.05) / (x + 0.05); };

test("a state's word reads on its lane in both themes", () => {
  for (const theme of ["light", "dark"] as const)
    for (let code = 0; code < 12; code++) { const c = stateColor(code, theme); expect(ratio(c, inkOn(c))).toBeGreaterThanOrEqual(4.5); }
});

test("limit lines, cursors and axes stand out from the plot in both themes", () => {
  for (const theme of ["light", "dark"] as const) {
    const pt = PLOT_THEME[theme];
    for (const c of [pt.danger, pt.amber, pt.axis]) expect(ratio(c, pt.bg)).toBeGreaterThanOrEqual(3);
    expect(ratio(pt.text, pt.bg)).toBeGreaterThanOrEqual(4.5);
  }
});
