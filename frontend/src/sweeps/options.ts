/* SX3 (owner, 2026-12-13): design choices nested to any depth - an option column, under each of its values the
   parameters that exist only there and further options (`controller: PID (kp, filter_type: A (fa) / B (fb)) / LQR (q)`).
   The tree is the question's `options` (a table) and the study file's top-level `options`; the server answers it
   branch by branch (backend/svcore/sweep/options.py). Pure helpers - the Columns editor and Results draw them. */

export interface OptionValue { params?: string[]; options?: OptionNode }
export interface OptionNode { column: string; values: Record<string, OptionValue> }
/** a place in the tree: the values taken from the root down ([["controller", "PID"]]) */
export type OptionPath = [string, string][];

/** Every option column of the tree, from the root down. */
export function optionColumns(tree?: OptionNode | null): string[] {
  if (!tree) return [];
  return [tree.column, ...Object.values(tree.values).flatMap((v) => optionColumns(v.options))];
}

/** Every parameter that belongs under some value. */
export function ownedColumns(tree?: OptionNode | null): string[] {
  if (!tree) return [];
  return [...new Set(Object.values(tree.values).flatMap((v) => [...(v.params ?? []), ...ownedColumns(v.options)]))];
}

/** Where an option column sits: the path of the value it hangs under ([] = the root), or null when not in the tree. */
export function placeOf(tree: OptionNode | null | undefined, column: string, path: OptionPath = []): OptionPath | null {
  if (!tree) return null;
  if (tree.column === column) return path;
  for (const [v, sub] of Object.entries(tree.values)) {
    const p = placeOf(sub.options, column, [...path, [tree.column, v]]);
    if (p) return p;
  }
  return null;
}

/** The tree with one value's entry changed (a copy - the question is never edited in place). */
function editAt(tree: OptionNode, path: OptionPath, f: (v: OptionValue) => OptionValue): OptionNode {
  const [[col, v], ...rest] = path;
  if (col !== tree.column || !(v in tree.values)) return tree;
  const cur = tree.values[v];
  const next = rest.length ? { ...cur, options: cur.options ? editAt(cur.options, rest, f) : cur.options } : f(cur);
  return { ...tree, values: { ...tree.values, [v]: next } };
}

const valueKey = (v: string | number) => (typeof v === "number" && Number.isInteger(v) ? String(v) : String(v));

/** A column made an option: the root when there is no tree, else under `under` (a value's path); its values as keys. */
export function addOption(tree: OptionNode | null | undefined, column: string, values: (string | number)[],
  under: OptionPath = []): OptionNode {
  const node: OptionNode = { column, values: Object.fromEntries(values.map((v) => [valueKey(v), { params: [] }])) };
  if (!tree) return node;
  if (placeOf(tree, column)) return tree;
  if (!under.length) return tree;          // one root: a further option hangs under a value (the editor asks which)
  return editAt(tree, under, (v) => ({ ...v, options: node }));
}

/** An option column out of the tree (its values' parameters become shared again); the root out = no tree. */
export function removeOption(tree: OptionNode | null | undefined, column: string): OptionNode | undefined {
  if (!tree || tree.column === column) return undefined;
  const values = Object.fromEntries(Object.entries(tree.values).map(([v, sub]) => {
    const inner = removeOption(sub.options, column);
    const next: OptionValue = { ...sub };
    if (inner) next.options = inner; else delete next.options;
    return [v, next];
  }));
  return { ...tree, values };
}

/** A parameter put under a value (on) or taken from it (off). */
export function setOwned(tree: OptionNode, path: OptionPath, param: string, on: boolean): OptionNode {
  return editAt(tree, path, (v) => {
    const ps = (v.params ?? []).filter((p) => p !== param);
    return { ...v, params: on ? [...ps, param] : ps };
  });
}

/** Every branch: its path down to a value with no option under it. */
export function branches(tree?: OptionNode | null, path: OptionPath = []): OptionPath[] {
  if (!tree) return [];
  return Object.entries(tree.values).flatMap(([v, sub]) => {
    const p: OptionPath = [...path, [tree.column, v]];
    return sub.options ? branches(sub.options, p) : [p];
  });
}

