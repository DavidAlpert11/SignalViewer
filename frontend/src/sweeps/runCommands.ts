/* KEY-1: what one does most on the Run screen, by name in Ctrl+K - the same actions its buttons start, offered only when they can be. */
import { showRunsPage } from "./runsPage";
import type { TFn } from "../i18n";
import { goFlow } from "./goFlow";
import { loopAct } from "./loopAct";
import { hasGoal, readiness } from "./setup";
import { useSweeps } from "./state";
import { useStudyPanel } from "./studyStore";

export function runCommands(t: TFn, group: string): { id: string; label: string; group: string; keys?: string; run: () => void }[] {
  const s = useStudyPanel.getState(), study = s.study, p = s.loopProgress;
  if (!study || s.demo) return [];
  const one = (id: string, label: string, run: () => void, keys?: string) => ({ id: `sw-run-${id}`, label, group, run: () => { showRunsPage(false); goFlow("next"); run(); }, ...(keys ? { keys } : {}) });
  if (p?.running) return [one("stop-now", t("rvStop"), () => { void loopAct(t, "stop_now"); }), one("stop-after", t("lpStopAfter"), () => { void loopAct(t, "stop"); })];
  if (readiness(study, s.guess).missing.length) return [];
  const goal = hasGoal(study), k = (p?.round ?? 0) + (p?.again ? 0 : 1);
  return [
    ...(goal || k <= 1 ? [one("next", t("rcRun", { k: Math.max(1, k) }), () => { void loopAct(t, "next"); })] : []),
    ...(goal ? [one("until", t("plRunUntil"), () => { void loopAct(t, "run"); })] : []),
    one("try", t("rnTry"), () => useSweeps.setState({ tryAsked: true })),
    ...(p?.offer?.steady ? [one("steady", t("bcAskSteady", { n: p.offer.steady }), () => { void loopAct(t, "next", undefined, { steady: true }); })] : []),
    ...(p?.offer ? [one("elsewhere", t("bcAskElsewhere", { n: p.offer.elsewhere }), () => { void loopAct(t, "next", undefined, { elsewhere: true }); })] : []),
  ];
}
