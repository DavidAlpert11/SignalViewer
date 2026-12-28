/* SWP-1 (owner, 2026-12-28: what fits is in sight): the Run screen's *Advanced* is a button beside *Try one* that says what
   is changed in it and opens under the title; *More* keeps only what destroys something (*Start over*) or is there only while
   a round runs. What was a line of it is a tab above the runs (NextTabs) or a button of the table (RunTable). */
import { useT } from "../../i18n";
import type { MenuItem } from "../../store/types";
import { useAdvancedChanged, useAdvancedSaid } from "../../sweeps/advancedSaid";
import { mergeRound } from "../../sweeps/mergeRound";
import { loopAct } from "../../sweeps/loopAct";
import { openUnder } from "./exportMenus";
import type { TableState } from "./RunTable";

export type Tab = "runs" | "rounds" | "map";

export function AdvancedButton({ open, onToggle }: { open: boolean; onToggle: (on: boolean) => void }) {
  const t = useT();
  const changed = useAdvancedChanged(), said = useAdvancedSaid();
  return (
    <button type="button" className="btn outline rn-adv-btn" aria-expanded={open} data-changed={changed ? "1" : undefined} title={t("rvAdvanced", { said })}
      onClick={() => onToggle(!open)} onKeyDown={(e) => { if (open && e.key === "Escape") { e.preventDefault(); e.stopPropagation(); onToggle(false); } }}>{changed ? t("rvAdvanced", { said: changed }) : t("rvAdvancedPlain")}</button>);
}

export function MoreMenu({ table, running, any }: { table: TableState; running: boolean; any: boolean }) {
  const t = useT();
  const items: MenuItem[] = [
    ...(running ? [{ label: t("lpStopAfter"), title: t("lpStopAfterHint"), run: () => { void loopAct(t, "stop"); } },
      { label: t("nrMergeNow"), title: t("nrMergeNowTip"), run: () => { void mergeRound(t).then(table.again); } }] : []),
    ...(any ? [{ label: t("lpStartOverBtn"), title: t("lpResetHint"), disabled: running, run: () => { void loopAct(t, "reset"); } }] : []),
  ];
  if (!items.length) return null;
  return <button type="button" className="btn outline rm-more" aria-haspopup="menu" onClick={(e) => openUnder(e, items)}>{t("rvMore")} ▾</button>;
}
