import { useApp } from "../store";
import { useT } from "../i18n";
import { defineQuat } from "../quatDefs";
import { fmtNum } from "../i18n";

/** Four signals of a file just opened are a quaternion: asked once which is the scalar and which way it turns, with what in the
 *  recording shows it - never taken silently. One line over the plots, not a window over them. */
export default function QuatAsk() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const ask = useApp((s) => s.quatAsk[0]);
  const run = useApp((s) => s.runs.find((r) => r.id === ask?.runId));
  if (!ask || !run) return null;
  const { q } = ask, known = q.by !== null, last = !!q.qlast, rev = !!q.rev;
  const away = () => useApp.setState((s) => ({ quatAsk: s.quatAsk.slice(1) }));
  const three = (v: number[]) => `\u2066${v.map((x) => fmtNum(Math.abs(x) < 0.005 ? 0 : x, lang, 3)).join(", ")}\u2069`;
  const name = (n: string) => `\u2068${n}\u2069`;
  const change = () => { away(); useApp.setState({ attDefine: { ids: q.names.map((n) => `${run.id}/${n}`), kind: "quat", as: known ? { qlast: last, rev } : undefined,
    then: () => { void import("../quatDefs").then((m) => m.applyDefined(run.id)); } } }); };
  return (
    <section className="quat-ask" aria-label={t("qaTitle")}>
      <div className="qa-text">
        <b>{t("qaLooks", { a: name(q.names[0]), b: name(q.names[3]) })}</b>{" "}
        {known ? <>{t(last ? "qaLast" : "qaFirst", { n: name(q.names[last ? 3 : 0]) })}, {t(rev ? "qaR2B" : "qaB2R")}. {t(q.by === "gyro" ? "qaByGyro" : "qaByVel")}
          {q.forward && q.other && <> {t("qaForward", { v: three(q.forward), o: three(q.other) })}</>}</>
          : <>{t(q.scalarBy === "names" ? "qaNoSense" : "qaNothing")}</>}
        {q.flips > 0 && <span className="muted"> {t("qaFlips", { n: q.flips })}</span>}
      </div>
      <span className="qa-act">
        {known && <button className="btn primary sm qa-yes" onClick={() => void defineQuat(run.id, q.names, last, rev)}>{t("qaYes")}</button>}
        <button className={`btn sm ${known ? "outline" : "primary"} qa-change`} onClick={change}>{t(known ? "qaChange" : "qaDefine")}</button>
        <button className="iconbtn sm qa-no" aria-label={t("qaNo")} title={t("qaNo")} onClick={away}>×</button>
      </span>
    </section>
  );
}
