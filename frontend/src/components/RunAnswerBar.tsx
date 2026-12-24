import { useEffect } from "react";
import { api } from "../api";
import { chainOpts } from "../autoSettings";
import { useT, type TKey } from "../i18n";
import { answerOf } from "../runAnswer";
import { actions, activeTab, useApp, type Tab } from "../store";
import type { CheckStep } from "../store/model";

/** the recording a tab of the check is about: its first line's, or its first object's */
const runOf = (tab: Tab): string | null => {
  const id = tab.plots.flatMap((p) => [...(p.objects ?? []).map((o) => o.lat), ...p.signals.map((s) => s.sig)]).find((x): x is string => !!x && !x.startsWith("derived/"));
  return id ? id.slice(0, id.indexOf("/")) : null;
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
    if (!step || !run || fresh) return;
    let gone = false;
    api.chain(run.id, lang, chainOpts(useApp.getState().autoEvents)).then((res) => {
      if (!gone) useApp.setState((s) => ({ chainOf: { ...s.chainOf, [run.id]: { lang, version: run.version ?? "", res } } }));
    }).catch(() => { /* the tab stands without its line */ });
    return () => { gone = true; };
  }, [step, run?.id, run?.version, lang, fresh]);
  if (!step || !run || !got) return null;
  const have = tabs.map((x) => x.check).filter((x): x is CheckStep => !!x);
  const a = answerOf(got.res, step, have, lang);
  if (!a) return null;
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
