/* MR9 (owner, 2026-12-16): what can be done about a signal's ƒ - a change made on it (its steps: edit, remove the
   last, back to the original) or how a made signal is made (edit, delete) - as ONE set of actions with three entry
   points: the legend chip's right-click (PlotView), the file list's right-click (DataPanel) and the Inspector
   (FxSection). Each acts on every signal given (the selection), each is one Undo (the message's). The work itself is
   the existing code: transforms.ts (the steps), derivedOps.ts (delete with what was made from it), the Change dialog
   (transformTargets) and Create signals (analysisEdit: the panel filled in). */
import type { RunInfo, SignalTransform } from "./api";
import { translate, type TKey } from "./i18n";
import { useApp, type MenuItem } from "./store";
import { backToOriginal, describeSteps, removeLastStep, shortTransform } from "./transforms";
import { deleteMadeSignals } from "./derivedOps";
import { card } from "./operations";
import { alsoTargets, madeTogether, makeFor } from "./peers";

type Sig = RunInfo["signals"][number];
export interface FxAction { id: "edit" | "last" | "original" | "made" | "also" | "delete"; label: string; run: () => void; danger?: boolean; disabled?: boolean;
  items?: MenuItem[] }   // IV3: Make also for ▸ (its files)
export interface FxGroup { kind: "changed" | "made"; title: string; ids: string[]; lines: string[]; actions: FxAction[] }

/** The operations Create signals can show again, filled in (a formula, and the one / two / several-signal ones).
 *  Frames, IMU navigation, Python and byte decoding are made again in their own sections. */
const EDITABLE = new Set(["integral", "abs", "negate", "normalize", "affine", "smooth", "rms", "lowpass", "highpass",
  "sub", "add", "mul", "div", "absdiff", "mean", "sum", "min", "max", "norm", "rmsof", "expr"]);
export const canEditHowMade = (s?: Sig) => !!s && (card(s.op)?.editable ?? EDITABLE.has(s.op ?? "")) && !!s.sources?.length;

const tr = (k: TKey, p?: Record<string, string | number>) => translate(useApp.getState().lang, k, p);
const findSig = (runs: RunInfo[], id: string) => runs.find((r) => id.startsWith(r.id + "/"))?.signals.find((s) => s.id === id);

/** The ƒ mark's tooltip: the change, one step per line. */
export function fxTitle(tf?: SignalTransform | null): string {
  return `${tr("tfChanged")}:\n${describeSteps(tf).join("\n")}`;
}

/** The ƒ groups of these signals: the changed originals (one group), the made signals (one group). */
export function fxGroups(ids: string[]): FxGroup[] {
  const runs = useApp.getState().runs;
  const uniq = Array.from(new Set(ids));
  const out: FxGroup[] = [];
  const changed = uniq.filter((id) => findSig(runs, id)?.transform);         // IV1: a made signal's steps too
  if (changed.length) {
    const tf = findSig(runs, changed[0])?.transform;
    const one = changed.length === 1;
    out.push({ kind: "changed", ids: changed,
      title: one ? tr("mrfChanged", { what: shortTransform(tf) }) : tr("mrfChangedMany", { n: changed.length }),
      lines: one ? describeSteps(tf) : [],
      actions: [
        { id: "edit", label: tr("mrfEdit"), run: () => useApp.setState({ transformTargets: changed }) },
        { id: "last", label: tr("mrfRemoveLast"), run: () => { void removeLastStep(changed).catch(fail); } },
        { id: "original", label: tr("mrfOriginal"), run: () => { void backToOriginal(changed).catch(fail); } },
      ] });
  }
  const made = uniq.filter((id) => id.startsWith("derived/") && findSig(runs, id));
  if (made.length) {
    const one = made.length === 1 ? findSig(runs, made[0]) : undefined;
    out.push({ kind: "made", ids: made,
      title: one ? tr("mrfMade", { what: one.formula ?? one.name }) : tr("mrfMadeMany", { n: made.length }),
      lines: one?.formula && one.formula !== one.name ? [one.formula] : [],
      actions: [
        ...(one ? [{ id: "made" as const, label: tr("mrfEditMade"), run: () => editHowMade(one.id), disabled: !canEditHowMade(one) }] : []),
        ...alsoAction(made),
        { id: "delete", label: made.length > 1 ? tr("mrfDeleteN", { n: made.length }) : tr("mrfDelete"), danger: true, run: () => { void deleteMadeSignals(made); } },
      ] });
  }
  return out;
}

