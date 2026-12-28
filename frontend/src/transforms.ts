import { api, type OperationStep as Step, type RunInfo, type SignalTransform } from "./api";
import { useApp } from "./store";
import { translate } from "./i18n";
import { canCarry, sameElsewhere, withEditPeers } from "./peers";
import { forOthers } from "./madeMessage";
import { signalUnit } from "./units";
import { displayX } from "./xRefs";

/** Human-readable form of a change made on a signal: "y = 2·abs(x) + 1, t + 0.5". */
export function describeTransform(tf?: SignalTransform | null): string {
  if (!tf) return "";
  let f = displayX(tf.expr || "x", useApp.getState().runs);     // Q90: {@id:Name} as {file:Name}
  if (tf.scale !== undefined && tf.scale !== 1) f = `${tf.scale}·${wrap(f)}`;
  if (tf.offset) f += tf.offset > 0 ? ` + ${tf.offset}` : ` − ${-tf.offset}`;
  return `y = ${f}` + (tf.dt ? `,  t ${tf.dt > 0 ? "+" : "−"} ${Math.abs(tf.dt)}` : "") + (tf.unit ? `  [${tf.unit}]` : "");
}

/** DRV-1: a change made on one file's signals, offered for the same signals of the other files (with Link operations on they
 *  have it already). `ok`: where it can be made; `run` makes it there, as this one was made;
 *  `offer` false: this is that press. */
function forTheRest(offer: boolean, ids: string[], ok: (there: RunInfo["signals"][number], of: string) => boolean, run: (ids: string[]) => Promise<unknown>) {
  const st = useApp.getState(), rest = st.linkEdits || !offer ? null : sameElsewhere(st.runs, ids, ok);
  return rest?.ids.length ? { ms: 15000, action2: { label: forOthers(rest.files.length), run: () => { run(rest.ids).catch((e) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) })); } } } : {};
}
/** The made signals computed from one of `ids` whose unit shown is another one now. */
function unitDependents(before: RunInfo[], after: RunInfo[], ids: string[]): string[] {
  const turned = ids.filter((id) => (signalUnit(before, id) ?? "") !== (signalUnit(after, id) ?? ""));
  return (after.find((r) => r.format === "derived")?.signals ?? []).filter((d) => d.sources?.some((x) => turned.includes(x))).map((d) => d.name);
}
/** Apply (or clear with null) the same change on many signals; one toast offers Undo. */
export async function applyTransform(ids: string[], tf: SignalTransform | null, offer = true) {
  ids = withEditPeers(ids);                                   // Link operations: the other files too
  const st = useApp.getState();
  const L = st.lang;
  const r = await api.setTransforms(ids, tf);
  const bump = (runs: typeof r.runs) => useApp.setState({ runs, dataVersion: useApp.getState().dataVersion + 1 });
  bump(r.runs);
  st.toast({
    kind: "info", text: translate(L, tf ? "tfApplied" : "tfRemoved", { n: ids.length })
      // NC2-A: what was made from it is computed again from the new unit, under the name (and the unit) it had
      + ((made) => (made.length ? " " + translate(L, "tfMadeFollow", { list: made.slice(0, 4).join(", ") + (made.length > 4 ? "…" : "") }) : ""))(unitDependents(st.runs, r.runs, ids)),
    ...(unitDependents(st.runs, r.runs, ids).length ? { ms: 15000 } : {}),
    ...forTheRest(offer, ids, (x) => (tf ? canCarry(r.runs, tf, x.id) && !sameChange(x.transform, tf) : !!x.transform), (there) => applyTransform(there, tf, false)),
    action: { label: translate(L, "undo"), run: async () => bump((await api.setTransformSpecs(r.previous)).runs) },
  });
}

