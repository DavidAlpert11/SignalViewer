/* MR9 (owner, 2026-12-16): what can be done about a signal's ƒ - a change made on it (its steps: edit, remove the
   last, back to the original) or how a made signal is made (edit, delete) - as ONE set of actions with three entry
   points: the legend chip's right-click (PlotView), the file list's right-click (DataPanel) and the Inspector
   (FxSection). Each acts on every signal given (the selection), each is one Undo (the message's). The work itself is
   the existing code: transforms.ts (the steps), derivedOps.ts (delete with what was made from it), the Change dialog
   (transformTargets) and Create signals (analysisEdit: the panel filled in). */
import type { RunInfo, SignalTransform } from "./api";
import { translate, type TKey } from "./i18n";
import { useApp, type MenuItem } from "./store";
import { backToOriginal, describeSteps, removeLastStep, sameChange, setSpecs, shortTransform } from "./transforms";
import { deleteMadeSignals } from "./derivedOps";
import { card } from "./operations";
import { canCarry, madeTogether, makeFor, otherFiles, sameElsewhere } from "./peers";
import { homeRecording, listRecordings, type Recording } from "./recordings";

type Sig = RunInfo["signals"][number];
export interface FxAction { id: "edit" | "last" | "original" | "made" | "also" | "delete"; label: string; run: () => void; danger?: boolean; disabled?: boolean;
  items?: MenuItem[] }   // IV3: Make also for ▸ (its files)
export interface FxGroup { kind: "changed" | "made"; title: string; ids: string[]; lines: string[]; actions: FxAction[] }

/** The operations Create signals can show again, filled in (a formula, and the one / two / several-signal ones).
 *  Frames, IMU navigation, Python and byte decoding are made again in their own sections. */
export const canEditHowMade = (s?: Sig) => !!s && (card(s.op)?.editable ?? s.op === "expr") && !!s.sources?.length;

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
        ...alsoChange(changed),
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
    ? [{ cmd: "fx-edit", label: g.title, run: () => {}, items: g.actions.flatMap((a): MenuItem[] => (a.items
      ? [{ label: "", run: () => {}, sep: true }, { label: a.label, run: () => {}, heading: true }, ...a.items.filter((x) => !x.sep)]      // (one level of submenu)
      : [{ cmd: `fx-${a.id}`, label: a.label, run: a.run }])) }]
    : g.actions.map((a) => ({ cmd: `fx-${a.id}`, label: a.label, run: a.run, danger: a.danger, disabled: a.disabled, ...(a.items ? { items: a.items } : {}),
      ...(a.id === "delete" ? { keys: "Del" } : {}) })));
}

/** IV3: *Make also for ▸* - each other recording, *Chosen files…*, *Every file* - for made signals (with the signals
 *  made together with them: a vector's components). The copies: peers.ts makeFor (with Link plots, beside the originals). */
function alsoAction(made: string[]): FxAction[] {
  const runs = useApp.getState().runs;
  const ids = Array.from(new Set(made.flatMap((id) => madeTogether(runs, id))));
  const files = otherFiles(runs, ids).map(({ rec, need, can }): FileRow => ({ id: rec.id, label: fileRow(rec), ...(!need || !can ? { why: tr(need ? "alsoCannot" : "alsoHas") } : {}) }));
  return files.length ? [{ id: "also", label: tr("alsoFor"), run: () => {}, items: fileItems(files, { title: tr("alsoTitle"), ok: tr("alsoMake"), none: tr("alsoNone") }, (to) => { void makeAlso(ids, to); }),
    disabled: files.every((f) => f.why) }] : [];
}

/** The other files as rows of a submenu, then *Chosen files…* and *Every file*. `why`: that file cannot (greyed); `note`: said beside it. */
interface FileRow { id: string; label: string; why?: string; note?: string }
const fileRow = (r: Recording) => `${r.tag ? `${r.tag} · ` : ""}${r.label}`;
function fileItems(files: FileRow[], words: { title: string; ok: string; none: string }, go: (to: string[]) => void): MenuItem[] {
  const open = files.filter((f) => !f.why).map((f) => f.id);
  return [...files.map((f): MenuItem => ({ cmd: "fx-also", label: f.label, run: () => go([f.id]), disabled: !!f.why, why: f.why, ...(f.note ? { title: f.note } : {}) })),
    { label: "", run: () => {}, sep: true },
    { cmd: "fx-also", label: tr("alsoChosen"), run: () => useApp.setState({ pickFiles: { title: words.title, ok: words.ok,
      items: files.map((f) => ({ id: f.id, label: f.label, disabled: !!f.why, note: f.why ?? f.note })), checked: files.filter((f) => !f.why && !f.note).map((f) => f.id), run: go } }), disabled: !open.length, why: words.none },
    { cmd: "fx-also", label: tr("alsoEvery"), run: () => go(open), disabled: !open.length, why: words.none }];
}

/** DRV-1 (2): *The change also for ▸* - the same signal of another file gets this signal's change, as it is here (one Undo). A signal
 *  there with a change of its own: said beside its file, and it is replaced; *Chosen files…* starts without those. */
function alsoChange(changed: string[]): FxAction[] {
  const runs = useApp.getState().runs, tfOf = (id: string) => findSig(runs, id)?.transform;
  const files = listRecordings(runs).flatMap((rec): (FileRow & { to: Map<string, string> })[] => {
    const all = sameElsewhere(runs, changed, (x) => homeRecording(runs, x.id) === rec.id);
    if (!all.ids.length) return [];
    const need = [...all.of].filter(([there, of]) => !sameChange(tfOf(there), tfOf(of))), to = new Map(need.filter(([there, of]) => canCarry(runs, tfOf(of), there)));
    return [{ id: rec.id, label: fileRow(rec), to, ...(!to.size ? { why: tr(need.length ? "mrfAlsoCannot" : "mrfAlsoHas") } : {}),
      ...([...to.keys()].some((x) => tfOf(x)) ? { note: tr("mrfAlsoOther") } : {}) }];
  });
  if (!files.length) return [];
  const go = (ids: string[]) => {
    const here = files.filter((f) => ids.includes(f.id) && f.to.size);
    void setSpecs(Object.fromEntries(here.flatMap((f) => [...f.to].map(([there, of]) => [there, tfOf(of)!]))), tr("mrfAlsoDone", { n: here.length })).catch(fail);
  };
  return [{ id: "also", label: tr("mrfAlso"), run: () => {}, disabled: files.every((f) => f.why), items: fileItems(files, { title: tr("mrfAlsoTitle"), ok: tr("mrfAlsoMake"), none: tr("mrfAlsoNone") }, go) }];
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