/** The same actions as menu items: a change's as a submenu "ƒ Changed: ×57.3, −3 ▸", a made signal's in the menu. */
export function fxMenuItems(ids: string[]): MenuItem[] {
  return fxGroups(ids).flatMap((g): MenuItem[] => g.kind === "changed"
    ? [{ cmd: "fx-edit", label: g.title, run: () => {}, items: g.actions.map((a) => ({ cmd: `fx-${a.id}`, label: a.label, run: a.run })) }]
    : g.actions.map((a) => ({ cmd: `fx-${a.id}`, label: a.label, run: a.run, danger: a.danger, disabled: a.disabled, ...(a.items ? { items: a.items } : {}),
      ...(a.id === "delete" ? { keys: "Del" } : {}) })));
}

/** IV3: *Make also for ▸* - each other recording, *Chosen files…*, *Every file* - for made signals (with the signals
 *  made together with them: a vector's components). The copies: peers.ts makeFor (with Link plots, beside the originals). */
function alsoAction(made: string[]): FxAction[] {
  const runs = useApp.getState().runs;
  const ids = Array.from(new Set(made.flatMap((id) => madeTogether(runs, id))));
  const recs = new Map<string, { label: string; need: boolean; can: boolean }>();
  for (const id of ids) for (const x of alsoTargets(runs, id)) {
    const e = recs.get(x.rec.id) ?? { label: `${x.rec.tag ? `${x.rec.tag} · ` : ""}${x.rec.label}`, need: false, can: false };
    if (!x.has) { e.need = true; e.can ||= x.can; }
    recs.set(x.rec.id, e);
  }
  if (!recs.size) return [];
  const go = (to: string[]) => { void makeAlso(ids, to); };
  const open = [...recs].filter(([, e]) => e.need && e.can).map(([id]) => id);
  const items: MenuItem[] = [...recs].map(([id, e]) => ({ cmd: "fx-also", label: e.label, run: () => go([id]), disabled: !e.need || !e.can,
    why: !e.need ? tr("alsoHas") : tr("alsoCannot") }));
  items.push({ label: "", run: () => {}, sep: true },
    { cmd: "fx-also", label: tr("alsoChosen"), run: () => useApp.setState({ pickFiles: { title: tr("alsoTitle"), ok: tr("alsoMake"),
      items: [...recs].map(([id, e]) => ({ id, label: e.label, disabled: !e.need || !e.can, note: !e.need ? tr("alsoHas") : !e.can ? tr("alsoCannot") : undefined })),
      checked: open, run: go } }), disabled: !open.length, why: tr("alsoNone") },
    { cmd: "fx-also", label: tr("alsoEvery"), run: () => go(open), disabled: !open.length, why: tr("alsoNone") });
  return [{ id: "also", label: tr("alsoFor"), run: () => {}, items, disabled: !open.length }];
}

/** Make `ids` for the recordings `to` and say how many were made. */
export async function makeAlso(ids: string[], to: string[]) {
  const n = await makeFor(ids, to, false);
  useApp.getState().toast({ kind: n ? "info" : "error", text: n ? tr("alsoMade", { n }) : tr("alsoCannot") });
}

/** Create signals, filled in with how this made signal is made; saving makes it again under its name (the plots keep it). */
export function editHowMade(id: string) {
  useApp.setState({ analysisEdit: id, panel: "analysis" });
}

const fail = (e: unknown) => useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
