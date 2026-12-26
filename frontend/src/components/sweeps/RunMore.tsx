/* Rule T2: what the Run screen does not need at first is behind one *More*: a line each (at most twelve), and what a line
   opens is in sight at once - so every control is two presses away. Beside the runs: the rounds so far, the map; under
   the answer: until a stop condition, Advanced. */
import { useT } from "../../i18n";
import type { MenuItem } from "../../store/types";
import { useAdvancedSaid } from "../../sweeps/advancedSaid";
import { allTools } from "../../sweeps/more";
import { mergeRound } from "../../sweeps/mergeRound";
import { loopAct } from "../../sweeps/loopAct";
import { openMenu } from "../Overlays";
import type { TableState } from "./RunTable";

export type Tab = "runs" | "rounds" | "map";
export type Panel = "until" | "advanced";
export interface MoreState { tab: Tab; setTab: (t: Tab) => void; open: ReadonlySet<Panel>; show: (p: Panel, on: boolean) => void }

export function MoreMenu({ s, table, running, sent, any }: { s: MoreState; table: TableState; running: boolean; sent: number; any: boolean }) {
  const t = useT();
  const said = useAdvancedSaid();
  const runs = (f: () => void) => () => { s.setTab("runs"); f(); };
  const editable = !!table.next.t?.editable && table.view === "next" && !running;
  const items: MenuItem[] = [
    ...(running ? [{ label: t("lpStopAfter"), title: t("lpStopAfterHint"), run: () => { void loopAct(t, "stop"); } },
      { label: t("nrMergeNow"), title: t("nrMergeNowTip"), run: () => { void mergeRound(t).then(table.again); } }] : []),
    { label: t("rvUntil"), disabled: running, run: () => s.show("until", true) },
    ...(any ? [{ label: t("rvRounds"), checked: s.tab === "rounds" || undefined, run: () => s.setTab("rounds") }] : []),
    ...(sent ? [{ label: t("rvSentRuns", { k: sent }), checked: (s.tab === "runs" && table.view === "sent") || undefined, run: runs(() => table.setView("sent")) }] : []),
    { label: "", sep: true, run: () => {} },
    { label: t("rxEach"), title: t("rxEachTip"), checked: table.each || undefined, disabled: table.view === "sent", run: runs(() => table.setEach(!table.each)) },
    { label: t("rvAddRun"), disabled: !editable, run: runs(() => table.askAdd()) },
    { label: "", sep: true, run: () => {} },
    { label: t("rvAdvanced", { said }), run: () => s.show("advanced", true) },
    ...(any ? [{ label: t("lpStartOverBtn"), title: t("lpResetHint"), disabled: running, run: () => { void loopAct(t, "reset"); } }] : []),
    ...allTools(t, [{ label: t("nrTabMap"), checked: s.tab === "map" || undefined, run: () => s.setTab("map") }]),
  ];
  return (
    <button className="btn outline rm-more" aria-haspopup="menu" onClick={(e) => {
      const r = e.currentTarget.getBoundingClientRect();
      openMenu({ clientX: r.left, clientY: r.bottom + 4, preventDefault() {}, stopPropagation() {} } as React.MouseEvent, items);
    }}>{t("rvMore")} ▾</button>);
}
