/* What Results' *More* opens in the picture's place: why the others do not hold, the goals compared, the design choices, one
   scenario column value by value, the journal - each as it was, with the way back to the picture. */
import type { ReactNode } from "react";
import { useT } from "../../i18n";
import { heldOf } from "../../sweeps/coverage";
import { goFlow } from "../../sweeps/goFlow";
import { useSweeps, type Study } from "../../sweeps/state";
import { Blockers, GoalsCompare } from "./GoalsStep";
import JournalFold from "./JournalFold";
import OptionsTree from "./OptionsTree";
import { BackToPicture } from "./Recorded";
import SplitBar from "./SplitBar";

function Panel({ study, title, name, children }: { study: Study; title: string; name: string; children: ReactNode }) {
  return <section className="fr-card rv-panel" data-testid={`sw-${name}`}><div className="fr-bar"><h2>{title}</h2><span className="fr-gap" /><BackToPicture study={study} /></div>{children}</section>;
}

/** Which limit stops the ones that fail: how many break each, how many more would hold without it. */
export function WhyPanel({ study }: { study: Study }) {
  const t = useT();
  const a = study.answer!, held = heldOf(study), of = a.counts.judged ?? a.counts.sets, unknown = a.counts.sets - of;
  const see = () => { useSweeps.getState().setView({ show: "fail" }); goFlow("data"); };
  return (
    <Panel study={study} name="why-others" title={t("sfWhyOthers", { n: (of - held).toLocaleString() })}>
      <Blockers study={study} />
      <ul className="rv-list">{a.conditions.map((c, i) => (
        <li key={i}><bdi dir="ltr">{c.label}</bdi>: {t("sfWhyBroken", { n: (c.broken ?? of - c.met).toLocaleString(), of: of.toLocaleString() })}
          {held > 0 && !!c.dropHolds && c.dropHolds > held && <span className="hint"> · {t("sfWhyAlone", { n: (c.dropHolds - held).toLocaleString() })}</span>}</li>
      ))}
        {unknown > 0 && <li data-why="unknown">{t(a.counts.combos > 1 ? "sfWhyUnknownSome" : "sfWhyUnknown", { n: unknown.toLocaleString() })}</li>}</ul>
      <div className="fr-bar"><button className="linklike" onClick={see}>{t("sfWhySee")}</button>
        {held === 0 && <button className="linklike" data-go="decide" onClick={() => useSweeps.getState().setView({ step: "results", center: "across" })}>{t("swNoneWhatItTakes")}</button>}</div>
    </Panel>
  );
}
export const GoalsPanel = ({ study }: { study: Study }) => { const t = useT(); return <Panel study={study} name="goals" title={t("rvGoals")}><GoalsCompare study={study} /></Panel>; };
export const ChoicesPanel = ({ study }: { study: Study }) => { const t = useT(); return <Panel study={study} name="choices" title={t("rvChoices")}><OptionsTree study={study} /></Panel>; };
export const SplitPanel = ({ study }: { study: Study }) => { const t = useT(); return <Panel study={study} name="split" title={t("rvSplit", { c: study.question.split ?? "" })}><SplitBar study={study} /></Panel>; };
export const JournalPanel = ({ study }: { study: Study }) => { const t = useT(); return <Panel study={study} name="journal" title={t("rvJournal")}><JournalFold study={study} open /></Panel>; };
