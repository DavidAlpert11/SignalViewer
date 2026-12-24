import { useEffect, useState } from "react";
import { api, type RunLine } from "../api";
import { chainOpts } from "../autoSettings";
import { useT, type TKey } from "../i18n";
import { recordingOf } from "../mapObjects";
import { goToFinding } from "../quality";
import { answerOf } from "../runAnswer";
import { actions, activeTab, useApp, type Tab } from "../store";
import type { CheckStep } from "../store/model";

/** the recording a tab of the check is about: its first line's, or its first object's */
const runOf = (tab: Tab): string | null => {
  const ids = tab.plots.flatMap((p) => [...(p.objects ?? []).map((o) => o.lat), ...p.signals.map((s) => s.sig)]).filter((x): x is string => !!x);
  const own = ids.find((x) => !x.startsWith("derived/"));
  return recordingOf(own ?? ids[0], useApp.getState().runs);
};

/** WA-6: the bottom line of the run over the tab of its check, and the next step. Nothing on any other tab. */
export default function RunAnswerBar() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const tab = useApp((s) => activeTab(s.ws));
  const tabs = useApp((s) => s.ws.tabs);
  const step = tab?.check;
  // the navigation's own signals are made by the app: the recording is the other tabs' of the check
  const rid = step ? runOf(tab) ?? tabs.filter((x) => x.check).map(runOf).find(Boolean) ?? null : null;
  const run = useApp((s) => s.runs.find((r) => r.id === rid));
  const got = useApp((s) => (rid ? s.chainOf[rid] : undefined));
  const fresh = !!got && !!run && got.lang === lang && got.version === (run.version ?? "");
  useEffect(() => {
    if (!step || step === "look" || !run || fresh) return;
    let gone = false;
    api.chain(run.id, lang, chainOpts(useApp.getState().autoEvents)).then((res) => {
      if (!gone) useApp.setState((s) => ({ chainOf: { ...s.chainOf, [run.id]: { lang, version: run.version ?? "", res } } }));
    }).catch(() => { /* the tab stands without its line */ });
    return () => { gone = true; };
    // the run object is made anew at every refresh of the list: its id and version say when to ask again
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [step, run?.id, run?.version, lang, fresh]);
  if (step === "look" && run) return <LookLine key={run.id} runId={run.id} version={run.version ?? ""} />;
  if (!step || !run || !got) return null;
  const have = tabs.map((x) => x.check).filter((x): x is CheckStep => !!x);
  const a = answerOf(got.res, step, have, lang);
  // a run whose end and navigation cannot be told (a flight log with one GNSS): what stands out in it, as any recording's
  if (!a) return step === "map" ? <LookLine key={run.id} runId={run.id} version={run.version ?? ""} /> : null;
  const go = tabs.find((x) => x.check === a.next);
  return (
    <section className="run-answer" aria-label={t("raLabel")} data-step={step}>
      <div className="ra-text">
        <h2 className="ra-head">{a.head}</h2>
        {a.lead && <p className="ra-lead">{a.lead}</p>}
      </div>
      {go && <button className="btn primary ra-next" onClick={() => actions.switchTab(go.id)}>{t("raNext", { step: t(`raStep_${a.next}` as TKey) })}</button>}
    </section>
  );
}

/** The finding on a time plot: the one that shows its signal in this tab, else a tab of its own - never put into a map. */
function show(line: RunLine, runId: string) {
  const sig = line.signal ? `${runId}/${line.signal}` : null;
  const tab = activeTab(useApp.getState().ws);
  if (sig && !tab.plots.some((p) => (!p.mode || p.mode === "time") && p.signals.some((s) => s.sig === sig))) actions.plotSignalsInNewTab([sig], line.signal!);
  goToFinding(line.t0, line.t1 ?? line.t0);
}

/** WA-8: any recording, as it opened: what stands out in it most, and *Show it* - the place, on the plots. */
function LookLine({ runId, version }: { runId: string; version: string }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const [line, setLine] = useState<RunLine | null>(null);
  useEffect(() => {
    let gone = false;
    api.runLine(runId, lang).then((l) => { if (!gone) setLine(l); }).catch(() => { if (!gone) setLine(null); });
    return () => { gone = true; };
  }, [runId, version, lang]);
  if (!line) return null;
  return (
    <section className="run-answer" aria-label={t("raLabel")} data-step="look">
      <div className="ra-text">
        <h2 className="ra-head">{line.head}</h2>
        <p className="ra-lead" title={line.looked}>{line.brief || line.looked}</p>
      </div>
      {line.t0 !== null && <button className="btn primary ra-next" onClick={() => show(line, runId)}>{t("raShow")}</button>}
    </section>
  );
}