/** A branch in words: `controller=PID / filter_type=B` (the server's label). */
export const pathLabel = (p: { column: string; value: string }[] | OptionPath) =>
  p.map((x) => (Array.isArray(x) ? `${x[0]}=${x[1]}` : `${x.column}=${x.value}`)).join(" / ");

/** The tree in one line: `controller: PID (kp, filter_type: A (fa) / B (fb)) / LQR (q)`. */
export function treeText(tree?: OptionNode | null, said: (column: string, value?: string) => string = (c, v) => v ?? c): string {
  if (!tree) return "";
  const vals = Object.entries(tree.values).map(([v, sub]) => {
    const inner = [...(sub.params ?? []), ...(sub.options ? [treeText(sub.options, said)] : [])];
    return inner.length ? `${said(tree.column, v)} (${inner.join(", ")})` : said(tree.column, v);
  });
  return `${said(tree.column)}: ${vals.join(" / ")}`;
}

/** The tree with only the columns a table has (a renamed or dropped column leaves it; an option without its column
 *  goes with what is under it). */
export function prune(tree: OptionNode | null | undefined, has: (c: string) => boolean): OptionNode | undefined {
  if (!tree || !has(tree.column)) return undefined;
  return { ...tree, values: Object.fromEntries(Object.entries(tree.values).map(([v, sub]) => {
    const next: OptionValue = { params: (sub.params ?? []).filter(has) };
    const inner = prune(sub.options, has);
    if (inner) next.options = inner;
    return [v, next];
  })) };
}

/** The server's answer for the tree (svcore/sweep/options.py answer_tree). */
export interface OptionSet { params: Record<string, string | number | null>; goal: number | null; /** several goals: each one's number */ goals?: { column: string; value: number | null }[]; holds: boolean;
  conditions: { ok: boolean; worst: number | null; margin: number | null; norm: number | null }[]; binding: number | null; branch?: string;
  /** what is not taken into account, and where this one was measured by it */ left?: { column: string; at: (string | number)[] }[] }
export interface OptionTreeNode {
  path: { column: string; value: string }[]; label: string; column: string; value: string; own: string[];
  runs: number; sets: number; holding: number; best: OptionSet | null; closest: OptionSet | null;
  /** measured in some scenarios only: the best in each, ★ the best of the choices there */
  each?: { at: Record<string, string | number>; sets: number; holding: number; goal: number | null; /** several goals: each one's number */ goals?: { column: string; value: number | null }[]; params: Record<string, string | number | null> | null; star?: boolean }[] | null;
  /** measured at another value of what is not taken into account than the best: what it costs cannot be told */ apart?: boolean;
  price?: number | null; pricePct?: number | null; isBest?: boolean; why?: string;
  top?: OptionSet[]; option?: string; children?: OptionTreeNode[]; bestChild?: string | null;
}
export interface OptionTreeAnswer {
  /** the inputs that are "not used" */ unused?: string[]; /** no best over all of them: each was measured in some scenarios only */ where?: boolean;
  kind: "tree"; option: string; children: OptionTreeNode[]; goal: { column: string; direction: "max" | "min" };
  /** several goals: ranked by all of them */ goals?: string[]; conditions: string[]; best: OptionSet | null; bestChild: string | null; bestLeaf: string | null; leaves: number; runs: number;
}

/** Every node of the tree as a branch's label: each value and each path below it (`controller=PID`,
 *  `controller=PID / filter_type=A`, ...) - what a condition may be limited to. */
export function nodeLabels(tree?: OptionNode | null, path: OptionPath = []): string[] {
  if (!tree) return [];
  return Object.entries(tree.values).flatMap(([v, sub]) => {
    const p: OptionPath = [...path, [tree.column, v]];
    return [pathLabel(p), ...nodeLabels(sub.options, p)];
  });
}