/* ------------------------------------------------------------------------
   Editing a signal in place, step by step. Each step applies to the result of
   the previous ones ("abs" then "smooth" = smooth(abs(x))), and the whole stack
   stays ONE change on the signal, shown by its ƒ mark.
------------------------------------------------------------------------- */
const SIMPLE = /^(?:[\w.[\]]+|\w+\((?:[^()]|\([^()]*\))*\))$/;      // a name, or one function call
const wrap = (e: string) => (SIMPLE.test(e) ? e : `(${e})`);

/** Replace every x in `expr` by `inner`, with parentheses only where they are needed. */
function substitute(expr: string, inner: string): string {
  return expr.replace(/\bx\b/g, (_m, at: number) => {
    const before = expr.slice(0, at).trimEnd().slice(-1), after = expr.slice(at + 1).trimStart()[0];
    const wholeArgument = (before === "(" || before === ",") && (after === ")" || after === ",");
    return wholeArgument ? inner : wrap(inner);
  });
}

/** prev, then step  ->  one transform. */
function composeTransform(prev: SignalTransform | undefined | null, step: Step): SignalTransform {
  const k1 = prev?.scale ?? 1, c1 = prev?.offset ?? 0, dt = (prev?.dt ?? 0) + (step.dt ?? 0);
  if (step.expr) {
    let inner = prev?.expr || "x";
    if (k1 !== 1) inner = `${k1}*${wrap(inner)}`;
    if (c1) inner = `${inner} ${c1 > 0 ? "+" : "-"} ${Math.abs(c1)}`;
    return { expr: inner === "x" ? step.expr : substitute(step.expr, inner), scale: step.scale ?? 1, offset: step.offset ?? 0, dt,
      ...(step.unit ?? prev?.unit ? { unit: step.unit ?? prev?.unit } : {}) };
  }
  const k2 = step.scale ?? 1, c2 = step.offset ?? 0;
  // a unit conversion names the new unit; any other step keeps the one there was
  return { expr: prev?.expr, scale: k1 * k2, offset: k2 * c1 + c2, dt, ...(step.unit ?? prev?.unit ? { unit: step.unit ?? prev?.unit } : {}) };
}

/** Two changes that do the same (the steps they were made of are only how they are listed). */
export const sameChange = (a?: SignalTransform | null, b?: SignalTransform | null): boolean => {
  const key = (t?: SignalTransform | null) => (t ? JSON.stringify([t.expr || "x", t.scale ?? 1, t.offset ?? 0, t.dt ?? 0, t.unit ?? ""]) : "");
  return key(a) === key(b);
};

export async function setSpecs(specs: Record<string, SignalTransform | null>, message: string, more: object = {}) {
  const st = useApp.getState();
  const r = await api.setTransformSpecs(specs);
  const bump = (runs: typeof r.runs) => useApp.setState({ runs, dataVersion: useApp.getState().dataVersion + 1 });
  bump(r.runs);
  st.toast({ kind: "info", text: message, ...more,
    action: { label: translate(st.lang, "undo"), run: async () => bump((await api.setTransformSpecs(r.previous)).runs) } });
}

/** Edit many signals in place with the same step. IV1: a derived signal too - the step goes on top of its recipe
 *  (the backend applies it after the recipe is computed), never a copy. */
export async function editInPlace(ids: string[], step: Step, offer = true) {
  const st = useApp.getState();
  const all = st.runs.flatMap((r) => r.signals);
  const targets = withEditPeers(ids);                                 // each composes on its own edit
  const specs = Object.fromEntries(targets.map((id) => {
    const prev = all.find((s) => s.id === id)?.transform;
    // MR9: the steps kept beside the result (the legend's ƒ lists them; Remove the last step goes back one)
    return [id, { ...composeTransform(prev, step), steps: [...stepsOf(prev), step] } as SignalTransform];
  }));
  if (!targets.length) return;
  await setSpecs(specs, translate(st.lang, "tfApplied", { n: targets.length }), forTheRest(offer, targets, (x) => canCarry(st.runs, step, x.id), (there) => editInPlace(there, step, false)));
}

/* ---- MR9: the steps of a change (fxActions.ts: the legend's ƒ, the file list and the Inspector) ---------------- */
type WithSteps = SignalTransform & { steps?: Step[] };

