/* ANA F7: *Find ▸* on a line (its chip's right-click) - the moments an analyst looks for first: above / below the
   value at the cursor, its rises / falls (a state: each change), where it has no value; each one a named condition
   (conditions.ts - evaluated by the server on all the data, kept in the session, Undo), focused, the view on its first
   stretch, so ] / [ step through the rest. Largest / Smallest in view put the cursor on the extreme (statistics of all
   the samples in the window, F5). */
import { api } from "./api";
import { evaluateOne, saveCondition, stepOccurrence } from "./conditions";
import { fmtNum, translate, type TKey } from "./i18n";
import { shownStats } from "./shownStats";
import { actions, activeTab, rangeKey, signalName, useApp, type MenuItem } from "./store";
import { labelsOf } from "./values";

const say = (k: TKey, v?: Record<string, string | number>) => translate(useApp.getState().lang, k, v);

/** Make (or reuse: the same text) the condition, look for it, focus it and show its first stretch. */
export async function findBy(name: string, text: string): Promise<number> {
  const st0 = useApp.getState();
  let c = (st0.ws.conditions ?? []).find((x) => !x.combine && x.text === text);
  if (!c) {
    saveCondition({ name, text });
    c = (useApp.getState().ws.conditions ?? []).find((x) => !x.combine && x.text === text);
  }
  if (!c) return 0;
  const id = c.id;
  let res;
  try { res = await evaluateOne(c); } catch (e) {
    useApp.getState().toast({ kind: "error", text: String((e as Error).message) });
    return 0;
  }
  useApp.setState({ condResults: { ...useApp.getState().condResults, [id]: res } });
  const n = Object.values(res).reduce((s, x) => s + (x.count ?? 0), 0);
  if (!n) {
    useApp.getState().toast({ kind: "info", text: say("anaFoundNone", { name: c.name }) });
    return 0;
  }
  // from the start of the recording: the first stretch, then ] / [ (the focused condition steps by itself)
  useApp.setState({ cursor: { ...useApp.getState().cursor, on: false } });
  stepOccurrence(id, 1);
  useApp.getState().toast({ kind: "info", text: say(n === 1 ? "anaFoundOne" : "anaFound", { name: c.name, n }) });
  return n;
}

/** Largest / smallest of the line in the plot's shown window (all its samples there): the cursor on it. */
export async function goToExtreme(plotId: string, sig: string, which: "max" | "min"): Promise<void> {
  const st = useApp.getState();
  const tab = activeTab(st.ws);
  const plot = tab.plots.find((p) => p.id === plotId);
  const ps = plot?.signals.find((x) => x.sig === sig);
  if (!plot || !ps) return;
  const off = ps.tOffset ?? 0;
  const view = st.ranges[rangeKey(tab, plot)] ?? null;
  try {
    const r = (await api.stats([sig], view ? view[0] - off : null, view ? view[1] - off : null)).stats[sig];
    const v = r ? shownStats(r, ps.scale, ps.offset) : null;
    const at = which === "max" ? v?.tMax : v?.tMin;
    if (at === undefined) { useApp.getState().toast({ kind: "info", text: say("anaFindEmpty") }); return; }
    actions.goToTime(at + off);
  } catch (e) { useApp.getState().toast({ kind: "error", text: String((e as Error).message) }); }
}

/** The *Find* submenu of a line's chip. */
export function findMenu(plotId: string, sig: string): MenuItem {
  const st = useApp.getState();
  const plot = activeTab(st.ws).plots.find((p) => p.id === plotId) ?? st.ws.tabs.flatMap((tb) => tb.plots).find((p) => p.id === plotId);
  const ps = plot?.signals.find((x) => x.sig === sig);
  const name = sig.slice(sig.indexOf("/") + 1);
  const label = ps?.label || signalName(st.runs, sig, false);
  const ref = `{${name}}`;
  const k = ps?.scale ?? 1, o = ps?.offset ?? 0;
  const raw = st.cursor.on ? st.cvals[sig]?.[0] ?? null : null;
  const shown = raw === null || !Number.isFinite(raw) ? null : raw * k + o;
  const num = (v: number) => String(Number(v.toPrecision(6)));
  const discrete = !!ps?.state || !!labelsOf(st.runs, sig) || st.runs.some((r) => r.signals.some((x) => x.id === sig && x.discrete));
  // the condition reads the recorded value: a level on the drawn line is (v - offset) / scale; a negative scale turns > into <
  const level = (up: boolean): MenuItem => {
    const op = up ? ">" : "<";
    const rawOp = (k < 0) === up ? "<" : ">";
    return shown === null || raw === null
      ? { label: say(up ? "anaFindAboveCursor" : "anaFindBelowCursor"), run: () => {}, disabled: true }
      : { label: say(up ? "anaFindAbove" : "anaFindBelow", { v: fmtNum(shown, st.lang, 6) }),
          run: () => { void findBy(`${label} ${op} ${num(shown)}`, `${ref} ${rawOp} ${num(raw)}`); } };
  };
  return {
    label: say("anaFind"), run: () => {}, items: [
      level(true), level(false),
      ...(discrete
        ? [{ label: say("anaFindChanges"), run: () => { void findBy(say("anaCondChanges", { name: label }), `changes(${ref})`); } }]
        : [{ label: say("anaFindRises"), run: () => { void findBy(say("anaCondRises", { name: label }), `${k < 0 ? "falls" : "rises"}(${ref})`); } },
           { label: say("anaFindFalls"), run: () => { void findBy(say("anaCondFalls", { name: label }), `${k < 0 ? "rises" : "falls"}(${ref})`); } }]),
      { label: say("anaFindMissing"), run: () => { void findBy(say("anaCondMissing", { name: label }), `missing(${ref})`); } },
      { label: "", run: () => {}, sep: true },
      { label: say("anaFindLargest"), run: () => { void goToExtreme(plotId, sig, "max"); } },
      { label: say("anaFindSmallest"), run: () => { void goToExtreme(plotId, sig, "min"); } },
    ],
  };
}
