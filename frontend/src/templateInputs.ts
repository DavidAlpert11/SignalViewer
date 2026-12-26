/* NC2-A: what a template's made signals (and its converted lines) rest on - the changes made in place on the signals they
   read (rad/s shown as rpm, lb/h as kg/h), and the shifts that lined the files up. A template of 1.62 kept the formulas
   alone: opened again they ran on rad/s and pounds under the names kW and kg/h, and nothing said so. The rule: a made signal
   is computed from its inputs as they were when it was made, or the message says which is not, and why.
     - an input the file gives as it was then: the same change is made on it, and said;
     - an input already changed another way, or in another unit than then: the made signals on it are not made, and said;
     - a shift is one run's (its loggers' starts): set again on the same recording only; on another, said - with Align. */
import { api, type RunInfo, type SignalInfo, type SignalTransform, type Template, type TplInput, type TplMade, type TplSlot } from "./api";
import { translate } from "./i18n";
import { useApp } from "./store";
import { unitOf } from "./units";

const runOf = (id: string) => id.slice(0, id.indexOf("/"));
/** a change without its history (the steps are a label): what the values and the unit are made of */
export const plainChange = (tf?: SignalTransform | null): SignalTransform | null => {
  if (!tf) return null;
  const out = { ...(tf.expr && tf.expr !== "x" ? { expr: tf.expr } : {}), ...(tf.scale !== undefined && tf.scale !== 1 ? { scale: tf.scale } : {}),
    ...(tf.offset ? { offset: tf.offset } : {}), ...(tf.dt ? { dt: tf.dt } : {}), ...(tf.unit ? { unit: tf.unit } : {}) };
  return Object.keys(out).length ? out : null;
};
const near = (a = 0, b = 0) => Math.abs(a - b) <= 1e-9 * Math.max(1, Math.abs(a), Math.abs(b));
export const sameChange = (p?: SignalTransform | null, q?: SignalTransform | null): boolean => {
  const a = plainChange(p) ?? {}, b = plainChange(q) ?? {};
  return (a.expr ?? "") === (b.expr ?? "") && near(a.scale ?? 1, b.scale ?? 1) && near(a.offset, b.offset) && near(a.dt, b.dt) && (a.unit ?? "") === (b.unit ?? "");
};
const REF = /\{@([^:{}]+):([^{}]+)\}/g;
/** the file's own unit of a signal: in its name, else beside it */
export const ownUnit = (s: Pick<SignalInfo, "name"> & { unit?: string }) => unitOf(s.name) || s.unit || undefined;
const rawSpan = (r: RunInfo): [number, number] => [r.start - (r.timeOffset ?? 0), r.end - (r.timeOffset ?? 0)];

/** The inputs of a template being made: every signal its recipes read, and every line on its plots that was changed. */
export function captureInputs(read: Iterable<string>, drawn: Iterable<string>, slotOf: Map<string, string>, runs: RunInfo[]): TplInput[] {
  const out = new Map<string, TplInput>();
  const put = (id: string, reads: boolean, depth = 0) => {
    const slot = slotOf.get(runOf(id)), s = runs.find((r) => r.id === runOf(id))?.signals.find((x) => x.id === id);
    if (!slot || !s || depth > 20) return;
    const was = out.get(id);
    if (was) { if (reads) was.read = true; return; }
    const tf = plainChange((s as { transform?: SignalTransform }).transform);
    if (!tf && !reads) return;
    if (tf?.expr) tf.expr = tf.expr.replace(REF, (whole, rid: string, name: string) => (slotOf.has(rid) ? `{@${slotOf.get(rid)}:${name}}` : whole));
    out.set(id, { name: s.name, slot, ...(ownUnit(s) ? { unit: ownUnit(s) } : {}), transform: tf, ...(reads ? { read: true } : {}) });
  };
  for (const id of read) put(id, true);
  for (const id of drawn) put(id, false);
  return [...out.values()];
}
/** A slot's file as it stood: its shift, and its own time - what says "the same recording" when the template opens. */
export const slotTime = (r: RunInfo | undefined): Pick<TplSlot, "shift" | "span"> =>
  (r && Number.isFinite(r.start) && Number.isFinite(r.end) ? { ...(r.timeOffset ? { shift: r.timeOffset } : {}), span: rawSpan(r) } : {});

