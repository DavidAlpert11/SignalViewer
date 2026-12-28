/* SWP-1: the status bar's line, in every area - "1 study is running: aim, round 7, 120 of 600" - and the Runs window it
   opens (loaded when it is first opened). */
import { lazy, Suspense, useEffect } from "react";
import { fmtInt, useT } from "../i18n";
import { useApp } from "../store";
import { nameOf, openRuns, useRunning, watchRunning } from "../running";
import "../styles/runs_status.css";

const RunsWindow = lazy(() => import("./RunsWindow"));

export default function RunningInBackground() {
  const t = useT();
  const lang = useApp((s) => s.lang);
  const running = useRunning((s) => s.data?.running);
  const open = useRunning((s) => s.open);
  useEffect(watchRunning, []);
  const one = running?.length === 1 ? running[0] : null;
  return (
    <>
      {!!running?.length && <button className="linklike status-runs" data-n={running.length} onClick={openRuns} title={t("rnwOpen")}>
        ▶ {one ? t("rnwOne", { name: nameOf(one), k: one.round ?? 0, done: fmtInt(one.done ?? 0, lang), of: fmtInt(one.sent ?? 0, lang) }) : t("rnwMany", { n: running.length })}</button>}
      {open && <Suspense fallback={null}><RunsWindow /></Suspense>}
    </>
  );
}
