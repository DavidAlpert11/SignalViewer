/* C3: the runs of these rounds that gave no result - each by its number and values, with the reason. */
import { useEffect, useState } from "react";
import { useT } from "../../i18n";
import { useStudyPanel } from "../../sweeps/studyStore";
import { notifyError } from "../../sweeps/notify";
import { studyApi } from "../../sweeps/studyApi";
import { useRunWhy } from "../../sweeps/runWhy";
import { setText } from "../../sweeps/stripText";

const MOST = 50;
export default function WhyRuns({ rounds, onClose }: { rounds: number[]; onClose: () => void }) {
  const t = useT();
  const path = useStudyPanel((x) => x.path);
  const history = useStudyPanel((x) => x.study?.history);
  const why = useRunWhy();
  const key = rounds.join();
  const [got, setGot] = useState<{ round: number; no: number; values: Record<string, unknown>; why: string }[] | null>(null);
  useEffect(() => {
    let live = true;
    void Promise.all(key.split(",").map(Number).map(async (k) => {
      const st = await studyApi.status(path, false, k), all = history?.find((r) => r.round === k)?.proposals ?? [];
      // (sent again since, and came back or failed anew: that round says it - a run is one, however often it was sent)
      const same = (v?: Record<string, unknown>) => JSON.stringify(Object.entries(v ?? {}).filter(([, x]) => x !== null).sort());
      const later = (n: number, v?: Record<string, unknown>) => !!history?.some((h) => h.proposals.some((x) => same(x.values) === same(v) && (x.state === "done" || h.round > n && x.state !== "pending")));
      type Sent = { state?: string; values?: Record<string, unknown>; run_index?: number };
      const of = (id: string) => all.find((x) => x.run_id === id) as Sent | undefined, back = (p?: Sent) => p?.state === "done" || p?.state === "partly done";
      return st.runs.map((r, i) => ({ r, i })).filter(({ r }) => (r.state === "failed" || r.state === "missing") && !back(of(r.run_id)) && !later(k, of(r.run_id)?.values)).map(({ r, i }) => {
        const p = of(r.run_id);
        return { round: k, no: p?.run_index ?? i + 1, values: p?.values ?? {}, why: why(r) };
      });
    })).then((x) => { if (live) setGot(x.flat()); }).catch((e) => { if (live) { setGot([]); notifyError(e); } });
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- read once for these rounds
  }, [key, path]);
  return (
    <div className="tp-panel tp-why-runs" role="region" aria-label={t("tpWhyTitle")}>
      <div className="tp-panel-head"><b>{t("tpWhyTitle")}</b><button className="iconbtn sm" aria-label={t("close")} onClick={onClose}>×</button></div>
      {!got ? <span className="hint">{t("swReading")}</span> : !got.length ? <span className="hint">{t("tpWhyNone")}</span> : (
        <div className="tp-scroll"><table className="sw-table"><thead><tr><th>{t("tpWhyRun")}</th><th>{t("tpDtRound")}</th><th /><th>{t("tpWhyReason")}</th></tr></thead>
          <tbody>{got.slice(0, MOST).map((x) => <tr key={`${x.round}/${x.no}`}><td className="num">{x.no}</td><td className="num">{x.round}</td><td><bdi dir="ltr">{setText(x.values)}</bdi></td><td>{x.why}</td></tr>)}</tbody></table>
          {got.length > MOST && <span className="hint">{t("tpWhyMore", { n: got.length - MOST })}</span>}</div>)}
    </div>
  );
}
