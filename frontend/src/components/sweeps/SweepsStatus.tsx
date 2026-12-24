/* The status line under the Sweeps area: the table on screen, its size and the answer's count; with a study file
   open (C10), one sentence for the study and the part shown. */
import { useT } from "../../i18n";
import { heldOf } from "../../sweeps/coverage";
import { hasLimits } from "../../sweeps/setup";
import { useStudy, useSweeps } from "../../sweeps/state";
import { studyFileName, useStudyPanel } from "../../sweeps/studyStore";

export default function SweepsStatus() {
  const t = useT();
  const s = useStudy();
  // review R10: with Common parameters open the line spoke of the (absent) single table
  const st = useStudyPanel((x) => (x.open ? x.study : null));
  const res = useStudyPanel((x) => x.result);
  const part = useSweeps((x) => x.part);
  const demo = useStudyPanel((x) => x.demo);
  // the study's name, else its file's (the student's review: "Study: –" with hw3 named in the top bar)
  const name = useStudyPanel((x) => (x.open && x.study ? x.study.name || studyFileName(x) : ""));
  const shown = part === "setup" ? t("swStepColumns") : part === "about" ? t("nvAbout") : part === "run" ? t("swCenterNext") : part === "together" || part === "" ? (demo ? t("dmTitle") : t("nvTogether"))
    : part === "table" && s ? s.name : "";
  return (
    <footer className="status" role="status">
      {st ? (
        <>
          {/* FR6: "1 table", and whether one of them is open (it said "1 tables" with none open) */}
          <span>{t("swStatusStudy", { name: name || "–" })}</span>
          {/* one table, and it is open: nothing to say */}
          {(st.tables.length > 1 || (st.tables.length === 1 && !s)) && <span>{t(st.tables.length === 1 ? "swStatusOneTable" : "swStatusTables", { n: st.tables.length })}{s ? "" : ` · ${t("swStatusNoneOpen")}`}</span>}
          {shown && <span>{t("swStatusShown", { part: shown })}</span>}
          {res && <span>{hasLimits(st) ? t("swStatusStudyHold", { n: res.counts.feasible.toLocaleString(), of: res.counts.values.toLocaleString() }) : t("swStNoGoal", { of: res.counts.values.toLocaleString() })}</span>}
        </>
      ) : s ? (
        <>
          <span>{s.savedAs && s.savedAs !== s.name.replace(/\.[^.]+$/, "") ? `${s.savedAs} · ` : ""}{s.name}</span>
          <span>{t(s.recordings ? "swStatusRecordings" : "swStatusRows", { n: s.rows.toLocaleString() })}</span>
          {s.recordings ? s.answer && s.question.conditions.length > 0 && <span>{t("swStatusRecHold", { n: heldOf(s).toLocaleString(), of: s.answer.counts.sets.toLocaleString() })}</span>
            : s.answer && !s.question.conditions.length ? <span>{t("swStNoGoal", { of: s.answer.counts.sets.toLocaleString() })}</span>
            : s.answer && <span>{t("swStatusAnswer", { n: heldOf(s).toLocaleString(), of: s.answer.counts.sets.toLocaleString(), s: s.answer.seconds.toFixed(2) })}</span>}
          {s.evaluating && <span>{t("swReading")}</span>}
        </>
      ) : <span>{t("swStatusNone")}</span>}
    </footer>
  );
}