/** The steps a change was made of, in order; a change saved without them (older sessions, the Change dialog) is one. */
export function stepsOf(tf?: SignalTransform | null): Step[] {
  if (!tf) return [];
  const { steps, ...one } = tf as WithSteps;
  return steps?.length ? steps : [one];
}

/** The change without its last step (null: back to the original). */
export function withoutLastStep(tf?: SignalTransform | null): SignalTransform | null {
  const steps = stepsOf(tf).slice(0, -1);
  if (!steps.length) return null;
  const out = steps.reduce<SignalTransform | null>((acc, s) => composeTransform(acc, s), null)!;
  return steps.length > 1 ? { ...out, steps } as SignalTransform : out;
}

/** A step in a few characters: ×57.3, −3, abs(x), t + 0.5, [deg]. */
export function shortStep(s: Step): string {
  const parts: string[] = [];
  if (s.expr && s.expr !== "x") parts.push(displayX(s.expr, useApp.getState().runs));
  if (s.scale !== undefined && s.scale !== 1) parts.push(`×${s.scale}`);
  if (s.offset) parts.push(s.offset > 0 ? `+${s.offset}` : `−${-s.offset}`);
  if (s.dt) parts.push(`t ${s.dt > 0 ? "+" : "−"} ${Math.abs(s.dt)}`);
  if (s.unit) parts.push(`[${s.unit}]`);
  return parts.join(" ");
}

/** A change's steps in one short line ("×57.3, −3…"), for a menu's title. */
export function shortTransform(tf?: SignalTransform | null, max = 32): string {
  const text = stepsOf(tf).map(shortStep).filter(Boolean).join(", ");
  return text.length > max ? text.slice(0, max - 1).trimEnd() + "…" : text;
}

/** The steps one per line, numbered when there are several (the ƒ mark's tooltip). */
export function describeSteps(tf?: SignalTransform | null): string[] {
  const steps = stepsOf(tf);
  if (steps.length < 2) return tf ? [describeTransform(steps[0] ?? tf)] : [];
  return steps.map((s, i) => `${i + 1}. ${describeTransform(s)}`);
}

/** Remove the last step of each signal's change (one Undo for all of them). */
export async function removeLastStep(ids: string[], offer = true) {
  const st = useApp.getState();
  const all = st.runs.flatMap((r) => r.signals);
  const targets = withEditPeers(ids).filter((id) => all.find((s) => s.id === id)?.transform);
  if (!targets.length) return;
  await setSpecs(Object.fromEntries(targets.map((id) => [id, withoutLastStep(all.find((s) => s.id === id)?.transform)])),
    translate(st.lang, "mrfStepRemoved", { n: targets.length }),
    // (there too the last step is the one that was removed here)
    forTheRest(offer, targets, (x, of) => sameChange(x.transform, all.find((s) => s.id === of)?.transform), (there) => removeLastStep(there, false)));
}

/** Back to the original: every step of each signal's change removed (one Undo for all of them). */
export async function backToOriginal(ids: string[], offer = true) {
  const st = useApp.getState();
  const all = st.runs.flatMap((r) => r.signals);
  const targets = withEditPeers(ids).filter((id) => all.find((s) => s.id === id)?.transform);
  if (!targets.length) return;
  await setSpecs(Object.fromEntries(targets.map((id) => [id, null])), translate(st.lang, "tfRemoved", { n: targets.length }), forTheRest(offer, targets, (x) => !!x.transform, (there) => backToOriginal(there, false)));
}

/** One action: every in-place edit removed (Undo brings them all back). */
export async function clearAllEdits() {
  const st = useApp.getState();
  const ids = st.runs.flatMap((r) => r.signals.filter((s) => s.transform).map((s) => s.id));
  if (!ids.length) return;
  await setSpecs(Object.fromEntries(ids.map((id) => [id, null])), translate(st.lang, "tfRemoved", { n: ids.length }));
}

