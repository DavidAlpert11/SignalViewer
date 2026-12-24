/* PLAN 2026-11-16 §7a, step 5 - Next runs: the one place for the next parameter sets. A study run from the app (RN-2):
   the whole width, RunPanel. A table opened alone, and the demo: on the start side the proposal (the re-run list, the
   suggestions and their settings - exported to run outside) and *Run from the app*'s offer; in the middle what they
   propose (the maps and the sets). Finished rounds come back as tables in Data. */
import { useRef } from "react";
import { useT } from "../../i18n";
import PanelResizer from "../PanelResizer";
import { usePanelWidth } from "../panelWidth";
import { onStudy } from "../../sweeps/keptStudies";
import { useStudy, useSweeps } from "../../sweeps/state";
import NextRunsView from "./NextRunsView";
import RunPanel from "./RunPanel";
import DemoView from "./DemoView";

const DEF = 380, GUTTER = 12;

export default function NextStep() {
  const t = useT();
  const study = useStudy();
  const common = useSweeps((s) => onStudy(s) && !!s.common.study);
  const demo = useSweeps((s) => onStudy(s) && s.common.demo);
  const [w, setW] = usePanelWidth("swNext", DEF);
  const box = useRef<HTMLDivElement>(null);
  const max = () => (box.current?.clientWidth ?? window.innerWidth) - 420;
  const side = { "--sw-next-side": `${w}px` } as React.CSSProperties;
  let body: React.ReactNode;
  // RN-2: a study run from the app takes the whole width - how a run is started, the round, the table of its runs
  if (common && !demo) return <div className="sw-nextstep rn" data-part="next" ref={box}><main className="sw-center"><RunPanel /></main></div>;
  if (demo) body = <div className="sw-next"><div className="sw-next-side"><RunPanel /></div><div className="sw-next-main"><DemoView /></div></div>;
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
