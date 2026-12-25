/* The study's journal in Results' side panel (TR7: it was the Sweeps Report tab's side - the report itself lives in
   one place, Report in the top row). It decides what the report's [[sweep]] tells of the process (S08 / S20). */
import { useT } from "../../i18n";
import { useSweeps, type Study } from "../../sweeps/state";
import { fileOf } from "../../sweeps/conclusion";
import { onlyWritten } from "../../sweeps/writtenRound";
import { useStudyPanel } from "../../sweeps/studyStore";
import { journalLine, reportJournal, whenText } from "../../sweeps/journal";
import { fmtValue } from "../../sweeps/scales";

/** Folded under *Now shown*: the journal and the iterations, and where they go (File ▾ ▸ Report…, Ctrl+K). */
export default function JournalFold({ study, open }: { study: Study; open?: boolean }) {
  const t = useT();
  const shown = reportJournal(study.log, !study.view.journalAll, study.view.journalStart);
  return (
    <details className="sw-fold sw-journal-fold" open={open}>
      <summary>{t("swJournalFold", { n: shown.length })}</summary>
      <p className="hint">{t("swReportToDocHint")}</p>
      <Journal study={study} />
      <Rounds study={study} />
      {study.iterations.length > 1 && <div className="sw-hide-box sw-journal sw-iterations">
        <h3>{t("swRepIterations")}</h3>
        <ul>{study.iterations.map((it) => <li key={it.n}>{t("swRepIteration", { n: it.n, label: it.label, holding: it.holding, sets: it.sets, best: it.best === null ? "–" : fmtValue(it.best) })}</li>)}</ul>
      </div>}
    </details>
  );
}

/** What ran: the study's rounds, each with its day and its runs - a study that was run has a story also when nothing was changed by hand. */
function Rounds({ study }: { study: Study }) {
  const t = useT();
  useStudyPanel((x) => x.study);
  const rounds = fileOf(study)?.history ?? [];
  if (!rounds.length) return null;
  return (
    <div className="sw-hide-box sw-journal sw-journal-rounds">
      <h3>{t("swJournalRounds")}</h3>
      <ul>{rounds.map((r) => <li key={r.round}>{whenText(r.date)} · {t(onlyWritten(r) ? "swJournalWritten" : "swJournalRound", { k: r.round, n: r.proposals.length })}</li>)}</ul>
    </div>
  );
}

/** The journal as the report will tell it (S20): the final story or everything; a line hidden by
 *  hand (× / ↺), and the line where the analysis starts (⤒) - before it nothing goes in. */
function Journal({ study }: { study: Study }) {
  const t = useT();
  const st = useSweeps.getState();
  const all = !!study.view.journalAll, start = study.view.journalStart;
  const shown = reportJournal(study.log, !all, start);
  const lines = all ? study.log.filter((e) => e.kind !== "open") : shown;
  const inReport = new Set(shown);
  const startIdx = start ? study.log.findIndex((e) => e.at === start) : -1;
  return (
    <div className="sw-hide-box sw-journal">
      <h3>{t("swRepJournal")} <span className="hint">({t("swJournalInReport", { n: shown.length })})</span></h3>
      <div className="sw-seg" role="radiogroup" aria-label={t("swRepJournal")}>
        <button role="radio" aria-checked={!all} className={!all ? "on" : ""} onClick={() => st.setView({ journalAll: false })}>{t("swJournalFinal")}</button>
        <button role="radio" aria-checked={all} className={all ? "on" : ""} onClick={() => st.setView({ journalAll: true })}>{t("swJournalAll")}</button>
      </div>
      {start && <p className="hint">{t("swJournalStartsAt", { at: journalLine(t, study.log[startIdx] ?? study.log[0]).split(" · ")[0] })}{" "}
        <button className="linklike" onClick={() => st.setView({ journalStart: undefined })}>{t("swJournalFromFirst")}</button></p>}
      {lines.length === 0 ? <p className="hint">{t("swJournalEmpty")}</p> : (
        <ol className="sw-journal-lines">
          {[...lines].reverse().slice(0, 120).map((e) => {
            const before = startIdx >= 0 && study.log.indexOf(e) < startIdx;
            const out = e.hidden || before || (all && !inReport.has(e));
            return (
              <li key={e.at + e.kind} className={`${e.hidden ? "hidden" : ""}${out ? " out" : ""}`}>
                <span>{journalLine(t, e)}</span>
                <span className="sw-journal-acts">
                  <button className="iconbtn" title={t("swJournalStartHere")} aria-label={t("swJournalStartHere")} onClick={() => st.setView({ journalStart: e.at })}>⤒</button>
                  <button className="iconbtn" title={t(e.hidden ? "swJournalShow" : "swJournalHide")} aria-label={t(e.hidden ? "swJournalShow" : "swJournalHide")}
                    onClick={() => st.hideJournalLine(e.at, !e.hidden)}>{e.hidden ? "↺" : "×"}</button>
                </span>
              </li>
            );
          })}
        </ol>
      )}
    </div>
  );
}
