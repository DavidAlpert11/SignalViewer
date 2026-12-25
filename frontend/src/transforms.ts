import { api, type SignalTransform } from "./api";
import { useApp } from "./store";
import { translate } from "./i18n";
import { withEditPeers } from "./peers";
import { displayX } from "./xRefs";
import { confirmAsk } from "./components/Overlays";

/** Human-readable form of a change made on a signal: "y = 2·abs(x) + 1, t + 0.5". */
export function describeTransform(tf?: SignalTransform | null): string {
  if (!tf) return "";
  let f = displayX(tf.expr || "x", useApp.getState().runs);     // Q90: {@id:Name} as {file:Name}
  if (tf.scale !== undefined && tf.scale !== 1) f = `${tf.scale}·${wrap(f)}`;
  if (tf.offset) f += tf.offset > 0 ? ` + ${tf.offset}` : ` − ${-tf.offset}`;
  return `y = ${f}` + (tf.dt ? `,  t ${tf.dt > 0 ? "+" : "−"} ${Math.abs(tf.dt)}` : "") + (tf.unit ? `  [${tf.unit}]` : "");
}

/** Apply (or clear with null) the same change on many signals; one toast offers Undo. */
export async function applyTransform(ids: string[], tf: SignalTransform | null) {
  ids = withEditPeers(ids);                                   // Link operations: the other files too
  const st = useApp.getState();
  const L = st.lang;
  const r = await api.setTransforms(ids, tf);
  const bump = (runs: typeof r.runs) => useApp.setState({ runs, dataVersion: useApp.getState().dataVersion + 1 });
  bump(r.runs);
  st.toast({
    kind: "info", text: translate(L, tf ? "tfApplied" : "tfRemoved", { n: ids.length }),
    action: { label: translate(L, "undo"), run: async () => bump((await api.setTransformSpecs(r.previous)).runs) },
  });
}

/* ------------------------------------------------------------------------
   Editing a signal in place, step by step. Each step applies to the result of
   the previous ones ("abs" then "smooth" = smooth(abs(x))), and the whole stack
   stays ONE change on the signal, shown by its ƒ mark.
------------------------------------------------------------------------- */
interface Step { expr?: string; scale?: number; offset?: number; dt?: number; unit?: string }

/** Analysis operation -> an in-place step (every one-signal operation has one). */
export function opToStep(op: string, p: { seconds?: number; cutoff?: number; gain?: number; bias?: number; expr?: string; hz?: number;
  shift?: number; f1?: number; f2?: number; rad?: boolean }): Step | null {
  const sec = p.seconds && p.seconds > 0 ? p.seconds : 0.1, fc = p.cutoff ?? 10;     // 26.A3: windows in seconds
  switch (op) {
    // hz: of the updates at that rate (a slower signal logged fast)
    case "derivative": return { expr: p.hz ? `deriv(x, ${p.hz})` : "deriv(x)" };
    case "integral": return { expr: p.hz ? `integ(x, ${p.hz})` : "integ(x)" };
    case "abs": return { expr: "abs(x)" };
    case "negate": return { expr: "-x" };
    case "normalize": return { expr: "norm01(x)" };
    case "smooth": return { expr: `smooth_s(x, ${sec})` };
    case "rms": return { expr: `sqrt(smooth_s(x*x, ${sec}))` };
    case "lowpass": return { expr: `lowpass(x, ${fc})` };
    case "highpass": return { expr: `highpass(x, ${fc})` };
    case "affine": return { scale: p.gain ?? 1, offset: p.bias ?? 0 };
    case "exprx": return p.expr?.trim() ? { expr: p.expr.trim() } : null;     // the user's own f(x), e.g. x*8, sin(x)
    // ANC C2: the formula functions most used on one signal (svcore/sigfuncs.py); a time shift is the change's own dt
    case "shift": return p.shift ? { dt: p.shift } : null;
    case "wrap360": return { expr: p.rad ? "x - 2*pi*floor(x/(2*pi))" : "wrap360(x)" };
    case "wrap180": return { expr: p.rad ? "x - 2*pi*floor((x + pi)/(2*pi))" : "wrap180(x)" };
    case "todeg": return { scale: 180 / Math.PI, unit: "deg" };
    case "torad": return { scale: Math.PI / 180, unit: "rad" };
    case "unwrap": return { expr: p.rad ? "unwrap(x, 2*pi)" : "unwrap(x)" };
    case "demean": return { expr: "demean(x)" };
    case "detrend": return { expr: "detrend(x)" };
    case "envelope": return { expr: "envelope(x)" };
    case "bandpass": return { expr: `bandpass(x, ${p.f1 ?? 1}, ${p.f2 ?? 10})` };
    case "movstd": return { expr: `movstd(x, ${sec})` };
    default: return null;
  }
}

/** ANC C2: the One-signal operations that are formula functions - a NEW signal of them is the formula in x
 *  (shift: shift(x, s), the values moved later on the same samples). */
