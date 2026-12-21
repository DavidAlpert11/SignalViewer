/* WP-D2 (owner, 2026-12-21: "should look like the contourf with x-y-z in Recordings"): the Sweeps contour chart's
   own part - which runs it grids. The parameters not on the axes are held at the best set's values (or at values
   chosen in the pane), or left free (every set: each cell the mean of the sets in it). The grid itself is the
   server's from every run of that slice (svcore/plotgrid.py xyz_grid); the drawing is Recordings' (ContourCanvas).
   Pure helpers: Vitest checks them. */
import type { Col, DeskPane } from "./model";
import { fmtValue } from "./scales";
import type { Study } from "./state";
import { activeParams, setColumns } from "./view";
import { bestIndex } from "./best";

/** A parameter held: its value as the column holds it (a code for text), as the server compares it, and as said. */
export interface Held { name: string; value: number; wire: number | string; text: string; chosen: boolean }

/** What a contour pane holds: `held` null - every set (rest "all", or nothing to hold). `best`: the best set's index
 *  (-1: none ranked). `noBest`: rest "best" asked, but no set is ranked and nothing was chosen. */
export interface ContourHold { held: Held[] | null; best: number; noBest: boolean; others: string[] }

const valueText = (c: Col, v: number) => (c.kind === "cat" ? c.labels?.[v] ?? String(v) : fmtValue(v));
const wireOf = (c: Col, v: number): number | string => (c.kind === "cat" ? c.labels?.[v] ?? String(v) : v);

/** The other parameters of a contour pane (not on its axes) and how they are held. */
export function contourHold(study: Study, pane: Pick<DeskPane, "x" | "y" | "rest" | "at">): ContourHold {
  const sets = setColumns(study);
  const others = activeParams(study).filter((p) => p !== pane.x && p !== pane.y && sets.has(p));
  const best = bestIndex(study);
  if (!others.length || pane.rest === "all") return { held: null, best, noBest: false, others };
  const held: Held[] = [];
  for (const name of others) {
    const c = sets.get(name)!;
    const chosen = pane.at?.[name];
    // a chosen value is kept as its text (a code changes when the table does); one no longer in the column is dropped
    const code = chosen === undefined ? undefined : c.kind === "cat" ? c.labels?.indexOf(String(chosen)) ?? -1 : Number(chosen);
    const there = code !== undefined && code >= 0 && c.values.some((v) => v === Math.fround(code));
    const value = there ? Math.fround(code!) : best >= 0 ? c.values[best] : NaN;
    if (!Number.isFinite(value)) continue;
    held.push({ name, value, wire: wireOf(c, value), text: valueText(c, value), chosen: there });
  }
  if (!held.length) return { held: null, best, noBest: best < 0, others };
  return { held, best, noBest: false, others };
}

/** The rows (of the columns on screen: sets or runs) in the slice - each held parameter at its value. */
export function heldMask(cols: Map<string, Col>, n: number, held: Held[] | null): Uint8Array | null {
  if (!held) return null;
  const m = new Uint8Array(n).fill(1);
  for (const h of held) {
    const c = cols.get(h.name);
    if (!c) continue;
    // the runs' columns code text on their own: compared by the text
    const want = c.kind === "cat" ? c.labels?.indexOf(String(h.wire)) ?? -1 : h.value;
    for (let r = 0; r < n; r++) if (m[r] && c.values[r] !== want) m[r] = 0;
  }
  return m;
}

/** The line said above the chart. `t` gives the words (sweeps i18n). */
export function holdNote(t: (k: "swContourHeld" | "swContourHeldBest" | "swContourAllSets" | "swContourNoBest" | "swContourChosen", v?: Record<string, string>) => string,
  h: ContourHold): string {
  if (!h.others.length) return "";
  if (!h.held) return t(h.noBest ? "swContourNoBest" : "swContourAllSets");
  const list = h.held.map((x) => `${x.name} = ${x.text}${x.chosen ? ` (${t("swContourChosen")})` : ""}`).join(", ");
  return t(h.held.some((x) => x.chosen) ? "swContourHeld" : "swContourHeldBest", { list });
}

/** The values a parameter takes in the sets (for its picker), in order. */
export function paramValues(study: Study, name: string): { value: number; text: string }[] {
  const c = setColumns(study).get(name);
  if (!c) return [];
  const vs = [...new Set(Array.from(c.values).filter(Number.isFinite))].sort((a, b) => a - b);
  return vs.map((v) => ({ value: v, text: valueText(c, v) }));
}

/** What the report draws for a contour pane: the three columns, its bands and the slice as the page holds it. */
export function contourReport(study: Study, pane: DeskPane): { x: string; y: string; z: string; levels: number; hold: Record<string, number | string> | null } | null {
  if (!pane.x || !pane.y || !pane.z) return null;
  const h = contourHold(study, pane);
  return { x: pane.x, y: pane.y, z: pane.z, levels: pane.levels ?? 10, hold: h.held ? Object.fromEntries(h.held.map((x) => [x.name, x.wire])) : null };
}
