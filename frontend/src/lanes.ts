/* State lanes: where one is shown (this plot, every plot of the tab, every time plot of every tab)
   and whether its signal is "always a state" - the same menu from the lane itself (right-click on
   it), its legend chip and the signal list. */
import { translate, type TKey } from "./i18n";
import { actions, activeTab, alwaysState, laneScope, signalName, useApp, type LaneScope, type MenuItem } from "./store";

const mark = (on: boolean, label: string) => (on ? `✓ ${label}` : label);

/** For a lane (or a would-be lane) of this signal in this plot. `remove`: the lane's own menu. */
export function laneMenuItems(plotId: string, sig: string, remove = false): MenuItem[] {
  const st = useApp.getState();
  const t = (k: TKey) => translate(st.lang, k);
  const tab = st.ws.tabs.find((x) => x.plots.some((p) => p.id === plotId));
  const plot = tab?.plots.find((p) => p.id === plotId);
  if (!tab || !plot) return [];
  const now = laneScope(st.ws, tab, plot, sig);
  const to = (s: LaneScope) => () => actions.setLaneScope(plotId, sig, now === s && s !== "plot" ? null : s);
  const always = alwaysState(st.ws, sig);
  return [
    { label: mark(now === "plot", t("laneOnPlot")), run: to("plot") },
    { label: mark(now === "tab", t("laneOnTab")), run: to("tab") },
    { label: mark(now === "all", t("laneOnAll")), run: to("all") },
    ...(remove && now ? [{ label: t("laneRemove"), run: () => actions.setLaneScope(plotId, sig, null) }] : []),
    { label: "", run: () => {}, sep: true },
    { label: mark(always, t("alwaysState")), run: () => actions.setAlwaysState(sig, !always) },
  ];
}

/** The signal list has no plot: the active plot of the active tab stands for "here". */
export function laneMenuForSignal(sig: string): MenuItem[] {
  const tab = activeTab(useApp.getState().ws);
  const p = tab.plots[tab.active] ?? tab.plots[0];
  return p ? laneMenuItems(p.id, sig) : [];
}

/** RP10 (owner, 2026-12-10): a lane of the tab's strip - where it is shown, then its place in the strip and the
 *  strip copied to another tab or to every tab. */
export function bandMenuItems(plotId: string, sig: string): MenuItem[] {
  const st = useApp.getState();
  const t = (k: TKey) => translate(st.lang, k);
  const tab = activeTab(st.ws);
  const own = tab.sharedStates ?? [];
  const i = own.indexOf(sig);
  const others = st.ws.tabs.filter((x) => x.id !== tab.id);
  return [
    ...laneMenuItems(plotId, sig, true),
    ...(i >= 0 && own.length > 1 ? [{ label: "", run: () => {}, sep: true },
      { label: t("bandUp"), run: () => actions.moveTabLane(sig, -1), disabled: i === 0 },
      { label: t("bandDown"), run: () => actions.moveTabLane(sig, 1), disabled: i === own.length - 1 }] : []),
    ...(own.length && others.length ? [{ label: "", run: () => {}, sep: true }, { label: t("bandCopyTo"), run: () => {}, items: [
      ...others.map((x) => ({ label: x.name || `${t("tab")} ${st.ws.tabs.indexOf(x) + 1}`, run: () => actions.copyTabLanes(x.id) })),
      { label: "", run: () => {}, sep: true },
      { label: t("bandCopyAll"), run: () => actions.copyTabLanes(null) }] }] : []),
  ];
}

/** RP10: the states one can add to the tab's strip - signals with texts for their values or marked "always a state",
 *  not on it already */
export function bandAddItems(): MenuItem[] {
  const st = useApp.getState();
  const t = (k: TKey) => translate(st.lang, k);
  const tab = activeTab(st.ws);
  const have = new Set([...(st.ws.globalStates ?? []), ...(tab.sharedStates ?? [])]);
  const ids = st.runs.flatMap((r) => r.signals.filter((x) => !have.has(x.id) && alwaysState(st.ws, x.id)).map((x) => x.id)).slice(0, 60);
  if (!ids.length) return [{ label: t("bandNoStates"), run: () => {}, disabled: true }];
  return ids.map((id) => ({ label: signalName(st.runs, id), run: () => actions.addTabLane(id) }));
}
