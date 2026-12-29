/* SAVE-1: what the study in hand asks before its numbers are trusted - a file it names that is not there (A7: its full
   path, *Locate…*, *Leave it out*; over Data and Results) and a key of its file that looks like a typed mistake (A8: a
   line that stays until answered). Both are edits of the study: one Undo, nothing written until Save. */
import { useEffect, useState } from "react";
import { marked } from "../../i18n/drawn";
import { useT } from "../../i18n";
import { pickPath } from "../../store";
import { studyApi } from "../../sweeps/studyApi";
import { goFlowAfter } from "../../sweeps/goFlow";
import { editStudy, showStudyTable, useStudyPanel } from "../../sweeps/studyStore";
import { useSweeps } from "../../sweeps/state";
import { notify, notifyError } from "../../sweeps/notify";
import { renameTypo } from "../../sweeps/typos";
import type { MissingFile, Typo } from "../../sweeps/studyTypes";

const ltr = (s: string) => marked`\u2066${s}\u2069`;

export default function StudyChecks({ step }: { step: string }) {
  const study = useStudyPanel((s) => s.study), path = useStudyPanel((s) => s.path), typos = useStudyPanel((s) => s.typos);
  return (
    <div className="sv-checks">
      {study && (typos ?? []).map((x) => <TypoLine key={x.at} x={x} />)}
      {study && (step === "data" || step === "results") && <Missing path={path} step={step} />}
    </div>
  );
}

function answered(at: string) {
  useStudyPanel.setState({ typos: (useStudyPanel.getState().typos ?? []).filter((x) => x.at !== at) });
}

function TypoLine({ x }: { x: Typo }) {
  const t = useT();
  const study = useStudyPanel((s) => s.study)!;
  const can = renameTypo(study, x) !== null;                 // the key meant holds something already: only kept
  return (
    <div className="sv-check one sv-typo" role="alert" data-at={x.at}>
      <p><bdi dir="ltr">{x.at}</bdi>: {t("svTypo", { meant: ltr(x.meant) })}{!can && <> {t("svTypoThere", { meant: ltr(x.meant) })}</>}</p>
      <span className="sv-acts">
        {can && <button className="btn sm primary sv-use" onClick={() => { editStudy((s) => renameTypo(s, x) ?? s); answered(x.at); }}>{t("svUse", { meant: ltr(x.meant) })}</button>}
        <button className="btn sm outline sv-keep" onClick={() => { editStudy((s) => ({ ...s, keys_kept: [...(s.keys_kept ?? []), x.at] })); answered(x.at); }}>{t("svKeep")}</button>
      </span>
    </div>
  );
}

function Missing({ path, step }: { path: string; step: "data" | "results" }) {
  const t = useT();
  const study = useStudyPanel((s) => s.study)!;
  const ran = useStudyPanel((s) => s.loopProgress?.running);
  const [gone, setGone] = useState<MissingFile[]>([]);
  const key = JSON.stringify([path, study.tables.map((x) => x.paths), study.ready_tables?.map((x) => x.path), study.history?.length, ran]);
  useEffect(() => {
    let live = true;
    studyApi.missing(path, study).then((r) => { if (live) setGone(r.missing); }).catch(() => {});
    return () => { live = false; };
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `key` says when the files named change
  }, [key]);
  if (!gone.length) return null;
  /* the study's table is made again with what was found (none open: it did not open while a file was missing) */
  const show = async () => {
    const s = useStudyPanel.getState().study;
    if (!s || s.tables.length !== 1 || useSweeps.getState().studies.some((x) => x.studyTable)) return;
    const back = goFlowAfter(step);
    try { await showStudyTable(s.tables[0].id); back(); } catch { /* files still missing: said above */ }
  };
  const locate = async () => {
    const folder = await pickPath({ mode: "folder", title: t("svLocateTitle") });
    if (!folder) return;
    try {
      const got = await studyApi.locate(path, useStudyPanel.getState().study!, folder);
      if (!got.found) { notify(t("svNoneFound", { folder: ltr(folder) }), "error", 9000); return; }
      editStudy(() => got.study);
      setGone(got.missing);
      notify(t("svFound", { n: got.found, of: got.found + got.missing.length }), "info", 9000);
      await show();
    } catch (e) { notifyError(e); }
  };
  const leaveOut = (m: MissingFile) => {
    editStudy((s) => {
      for (const x of s.tables) if (x.id === m.table) x.paths = x.paths.filter((p) => p !== m.path);
      if (s.ready_tables) s.ready_tables = s.ready_tables.filter((x) => x.path !== m.path);
      return s;
    });
    setGone((g) => g.filter((x) => x !== m));
    void show();
  };
  return (
    <div className="sv-check sv-missing" role="alert">
      <p><b>{gone.length === 1 ? t("svMissing1") : t("svMissingN", { n: gone.length })}</b></p>
      <ul>{gone.map((m) => (
        <li key={`${m.table}|${m.path}`} data-file={m.name}>
          <span>{t("svNotFound", { name: ltr(m.name), full: ltr(m.full) })}</span>
          <span className="sv-acts">
            <button className="btn sm primary sv-locate" onClick={() => { void locate(); }}>{t("svLocate")}…</button>
            <button className="btn sm outline sv-leave-out" onClick={() => leaveOut(m)}>{t("svLeaveOut")}</button>
          </span>
        </li>))}</ul>
    </div>
  );
}