/** Every slot named inside a part of a template (tabs, recipes, inputs) given its new id. */
export function moveSlots<T>(part: T, to: (slot: string | undefined) => string | undefined): T {
  const walk = (v: unknown): unknown => Array.isArray(v) ? v.map(walk) : v && typeof v === "object"
    ? Object.fromEntries(Object.entries(v).map(([k, x]) => [k, (k === "slot" || k === "xSlot") && typeof x === "string" ? to(x) : walk(x)])) : v;
  return walk(part) as T;
}
/** The slots the template's made signals read. */
export const madeSlots = (made: TplMade[] | undefined): string[] => (made ?? []).flatMap((m) => m.sources.flatMap((s) => (s.slot ? [s.slot] : [])));

/** What was done and what could not be, for the message after the template opened. */
export interface Brought { changed: string[]; shifted: string[]; blocked: Map<string, string>; notLinedUp: string[]; unknown: boolean }

/** Before the made signals are made again: their inputs as they were. `blocked`: "<slot>/<name>" -> why it is not. */
export async function bringInputs(tpls: Template[], slots: TplSlot[], bind: (slot: string) => string | null): Promise<Brought> {
  const res: Brought = { changed: [], shifted: [], blocked: new Map(), notLinedUp: [], unknown: tpls.some((t) => (t.made?.length ?? 0) > 0 && !t.inputs) };
  const L = useApp.getState().lang, first = slots[0]?.id ?? "main";
  const runOfSlot = (slot?: string) => { const id = bind(slot ?? first); return useApp.getState().runs.find((r) => r.id === id); };
  const specs: Record<string, SignalTransform> = {};
  for (const inp of tpls.flatMap((t) => t.inputs ?? [])) {
    const run = runOfSlot(inp.slot), s = run?.signals.find((x) => x.name === inp.name);
    if (!run || !s) continue;                                              // (not there: the recipe is left out by itself)
    const has = (s as { transform?: SignalTransform }).transform, key = `${inp.slot ?? first}/${inp.name}`;
    let lost = false;
    const want = inp.transform && { ...inp.transform, ...(inp.transform.expr ? { expr: inp.transform.expr.replace(REF, (whole, slot: string, name: string) => {
      const r = slots.some((x) => x.id === slot) ? runOfSlot(slot) : undefined;
      if (!r) lost = true;
      return r ? `{@${r.id}:${name}}` : whole;
    }) } : {}) };
    const unit = ownUnit(s), then = inp.transform?.unit ?? inp.unit, now = has?.unit ?? unit;
    if (inp.unit && unit && inp.unit !== unit) { res.blocked.set(key, translate(L, "tplNeedsUnit", { name: inp.name, unit: inp.unit, now: unit })); continue; }
    if (sameChange(want, has)) continue;
    if (lost || plainChange(has)) { res.blocked.set(key, translate(L, "tplNeedsUnit", { name: inp.name, unit: then ?? "–", now: now ?? "–" })); continue; }
    if (want) { specs[s.id] = want; res.changed.push(`${inp.name}${want.unit ? ` (${want.unit})` : ""}`); }
  }
  if (Object.keys(specs).length) {
    const r = await api.setTransformSpecs(specs);
    useApp.setState((st) => ({ runs: r.runs, dataVersion: st.dataVersion + 1 }));
  }
  if (slots.length > 1 || slots.some((s) => s.shift)) for (const slot of slots) {
    const run = runOfSlot(slot.id), want = slot.shift ?? 0;
    if (!run || !slot.span || near(run.timeOffset ?? 0, want)) continue;
    const [a, b] = rawSpan(run), tol = 1e-6 * Math.max(1, slot.span[1] - slot.span[0]);
    const same = Math.abs(a - slot.span[0]) <= tol && Math.abs(b - slot.span[1]) <= tol;
    if (same && !run.timeOffset) {
      const { moveFile } = await import("./sync");
      await moveFile(run.id, want);
      res.shifted.push(`${run.name} ${want > 0 ? "+" : ""}${Number(want.toPrecision(6))} ${translate(L, "seconds")}`);
    } else res.notLinedUp.push(run.name);
  }
  return res;
}

/** Which made signals mix several files: the ones a missing lining-up touches. */
export function acrossFiles(made: TplMade[], first: string): string[] {
  const of = new Map<string, Set<string>>();
  for (const m of made) of.set(m.name, new Set(m.sources.flatMap((s) => (s.made ? [...(of.get(s.name) ?? [])] : [s.slot ?? first]))));
  return made.filter((m) => (of.get(m.name)?.size ?? 0) > 1).map((m) => m.name);
}
