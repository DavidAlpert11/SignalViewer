/* SX4: a new column from a formula, asked from another place than Table tools (a column's axis menu): the formula
   to start from is left here and Table tools takes it when it opens - one editor (DerivedEditor), two entry points. */
export interface FormulaPreset { name: string; expr: string }

let pending: FormulaPreset | null = null;
export const leavePreset = (p: FormulaPreset) => { pending = p; };
export const takePreset = (): FormulaPreset | null => { const p = pending; pending = null; return p; };

const IDENT = /^[A-Za-z_][A-Za-z0-9_]*$/;
/** a column as a formula names it (col("a b") when it is not a plain name) */
const ref = (c: string) => (IDENT.test(c) ? c : `col("${c}")`);
const base = (c: string) => c.replace(/[^A-Za-z0-9_]+/g, "_").replace(/^_+|_+$/g, "") || "col";

/** The one-click transforms of a column: each makes a new column (the raw one is never overwritten). */
export const TRANSFORMS = ["scale", "offset", "deg2rad", "rad2deg", "abs", "sin", "cos", "wrap180", "wrappi"] as const;
type Transform = (typeof TRANSFORMS)[number];
export function transform(c: string, k: Transform): FormulaPreset {
  const r = ref(c), b = base(c);
  switch (k) {
    case "scale": return { name: `${b}_scaled`, expr: `${r} * 1` };
    case "offset": return { name: `${b}_offset`, expr: `${r} + 0` };
    case "deg2rad": return { name: `${b}_rad`, expr: `deg2rad(${r})` };
    case "rad2deg": return { name: `${b}_deg`, expr: `rad2deg(${r})` };
    case "wrap180": return { name: `${b}_wrap180`, expr: `wrap180(${r})` };
    case "wrappi": return { name: `${b}_wrappi`, expr: `wrappi(${r})` };
    default: return { name: `${b}_${k}`, expr: `${k}(${r})` };
  }
}

/** mean / min / max / sum of several columns: the formula filled in. */
export const OF_SEVERAL = ["mean", "min", "max", "sum"] as const;
export function ofSeveral(op: (typeof OF_SEVERAL)[number], cols: string[]): FormulaPreset {
  return { name: `${op}_${cols.map(base).join("_")}`.slice(0, 60), expr: `${op}(${cols.map(ref).join(", ")})` };
}

/** From a column's menu: Columns step, Table tools open with a formula on that column to start from. */
export async function formulaFrom(column: string): Promise<void> {
  const { useSweeps } = await import("./state");
  leavePreset({ name: `${base(column)}_new`, expr: ref(column) });
  useSweeps.setState({ columnsPart: "tools" });
  useSweeps.getState().setView({ step: "roles" });
}
