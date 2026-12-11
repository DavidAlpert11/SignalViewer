/* OR-N5 / OR-N3: the history of this kind of recording (the same signals: one rig, one test) - every checked recording
   as a row (its problems and warnings), which finding began when, and *Mark as a good run*: the good runs of a kind are
   its baseline ("outside what your good runs did", a finding of the automatic check). The table is the app's own
   (svcore/history.py, in the app's folder); nothing here is workspace, so nothing goes through Undo - the mark is
   taken back by the same button. */
import { useEffect, useState } from "react";
import { api, type RunHistory } from "../api";
import { useT, type TKey } from "../i18n";
import { useApp } from "../store";

const ROWS = 12;

export function ChecksHistory({ runId, runKey, onChanged }: { runId: string; runKey: string; onChanged: () => void }) {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const runName = useApp((s) => s.runs.find((x) => x.id === runId)?.name);
  const [h, setH] = useState<RunHistory | null>(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let gone = false;
    api.runHistory(runId).then((r) => { if (!gone) setH(r); }).catch(() => { if (!gone) setH(null); });
    return () => { gone = true; };
  }, [runId, runKey]);
  if (!h?.kept || !h.rows.length) return null;
  const when = (s: number | null) => (s ? new Date(s * 1000).toLocaleString(lang === "he" ? "he-IL" : "en-GB", { dateStyle: "short", timeStyle: "short" }) : "—");
  const findingName = (k: string) => {
    const [code, sigs] = k.split("|");
    const title = `hTitle_${code}` as TKey;
    return `${t(title) === title ? code : t(title)}${sigs ? ` – ${sigs}` : ""}`;
  };
  const good = (on: boolean) => {
    setBusy(true);
    api.markGood(runId, on).then((r) => { setH(r); onChanged(); })
      .catch((e: unknown) => useApp.getState().toast({ kind: "error", text: e instanceof Error ? e.message : String(e) }))
      .finally(() => setBusy(false));
  };
  const need = h.goodNeeded ?? 3, have = h.goodRuns ?? 0;
  const shown = h.rows.slice(-ROWS);
  return (
    <section className="checks-sec chk-history" aria-label={t("histTitle", { n: h.rows.length })} data-testid="checks-history" data-rows={h.rows.length}>
      <h3 className="eyebrow">{t("histTitle", { n: h.rows.length })}</h3>
      <p className="card-meta">
        <button className={`pchange${h.good ? " on" : ""}`} data-testid="mark-good" disabled={busy} aria-pressed={!!h.good}
          title={t("histGoodHint")} onClick={() => good(!h.good)}>{t(h.good ? "histGoodOn" : "histGood")}</button>{" "}
        <span className="muted">{have >= need ? t("histBaseline", { n: have }) : t("histBaselineNeed", { n: have, need })}</span>
      </p>
      <table className="chk-hist-table">
        <thead><tr><th>{t("histFile")}</th><th>{t("histWhen")}</th><th>{t("histProblems")}</th><th>{t("histWarnings")}</th><th /></tr></thead>
        <tbody>
          {shown.map((r) => (
            <tr key={r.path} className={r.name === runName ? "me" : ""}>
              <td><bdi>{r.name}</bdi></td><td>{when(r.mtime)}</td>
              <td className={r.errors ? "bad" : ""}>{r.errors ?? "—"}</td><td className={r.warnings ? "warn" : ""}>{r.warnings ?? "—"}</td>
              <td>{r.good ? <span title={t("histGoodOn")}>✓</span> : null}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {h.rows.length > ROWS && <p className="hint">{t("histMore", { n: h.rows.length - ROWS })}</p>}
      {h.began.length > 0 && (
        <ul className="chk-thr-list chk-hist-began" data-testid="history-began">
          {h.began.map((b) => (
            <li key={b.finding}>{t("histBegan", { what: findingName(b.finding), since: b.since, n: b.runs })}</li>
          ))}
        </ul>
      )}
    </section>
  );
}