export const FX_ONE_OPS = new Set(["shift", "unwrap", "demean", "detrend", "envelope", "bandpass", "movstd", "wrap360", "wrap180", "todeg", "torad"]);
export function opFormula(op: string, p: Parameters<typeof opToStep>[1]): string | null {
  if (op === "shift") return p.shift ? `shift(x, ${p.shift})` : null;
  if (op === "todeg" || op === "torad") return op === "todeg" ? "deg(x)" : "rad(x)";
  return FX_ONE_OPS.has(op) ? opToStep(op, p)?.expr ?? null : null;
}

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

async function setSpecs(specs: Record<string, SignalTransform | null>, message: string) {
  const st = useApp.getState();
  const r = await api.setTransformSpecs(specs);
  const bump = (runs: typeof r.runs) => useApp.setState({ runs, dataVersion: useApp.getState().dataVersion + 1 });
  bump(r.runs);
  st.toast({ kind: "info", text: message,
    action: { label: translate(st.lang, "undo"), run: async () => bump((await api.setTransformSpecs(r.previous)).runs) } });
}

/** Edit many signals in place with the same step. IV1: a derived signal too - the step goes on top of its recipe
 *  (the backend applies it after the recipe is computed), never a copy. */
export async function editInPlace(ids: string[], step: Step) {
  const st = useApp.getState();
  const all = st.runs.flatMap((r) => r.signals);
  const targets = withEditPeers(ids);                                 // each composes on its own edit
  const specs = Object.fromEntries(targets.map((id) => {
    const prev = all.find((s) => s.id === id)?.transform;
    // MR9: the steps kept beside the result (the legend's ƒ lists them; Remove the last step goes back one)
    return [id, { ...composeTransform(prev, step), steps: [...stepsOf(prev), step] } as SignalTransform];
  }));
  if (!targets.length) return;
  await setSpecs(specs, translate(st.lang, "tfApplied", { n: targets.length }));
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
export async function removeLastStep(ids: string[]) {
  const st = useApp.getState();
  const all = st.runs.flatMap((r) => r.signals);
  const targets = withEditPeers(ids).filter((id) => all.find((s) => s.id === id)?.transform);
  if (!targets.length) return;
  await setSpecs(Object.fromEntries(targets.map((id) => [id, withoutLastStep(all.find((s) => s.id === id)?.transform)])),
    translate(st.lang, "mrfStepRemoved", { n: targets.length }));
}

/** Back to the original: every step of each signal's change removed (one Undo for all of them). */
export async function backToOriginal(ids: string[]) {
  const st = useApp.getState();
  const all = st.runs.flatMap((r) => r.signals);
  const targets = withEditPeers(ids).filter((id) => all.find((s) => s.id === id)?.transform);
  if (!targets.length) return;
  await setSpecs(Object.fromEntries(targets.map((id) => [id, null])), translate(st.lang, "tfRemoved", { n: targets.length }));
}

/** One action: every in-place edit removed (Undo brings them all back). */
export async function clearAllEdits() {
  const st = useApp.getState();
  const ids = st.runs.flatMap((r) => r.signals.filter((s) => s.transform).map((s) => s.id));
  if (!ids.length) return;
  await setSpecs(Object.fromEntries(ids.map((id) => [id, null])), translate(st.lang, "tfRemoved", { n: ids.length }));
}

/** One action: every derived signal deleted. Undo recreates them from their formulas
 *  and puts them back in the plots. */
export async function deleteAllDerived() {
  const st = useApp.getState();
  const d = st.runs.find((r) => r.format === "derived");
  if (!d || !d.signals.length) return;
  // one press took 41 signals away with no question (2026-12-25): what goes, by name and count
  const some = d.signals.slice(0, 6).map((s) => s.name).join(", ") + (d.signals.length > 6 ? ", …" : "");
  if (!(await confirmAsk(translate(st.lang, "dsDeleteTitle"), translate(st.lang, "dsDeleteAllAsk", { n: d.signals.length, names: some }), translate(st.lang, "dsDeleteN", { n: d.signals.length }), true))) return;
  const items = d.signals.map((s) => ({ name: s.name, op: s.op!, sources: s.sources!, params: s.params }));
  const edits = Object.fromEntries(d.signals.filter((s) => s.transform).map((s) => [s.id, s.transform!]));   // IV1
  for (const s of d.signals) await api.deleteDerived(s.name).catch(() => {});
  const wsBefore = st.ws;
  st.commit((ws) => {
    ws.tabs.forEach((tb) => tb.plots.forEach((p) => { p.signals = p.signals.filter((x) => !x.sig.startsWith("derived/")); }));
    return ws;
  });
  useApp.setState({ runs: await api.listRuns() });
  // F12: the Undo puts back the workspace as it was before the delete, so it is valid only until the
  // next workspace change (undoesWs) - it once stayed and wiped later changes - and it is a commit
  // (an undo step like any other), not a direct write
  st.toast({ kind: "info", text: translate(st.lang, "derivedAllDeleted", { n: items.length }), undoesWs: true,
    action: { label: translate(st.lang, "undo"), run: async () => {
      let r = await api.restoreDerived(items);
      if (Object.keys(edits).length) r = { ...r, runs: (await api.setTransformSpecs(edits)).runs };
      useApp.setState({ runs: r.runs, dataVersion: useApp.getState().dataVersion + 1 });
      useApp.getState().commit(() => structuredClone(wsBefore));
    } } });
}
