import { useEffect } from "react";
import { closeAnswer, judgeFile, shownAnswer, stepAnswer } from "../answer";
import { useT } from "../i18n";
import { activeTab, fileLabel, useApp } from "../store";

const fileOf = (p: string) => p.slice(Math.max(p.lastIndexOf("/"), p.lastIndexOf("\\")) + 1);

/** The one headline over the answer drawn on a signal: what was found, what was met, and the next one there is. */
export default function AnswerBar() {
  const t = useT();
  const lang = useApp((s) => s.lang), runs = useApp((s) => s.runs), checksOf = useApp((s) => s.checksOf);
  const plot = useApp((s) => activeTab(s.ws)?.plots.find((p) => p.answer));
  const runId = plot?.signals[0]?.sig.split("/")[0], got = runId ? checksOf[runId] : undefined;
  // a session opened with the picture on it: nobody asked yet
  const ask = !!runId && (!got || got.lang !== lang) && runs.some((r) => r.id === runId);
  useEffect(() => { if (ask) void judgeFile(runId!, lang).catch(() => { /* the plot stands without its marks */ }); }, [ask, runId, lang]);
  const s = plot && shownAnswer(plot, checksOf);
  if (!s || !got?.file) return null;
  return (
    <section className="run-answer answer-bar" aria-label={t("olLabel")} data-answer={s.page.keys.join("\n")} data-met={s.page.met ? "1" : "0"}>
      <div className="ra-text">
        <p className="ra-from">{t("olAgainst", { file: fileLabel(runs, s.runId), checks: fileOf(got.file) })}</p>
        <h2 className="ra-head">{s.page.head}</h2>
        {s.page.sub && <p className="ra-lead">{s.page.sub}</p>}
      </div>
      <span className="ra-end">
        {s.of > 1 && <span className="we-step">
          <button className="iconbtn sm ol-prev" onClick={() => stepAnswer(-1)} title={t("olPrev")} aria-label={t("olPrev")}>‹</button>
          <span className="we-at">{t("olAt", { k: s.at + 1, n: s.of })}</span>
          <button className="iconbtn sm ol-next" onClick={() => stepAnswer(1)} title={t("olNext")} aria-label={t("olNext")}>›</button>
        </span>}
        <button className="iconbtn sm ra-close" onClick={closeAnswer} title={t("olClose")} aria-label={t("olClose")}>×</button>
      </span>
    </section>
  );
}
