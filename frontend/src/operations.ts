/* ARCH-3: the operations on signals as the backend describes them (svcore/operations: a card each), read once before the
   UI starts - the menus, Create, the Change dialog, Ctrl+K and Make also for ask here and name no operation themselves. */
import { api, type OperationCard, type OperationStep, type Words } from "./api";
import { say, translate, type Lang } from "./i18n";
import { useApp } from "./store/state";

let cards: OperationCard[] = [];
const readers: (() => void)[] = [];

/** Before the first drawing (main.tsx). Without them the app has no operation to offer: asked again twice, then it is said (`toldMissing`). */
export async function loadOperations(waits = [300, 1000]): Promise<void> {
  try { setOperations(await api.operations()); } catch (e) {
    if (!waits.length) { console.error("operations", e); return; }
    await new Promise((r) => setTimeout(r, waits[0]));
    await loadOperations(waits.slice(1));
  }
}
export function toldMissing() {
  if (!cards.length) useApp.getState().toast({ kind: "error", text: translate(useApp.getState().lang, "operationsMissing") });
}
/** (the unit tests: test/setup.ts) */
export const setOperations = (c: OperationCard[]) => { cards = c; readers.forEach((f) => f()); };
/** For a list made when its module is read (Ctrl+K's commands): now, and again when the cards arrive. */
export const withOperations = (f: () => void) => { readers.push(f); f(); };

export const card = (op: string | undefined): OperationCard | undefined => cards.find((c) => c.id === op);
export const cardsOf = (takes: OperationCard["takes"]): OperationCard[] => cards.filter((c) => c.takes === takes);
export const hasRule = (op: string | undefined, rule: string): boolean => !!card(op)?.rules.includes(rule);
/** What is offered at a place besides Create, in that place's order. */
export const offeredIn = (place: string, takes?: OperationCard["takes"]): OperationCard[] =>
  cards.filter((c) => c.offered[place] && (!takes || c.takes === takes)).sort((a, b) => a.offered[place].order - b.offered[place].order);
export const inWords = (w: Words, vars?: Record<string, string | number>, lang: Lang = useApp.getState().lang): string => say(lang, w[lang], vars);

/** What an operation makes of its signals' names: "Roll − Pitch", "mean(a, b, c)". */
export const readsOf = (op: string, names: string[]): string => {
  const c = card(op);
  return c?.reads ? c.reads.replace(/\{([AB])\}/g, (_m, x: string) => (c.takes === "two" ? names[x === "A" ? 0 : 1] : names.join(", "))) : op;
};
/** The sign between two: "−", "| − |". */
export const signOf = (op: string): string => readsOf(op, ["", ""]).trim();
/** How it reads over the signals selected: with its count, or (two) what it makes of their names. */
export const labelOver = (c: OperationCard, names: string[], lang?: Lang): string => {
  const label = c.offered.selection?.label;
  return label ? inWords(label, { n: names.length }, lang) : readsOf(c.id, names);
};

type Op = [op: string, params: Record<string, unknown>, sources: string[]];
/** What to ask the server for, for a new signal of `op`: the operation as it is, or - one that is a formula - its formula. */
export async function recipeOf(op: string, params: Record<string, unknown>, sources: string[]): Promise<Op> {
  if (!card(op)?.formula) return [op, params, sources];
  const r = await api.operationStep(op, params, useApp.getState().runs.flatMap((x) => x.signals).find((s) => s.id === sources[0])?.name ?? sources[0]);
  return [r.op, r.params, [sources[0]]];
}
/** The operation as a change on the signal itself (null: nothing to do). */
export const stepOf = async (op: string, params: Record<string, unknown>): Promise<OperationStep | null> => (await api.operationStep(op, params)).step;

/** The Change dialog: an operation's formula in x with what was typed in it, and which operation (with what) a formula is. */
export const changeText = (c: OperationCard, typed: Record<string, string>): string =>
  c.options.reduce((s, o) => s.replaceAll(`{${o.key}}`, typed[o.key] ?? String(o.default ?? "")), c.change ?? "");
export function changeIs(text: string): { op: string; typed: Record<string, string> } | null {
  for (const c of offeredIn("change")) {
    const keys: string[] = [];
    const m = new RegExp(`^${(c.change ?? "").replace(/[.*+?^$()|[\]\\]/g, "\\$&").replace(/, /g, ", *").replace(/\{(\w+)\}/g, (_m, k: string) => { keys.push(k); return "([\\d.]+)"; })}$`).exec(text);
    if (m) return { op: c.id, typed: Object.fromEntries(keys.map((k, i) => [k, m[i + 1]])) };
  }
  return null;
}
