/* T21b: the one "Create signal ▸" entry of the signal menus (file list and plot legend): the
   quick operations run at once, "Other operations…" opens Create signals with the signal(s) chosen
   (the panel's own seed - one way to hand signals over). With several signals (a selection),
   every quick operation makes one new signal per source. */
import { api } from "./api";
import { translate } from "./i18n";
import { actions, useApp, type MenuItem } from "./store";
import { announceLinked, findDerived, linkNewDerived } from "./peers";
import { selectionOps } from "./pairs";
import { announceMade } from "./derivedOps";
import { inWords, offeredIn } from "./operations";

const QUICK = [["integral", "opIntegral"]] as const;           // not described by a card yet (operations.ts)

/** The "Create signal ▸" item for one signal or several; quick results go into `plotId` (default: the active plot). */
export function createSignalItem(sig: string | string[], plotId?: string): MenuItem {
  const L = useApp.getState().lang;
  const ids = Array.from(new Set(Array.isArray(sig) ? sig : [sig]));
  const make = async (op: string) => {
    const made: string[] = [];
    try {
      for (const id of ids) {
        if (useApp.getState().linkEdits && findDerived(useApp.getState().runs, op, {}, [id])) continue;   // made with a linked one
        const r = await api.createDerived(op, [id], {});
        useApp.setState({ runs: r.runs });
        made.push(r.id);
      }
    } catch (err) {
      useApp.getState().toast({ kind: "error", text: String((err as Error).message) });
    }
    if (made.length === 1) actions.addSignal(made[0], plotId);
    else if (made.length) actions.addSignals(made, plotId);      // one undo step for all of them
    let linked = 0;
    for (const id of made) linked += await linkNewDerived(id, false);   // Link operations: the other files too
    announceLinked(linked);
    announceMade(made);
    if (ids.length > 1) useApp.setState({ listSelUsed: true });
  };
  return {
    label: ids.length > 1 ? translate(L, "createSignalMenuMany", { n: ids.length }) : translate(L, "createSignalMenu"), run: () => {},
    items: [
      ...offeredIn("quick").map((c) => ({ label: inWords(c.label), run: () => { void make(c.id); } })),
      ...QUICK.map(([op, key]) => ({ label: translate(L, key), run: () => { void make(op); } })),
      // TR19: of the selection together - A − B, pairs, magnitude, RMS across
      ...(ids.length > 1 ? [{ label: "", run: () => {}, sep: true }, ...selectionOps(ids, (k, p) => translate(L, k, p)).map((o) => ({ label: o.label, run: o.run }))] : []),
      { label: "", run: () => {}, sep: true },
      { label: translate(L, "createSignalMore"), run: () => useApp.setState({ analysisSeed: ids, panel: "analysis" }) },
    ],
  };
}
