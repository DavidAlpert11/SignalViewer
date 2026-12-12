/* PLAN 2026-11-16 §7a, step 5 - Next runs: the one place for the next parameter sets. On the start side, the
   proposal (the re-run list, the suggestions and their settings - exported to run outside) and *Run from the app*
   (RunPanel: the round, how to run, the loop); in the middle what they propose (the maps and the sets) - or, for a
   study with no table yet, what round 1 will run. Finished rounds come back as tables in Data. */
import { useRef } from "react";
import { useT } from "../../i18n";
import PanelResizer from "../PanelResizer";
import { usePanelWidth } from "../panelWidth";
import { useStudy, useSweeps } from "../../sweeps/state";
import { hasGoal } from "../../sweeps/setup";
import NextRunsView from "./NextRunsView";
import RunPanel, { GoalNeeded } from "./RunPanel";
import DemoView from "./DemoView";
import NextTabs from "./RoundsView";

const DEF = 330, GUTTER = 12;

export default function NextStep() {
  const t = useT();
  const study = useStudy();
  const common = useSweeps((s) => s.common.open && !!s.common.study);
  const demo = useSweeps((s) => s.common.open && s.common.demo);
  // SF1: no goal yet - the loop's first question, at the top of the side (EV0d: a pointer to the Goal step)
  const noGoal = useSweeps((s) => s.common.open && !s.common.demo && !!s.common.study && !hasGoal(s.common.study));
  const [w, setW] = usePanelWidth("swNext", DEF);
  const box = useRef<HTMLDivElement>(null);
  const max = () => (box.current?.clientWidth ?? window.innerWidth) - 420;
  const side = { "--sw-next-side": `${w}px` } as React.CSSProperties;
  let body: React.ReactNode;
  if (demo) body = <div className="sw-next"><div className="sw-next-side"><RunPanel /></div><div className="sw-next-main"><DemoView /></div></div>;
  // EV0e: a study run from the app - the next round and how to run on the side, its rounds / runs / map in the middle
  else if (common) body = (
    <div className="sw-next">
      <div className="sw-next-side">{noGoal && <GoalNeeded />}<RunPanel /></div>
      <div className="sw-next-main"><NextTabs /></div>
    </div>
  );
  // a table opened alone: the suggested runs, and the offer to run it from the app
  else if (study?.answer) body = <NextRunsView study={study} extra={<RunPanel />} />;
  else body = <div className="sw-next"><div className="sw-next-side"><RunPanel /></div><div className="sw-next-main"><p className="empty-note">{study?.evalError || t("swReading")}</p></div></div>;
  return (
    <div className="sw-nextstep" data-part="next" ref={box} style={side}>
      <main className="sw-center">{body}</main>
      <PanelResizer label={t("resizePanel")} style={{ insetInlineStart: GUTTER + w + 4 }} width={w} setWidth={setW} grow={+1} def={DEF} max={max} />
    </div>
  );
}
