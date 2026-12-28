/* T21b: the one "Create signal ▸" entry of the signal menus (file list and plot legend): the
   quick operations run at once, "Other operations…" opens Create signals with the signal(s) chosen
   (the panel's own seed - one way to hand signals over). With several signals (a selection),
   every quick operation makes one new signal per source. */
import { api, type OperationCard } from "./api";
import { prompt } from "./components/Overlays";
import { canonUnit, signalUnit, withoutUnit } from "./units";
import { translate } from "./i18n";
import { actions, useApp, type MenuItem } from "./store";
import { findDerived, linkNewDerived } from "./peers";
import { selectionOps } from "./pairs";
import { announceMade } from "./derivedOps";
import { inWords, offeredIn, recipeOf } from "./operations";

/** A formula's result by a name to read: "deg({Roll [rad]})" -> "deg(Roll)", with the file when another one has such a signal too
 *  (as the server names the operations it computes; the label leaves it out). */
function formulaName(text: unknown, id: string): string {
  const runs = useApp.getState().runs, name = id.slice(id.indexOf("/") + 1), rid = id.slice(0, id.indexOf("/"));
  const twin = rid !== "derived" && runs.some((r) => r.id !== rid && r.signals.some((s) => s.name === name));
  return String(text).replace(`{${name}}`, withoutUnit(name) + (twin ? ` (${runs.find((r) => r.id === rid)?.name})` : ""));
}

/** The "Create signal ▸" item for one signal or several; quick results go into `plotId` (default: the active plot). */
export function createSignalItem(sig: string | string[], plotId?: string): MenuItem {
  const L = useApp.getState().lang;
  const ids = Array.from(new Set(Array.isArray(sig) ? sig : [sig]));
  const runs = useApp.getState().runs, units = ids.map((id) => canonUnit(signalUnit(runs, id)) ?? "");
  const rows = offeredIn("quick").filter((c) => !c.offered.quick.fits?.length || units.every((u) => c.offered.quick.fits!.includes(u)));
  const make = async (c: OperationCard) => {
    const made: string[] = [], op = c.id, ask = c.offered.quick.ask, typed: Record<string, unknown> = {};
    if (ask) {                                                // DRV-1 (6): × a number… - the one thing it asks for
      const v = await prompt(inWords(c.offered.quick.label ?? c.label), inWords(ask.label), "");
      if (v === null || !v.trim()) return;
      const n = Number(v.trim().replace(",", "."));
      if (!Number.isFinite(n)) { useApp.getState().toast({ kind: "error", text: translate(L, "csNotNumber", { v: v.trim() }) }); return; }
      typed[ask.key] = n;
    }
    try {
      for (const id of ids) {
        const [rOp, params, sources] = await recipeOf(op, typed, [id]);
        if (useApp.getState().linkEdits && findDerived(useApp.getState().runs, rOp, params, sources)) continue;   // made with a linked one
        const r = await api.createDerived(rOp, sources, params, ...(rOp !== op ? [formulaName(params.text, id), "auto"] : []));
        useApp.setState({ runs: r.runs });
        made.push(r.id);
      }
    } catch (err) {
      useApp.getState().toast({ kind: "error", text: String((err as Error).message) });
    }
    if (made.length === 1) actions.addSignal(made[0], plotId);
    else if (made.length) actions.addSignals(made, plotId);      // one undo step for all of them
    for (const id of made) await linkNewDerived(id, false);   // Link operations: the other files too
    announceMade(made);                                       // (one message: madeMessage.ts)
    if (ids.length > 1) useApp.setState({ listSelUsed: true });
  };
  return {
    label: ids.length > 1 ? translate(L, "createSignalMenuMany", { n: ids.length }) : translate(L, "createSignalMenu"), run: () => {},
    items: [
      ...rows.map((c) => ({ label: inWords(c.offered.quick.label ?? c.label), run: () => { void make(c); } })),
      // TR19: of the selection together - A − B, pairs, magnitude, RMS across
      ...(ids.length > 1 ? [{ label: "", run: () => {}, sep: true }, ...selectionOps(ids, (k, p) => translate(L, k, p)).map((o) => ({ label: o.label, run: o.run }))] : []),
      { label: "", run: () => {}, sep: true },
      { label: translate(L, "createSignalMore"), run: () => useApp.setState({ analysisSeed: ids, panel: "analysis" }) },
    ],
  };
}
