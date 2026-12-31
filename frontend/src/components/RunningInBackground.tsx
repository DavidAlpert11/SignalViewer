/* SWP-1: the status bar's line, in every area - "1 study is running: aim, round 7, 120 of 600" - which leads to the Runs page. */
import { useEffect } from "react";
import { fmtInt, useT } from "../i18n";
import { useApp } from "../store";
import { nameOf, openRuns, useRunning, watchRunning } from "../running";
import { waitsWords } from "../sweeps/jobWords";
import "../styles/runs_status.css";

export default function RunningInBackground() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const running = useRunning((s) => s.data?.running);
  useEffect(watchRunning, []);
  const going = running?.filter((j) => !j.begin) ?? [], waits = running?.find((j) => j.begin);
  const one = going.length === 1 ? going[0] : null;
  return (
    <>
      {!!running?.length && <button className="linklike status-runs" data-n={running.length} onClick={openRuns} title={t("rnwOpen")}>
        ▶ {one ? t(one.action === "why" ? "rnwOneWhy" : "rnwOne", { name: nameOf(one), k: one.round ?? 0, done: fmtInt(one.done ?? 0, lang), of: fmtInt(one.sent ?? 0, lang) }) : going.length ? t("rnwMany", { n: going.length }) : t("rnwOneWaits", { name: `\u2068${nameOf(waits!)}\u2069`, when: waitsWords(t, waits!.begin!, lang) })}</button>}
    </>
  );
}
